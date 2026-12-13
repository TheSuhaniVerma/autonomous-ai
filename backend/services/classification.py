
from pydantic import BaseModel, Field
from typing import Literal
import json
import ollama

from backend.services.ollama_service import OLLAMA_MODEL


class ClassificationResult(BaseModel):
    category: Literal[
        "bug",
        "new_feature",
        "enhancement",
        "configuration_operational",
        "duplicate",
        "unclassified"
    ]

    subcategory: str
    reasoning: str
    confidence: float = Field(ge=0, le=1)
    missing_information: list[str]


def classify_request(description: str) -> ClassificationResult:

    if not description.strip():
        raise ValueError("Request description cannot be empty.")

    prompt = f"""
    Classify the following product or engineering request.

    Choose exactly one category:

    - bug
    - new_feature
    - enhancement
    - configuration_operational
    - duplicate
    - unclassified

    Classification rules:

    1. BUG:
       Existing functionality violates its established expected behaviour.

    2. NEW_FEATURE:
       The user requests entirely new functionality.

    3. ENHANCEMENT:
       The user wants to improve existing functionality without
       describing a violation of an existing requirement or policy.

    4. CONFIGURATION_OPERATIONAL:
       The request concerns enforcing, configuring or changing
       operational rules, access restrictions, company policies,
       working-hour restrictions or compliance controls.

    5. DUPLICATE:
       The request repeats an already reported issue.

    6. UNCLASSIFIED:
       Evidence is insufficient to determine the category.

    Important examples:

    - "The application allows promotional calls after 7 PM,
      although company policy prohibits them."
      => configuration_operational

    - "The application crashes whenever a user submits a form."
      => bug

    - "Add an AI assistant to the application."
      => new_feature

    - "Improve the existing dashboard layout."
      => enhancement

    Do not invent facts.
    Identify missing information needed to proceed.

    User request:
    {description}
    """

    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise product and engineering "
                    "issue classifier. Follow category definitions "
                    "and examples carefully."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        format=ClassificationResult.model_json_schema(),
        options={"temperature": 0}
    )

    data = json.loads(response.message.content)
    result = ClassificationResult.model_validate(data)

    # Deterministic safeguard for explicit company-policy enforcement.
    text = description.lower()

    policy_terms = [
        "company policy",
        "company policies",
        "policy prohibits",
        "policy requires",
        "compliance requirement",
        "compliance policy"
    ]

    restriction_terms = [
        "restrict",
        "restriction",
        "prohibit",
        "prevent",
        "block",
        "stop",
        "not allow",
        "must not",
        "should not"
    ]

    if (
        any(term in text for term in policy_terms)
        and any(term in text for term in restriction_terms)
    ):
        result = result.model_copy(update={
            "category": "configuration_operational",
            "subcategory": "policy_enforcement",
            "reasoning": (
                "The request explicitly describes an existing "
                "company policy that the application must enforce. "
                "This is classified as a configuration/operational "
                "policy-enforcement issue rather than a general "
                "enhancement."
            ),
            "confidence": 0.95
        })

    return result
