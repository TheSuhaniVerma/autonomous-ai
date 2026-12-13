
import json
import re

import ollama
from pydantic import BaseModel, Field

from backend.agent.state import AgentState
from backend.services.classification import classify_request
from backend.services.ollama_service import OLLAMA_MODEL


# ============================================================
# PYDANTIC MODELS
# ============================================================

class RequirementAssessment(BaseModel):
    """Structured assessment of collected requirements."""

    collected_information: dict[str, str] = Field(
        description="Facts explicitly provided by the user"
    )

    blocking_information: list[str] = Field(
        default_factory=list,
        description="Information essential before the next workflow action"
    )

    optional_information: list[str] = Field(
        default_factory=list,
        description="Useful information that can be collected later"
    )

    follow_up_questions: list[str] = Field(
        default_factory=list,
        description="Questions about genuinely missing blocking information"
    )

    is_complete: bool = Field(
        description="Whether enough information exists for the next action"
    )

    reasoning: str = Field(
        description="Explanation of the completeness decision"
    )


class ProductRequirements(BaseModel):
    """Structured first-draft product requirements document."""

    title: str
    business_problem: str
    target_users: list[str]
    proposed_solution: str
    functional_requirements: list[str]
    non_functional_requirements: list[str]
    acceptance_criteria: list[str]
    success_metrics: list[str]
    constraints: list[str]
    assumptions: list[str]
    open_questions: list[str]


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_conversation_text(state: AgentState) -> str:
    """Combine all available conversation context."""

    history = state.get("conversation_history", [])

    history_text = "\n".join(
        f"{message.get('role', 'user')}: "
        f"{message.get('content', '')}"
        for message in history
    )

    return "\n".join([
        state.get("original_request", ""),
        history_text,
        state.get("user_input", "")
    ])


def contains_any(text: str, keywords: list[str]) -> bool:
    """Check whether at least one keyword or phrase exists."""

    return any(keyword in text for keyword in keywords)


def check_feature_readiness(
    state: AgentState,
    information: dict[str, str]
) -> tuple[bool, list[str]]:
    """Check only explicitly collected requirement fields."""

    required_fields = {
        "business_problem": "business problem",
        "target_users": "target users",
        "desired_capabilities": "desired capabilities",
        "success_metrics": "measurable success criteria"
    }

    missing = []

    for field, label in required_fields.items():
        value = information.get(field)

        if not value or not str(value).strip():
            missing.append(label)

    return len(missing) == 0, missing

# ============================================================
# NODE 1: CLASSIFICATION
# ============================================================

def classification_node(state: AgentState) -> dict:
    """Classify a new request only once."""

    if state.get("category"):
        return {}

    description = (
        state.get("original_request")
        or state.get("user_input", "")
    )

    result = classify_request(description)

    return {
        "category": result.category,
        "subcategory": result.subcategory,
        "classification_reasoning": result.reasoning,
        "classification_confidence": result.confidence,
        "missing_information": result.missing_information,
        "workflow_status": "gathering_requirements"
    }


# ============================================================
# NODE 2: REQUIREMENT GATHERING
# ============================================================

def requirement_gathering_node(state: AgentState) -> dict:
    """
    Extract information, preserve previous facts,
    identify missing requirements and decide readiness.
    """

    original_request = state.get("original_request", "")
    user_input = state.get("user_input", "")

    history = state.get("conversation_history", [])
    collected = state.get("collected_information", {})
    previous_missing = state.get("missing_information", [])

    category = state.get("category", "unclassified")

    conversation_text = "\n".join(
        f"{message.get('role', 'user')}: "
        f"{message.get('content', '')}"
        for message in history
    )

    prompt = f"""
You are a senior product and engineering requirements analyst.

CLASSIFICATION:
{category}

ORIGINAL REQUEST:
{original_request}

LATEST USER MESSAGE:
{user_input}

PREVIOUS CONVERSATION:
{conversation_text}

INFORMATION ALREADY COLLECTED:
{json.dumps(collected, ensure_ascii=False)}

PREVIOUSLY IDENTIFIED MISSING INFORMATION:
{json.dumps(previous_missing, ensure_ascii=False)}

YOUR RESPONSIBILITIES:

1. Understand the real business or engineering problem.
2. Extract all concrete facts provided by the user.
3. Preserve previously collected information.
4. Never ask for information already provided.
5. Never invent facts.
6. Identify contradictions.
7. Distinguish blocking information from optional information.
8. Ask only a small number of important questions.
9. Use consistent keys for extracted information.
10. Do not use placeholders as collected facts.

FOR BUGS:

Extract:
- affected_feature
- expected_behaviour
- actual_behaviour
- affected_users
- date_and_frequency
- reproduction_steps
- environment
- browser_or_device
- logs_and_evidence

A bug is ready for initial investigation when:
- affected feature is known
- expected behaviour is known
- actual behaviour is known

Reproduction steps, environment and logs can be collected later.

FOR NEW FEATURES:

Identify:
- business_problem
- target_users
- desired_capabilities
- success_metrics
- constraints
- timeline

A first-draft PRD can be generated when the business problem,
target users, desired capabilities and at least one measurable
success criterion are known.

Privacy, compatibility, budget and implementation details
can remain open questions when not yet provided.

FOR ENHANCEMENTS:

Identify the existing capability, current limitations
and desired improvement.

FOR CONFIGURATION ISSUES:

Identify the affected environment, current configuration
and observed behaviour.

FOR DUPLICATES:

Request the earlier issue reference if it is unavailable.

IMPORTANT:
Do not keep asking questions simply because optional details
are unknown.

Return a structured assessment.
"""

    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise requirements analyst. "
                    "Preserve context and distinguish blocking "
                    "information from optional information."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        format=RequirementAssessment.model_json_schema(),
        options={"temperature": 0}
    )

    assessment = RequirementAssessment.model_validate_json(
        response.message.content
    )

    # Remove invalid placeholder values.
    
    # Remove invalid placeholder values and accept only
    # information grounded in user-provided messages.
    invalid_values = {
        "unknown",
        "not provided",
        "not specified",
        "n/a",
        "none",
        ""
    }

    user_text_parts = [original_request, user_input]

    user_text_parts.extend(
        message.get("content", "")
        for message in history
        if message.get("role") == "user"
    )

    user_text = " ".join(user_text_parts).lower()

    valid_new_information = {}

    for key, value in assessment.collected_information.items():
        if not isinstance(value, str):
            continue

        cleaned_value = value.strip()

        if cleaned_value.lower() in invalid_values:
            continue

        if cleaned_value.lower() in user_text:
            valid_new_information[key] = cleaned_value

    # Preserve the existing conflict register.
    
    # Preserve the existing conflict register.
    conflicts = list(collected.get("_conflicts", []))

    updated_information = {
        key: value
        for key, value in collected.items()
        if key != "_conflicts"
    }

    # --------------------------------------------------------
    # DETECT CONFLICTING COLLECTION DASHBOARD RULES
    # --------------------------------------------------------

    user_messages = [original_request]

    user_messages.extend(
        message.get("content", "")
        for message in history
        if message.get("role") == "user"
    )

    if user_input:
        user_messages.append(user_input)

    collection_rules = []

    for message in user_messages:
        text = message.lower()

        if (
            "completed" in text
            and (
                "only" in text
                or "completed orders" in text
            )
            and (
                "collection" in text
                or "orders" in text
            )
        ):
            collection_rules.append(
                "Only completed orders should be included."
            )

        if (
            ("refunded" in text)
            and ("cancelled" in text or "canceled" in text)
            and any(
                word in text
                for word in ["include", "included", "including", "count"]
            )
        ):
            collection_rules.append(
                "Refunded and cancelled orders should also be included."
            )

    collection_rules = list(dict.fromkeys(collection_rules))

    if len(collection_rules) > 1:
        conflict = {
            "field": "collection_inclusion_rule",
            "existing_value": collection_rules[0],
            "new_value": collection_rules[1],
            "status": "unresolved"
        }

        if not any(
            item.get("field") == conflict["field"]
            and item.get("status") == "unresolved"
            for item in conflicts
        ):
            conflicts.append(conflict)

    elif len(collection_rules) == 1:
        updated_information["collection_inclusion_rule"] = (
            collection_rules[0]
        )

    # --------------------------------------------------------
    # MERGE OTHER LLM-EXTRACTED INFORMATION
    # --------------------------------------------------------

    for key, new_value in valid_new_information.items():
        old_value = updated_information.get(key)

        if old_value and old_value.strip().lower() != new_value.lower():
            conflict_exists = any(
                item.get("field") == key
                and item.get("existing_value") == old_value
                and item.get("new_value") == new_value
                for item in conflicts
            )

            if not conflict_exists:
                conflicts.append({
                    "field": key,
                    "existing_value": old_value,
                    "new_value": new_value,
                    "status": "unresolved"
                })
        else:
            updated_information[key] = new_value

    updated_information["_conflicts"] = conflicts


    for key, new_value in valid_new_information.items():
        old_value = updated_information.get(key)

        if old_value and old_value.strip().lower() != new_value.lower():
            conflict_exists = any(
                item.get("field") == key
                and item.get("existing_value") == old_value
                and item.get("new_value") == new_value
                for item in conflicts
            )

            if not conflict_exists:
                conflicts.append({
                    "field": key,
                    "existing_value": old_value,
                    "new_value": new_value,
                    "status": "unresolved"
                })
        else:
            updated_information[key] = new_value

    updated_information["_conflicts"] = conflicts


    blocking_information = list(
        dict.fromkeys(assessment.blocking_information)
    )

    optional_information = list(
        dict.fromkeys(assessment.optional_information)
    )

    # --------------------------------------------------------
    # BUG READINESS CHECK
    # --------------------------------------------------------

    if category == "bug":

        required_fields = {
            "affected_feature": [
                "affected_feature",
                "dashboard_context"
            ],
            "expected_behaviour": [
                "expected_behaviour",
                "expected_value"
            ],
            "actual_behaviour": [
                "actual_behaviour",
                "actual_value"
            ]
        }

        missing_core_fields = []

        for required_field, aliases in required_fields.items():

            has_value = any(
                updated_information.get(key, "").strip()
                for key in aliases
            )

            if not has_value:
                missing_core_fields.append(required_field)

        if missing_core_fields:
            is_complete = False
            blocking_information = missing_core_fields

        else:
            is_complete = True
            blocking_information = []

            optional_information.extend(
                item for item in previous_missing
                if item not in optional_information
            )

            optional_information.extend([
                item for item in [
                    "reproduction_steps",
                    "environment",
                    "browser_or_device",
                    "logs_and_evidence"
                ]
                if item not in optional_information
            ])

    # --------------------------------------------------------
    # FEATURE / ENHANCEMENT READINESS CHECK
    # --------------------------------------------------------

    elif category in ("new_feature", "enhancement"):

        is_complete, deterministic_missing = check_feature_readiness(
            state,
            updated_information
        )

        blocking_information = deterministic_missing

        if is_complete:
            optional_information.extend(
                item for item in previous_missing
                if item not in optional_information
            )

            optional_information.extend([
                item for item in [
                    "privacy_requirements",
                    "system_compatibility",
                    "budget",
                    "technical_dependencies"
                ]
                if item not in optional_information
            ])

    else:
        is_complete = (
            assessment.is_complete
            and len(blocking_information) == 0
        )

        # --------------------------------------------------------
    # STAKEHOLDER CONFLICT CHECK
    # --------------------------------------------------------

    unresolved_conflicts = [
        conflict for conflict in conflicts
        if conflict.get("status") == "unresolved"
    ]

    if unresolved_conflicts:
        is_complete = False
        status = "waiting_for_user"

        blocking_information.append("stakeholder_conflict_resolution")

        conflict_questions = [
            (
                f"Conflicting requirements for '{item['field']}': "
                f"'{item['existing_value']}' versus "
                f"'{item['new_value']}'. "
                "Which requirement should be authoritative?"
            )
            for item in unresolved_conflicts
        ]
    # --------------------------------------------------------
    # FOLLOW-UP QUESTIONS
    # --------------------------------------------------------

    if is_complete:
        follow_up_questions = []

    elif unresolved_conflicts:
        follow_up_questions = conflict_questions

    elif category in ("new_feature", "enhancement"):
        follow_up_questions = [
            f"Could you explain the {item}?"
            for item in blocking_information
        ]

    else:
        follow_up_questions = assessment.follow_up_questions

        if not follow_up_questions:
            follow_up_questions = [
                f"Could you provide more information about {item}?"
                for item in blocking_information
            ]

    # --------------------------------------------------------
    # STATUS
    # --------------------------------------------------------

    if not is_complete:
        status = "waiting_for_user"

    elif category == "bug":
        status = "ready_for_investigation"

    elif category in ("new_feature", "enhancement"):
        status = "ready_for_product_definition"

    else:
        status = "ready_for_review"

    # --------------------------------------------------------
    # CONVERSATION HISTORY
    # --------------------------------------------------------

    updated_history = list(history)

    if user_input:
        # Avoid appending the same latest user message twice.
        if not updated_history or not (
            updated_history[-1].get("role") == "user"
            and updated_history[-1].get("content") == user_input
        ):
            updated_history.append({
                "role": "user",
                "content": user_input
            })

    if follow_up_questions:
        updated_history.append({
            "role": "assistant",
            "content": "\n".join(follow_up_questions)
        })

    return {
        "collected_information": updated_information,
        "missing_information": list(
            dict.fromkeys(
                blocking_information + optional_information
            )
        ),
        "follow_up_questions": follow_up_questions,
        "is_complete": is_complete,
        "workflow_status": status,
        "conversation_history": updated_history
    }


# ============================================================
# NODE 3: PRODUCT REQUIREMENTS DOCUMENT GENERATION
# ============================================================


def product_definition_node(state: AgentState) -> dict:
    """
    Generate or update a PRD while preserving previous versions.
    """

    history = state.get("conversation_history", [])
    collected = state.get("collected_information", {})

    previous_prd = state.get("prd")
    prd_versions = list(state.get("prd_versions", []))

    conversation = "\n".join(
        f"{message.get('role', 'user')}: "
        f"{message.get('content', '')}"
        for message in history
    )

    prompt = f"""
You are a senior product manager preparing a structured PRD.

Use ONLY facts explicitly supported by the conversation
and collected requirements.

ORIGINAL REQUEST:
{state.get("original_request", "")}

COMPLETE CONVERSATION:
{conversation}

COLLECTED INFORMATION:
{json.dumps(collected, ensure_ascii=False, indent=2)}

PREVIOUS PRD:
{json.dumps(previous_prd, ensure_ascii=False, indent=2) if previous_prd else "No previous PRD exists."}

PRD UPDATE RULES:

1. If no previous PRD exists, create the first draft.
2. If a previous PRD exists, update it rather than starting over.
3. Preserve previous decisions and requirements unless the
   user explicitly changes them or a conflict is resolved.
4. Incorporate newly confirmed information.
5. Do not silently discard previously collected requirements.
6. Do not treat unresolved conflicts as confirmed decisions.
7. Never invent numerical targets, budgets, timelines,
   technologies or integrations.
8. Preserve user-provided metrics exactly.
9. Functional requirements must be grounded in user needs.
10. Non-functional requirements must contain only explicitly
    provided constraints.
11. Put unconfirmed suggestions under assumptions.
12. Put missing decisions under open_questions.
13. Do not invent measurable acceptance criteria.
14. Produce a draft, not an approved document.

Return the complete updated PRD.
"""

    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a senior product manager. "
                    "Create accurate, structured requirements. "
                    "Preserve confirmed decisions and never invent facts."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        format=ProductRequirements.model_json_schema(),
        options={"temperature": 0}
    )

    prd = ProductRequirements.model_validate_json(
        response.message.content
    ).model_dump()

    # Create a version only when the PRD actually changes.
    if not prd_versions and previous_prd:
        prd_versions.append({
            "version": 1,
            "prd": previous_prd,
            "type": "initial"
        })

    if not previous_prd or prd != previous_prd:
        version_number = len(prd_versions) + 1

        prd_versions.append({
            "version": version_number,
            "prd": prd,
            "type": "initial" if not previous_prd else "updated"
        })

    return {
        "prd": prd,
        "prd_versions": prd_versions,
        "workflow_status": "ready_for_review"
    }
