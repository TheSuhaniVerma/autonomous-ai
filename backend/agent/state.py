
from typing import TypedDict, Literal, Any


class AgentState(TypedDict, total=False):
    """
    Shared state maintained throughout the autonomous agent workflow.
    LangGraph passes this state between nodes and persists it
    using a checkpointer.
    """

    # Conversation identification
    conversation_id: str

    # Product Requirements Document
    prd: dict[str, Any]
    prd_versions: list[dict[str, Any]]
    # User requests
    original_request: str
    user_input: str

    # Conversation history
    conversation_history: list[dict[str, str]]

    # Issue classification
    category: Literal[
        "bug",
        "new_feature",
        "enhancement",
        "configuration_operational",
        "duplicate",
        "unclassified"
    ]

    subcategory: str
    classification_reasoning: str
    classification_confidence: float

    # Gathered requirements
    collected_information: dict[str, Any]
    missing_information: list[str]
    follow_up_questions: list[str]

    # Requirement completeness
    is_complete: bool

    # Workflow status
    workflow_status: Literal[
        "new",
        "gathering_requirements",
        "waiting_for_user",
        "ready",
        "ready_for_investigation",
        "ready_for_product_definition",
        "ready_for_review",
        "agent_error",
        "error"
    ]

    # Error tracking
    error: str
