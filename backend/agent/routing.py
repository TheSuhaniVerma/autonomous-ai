
from typing import Literal

from backend.agent.state import AgentState


def route_after_requirements(
    state: AgentState,
) -> Literal["wait_for_user", "bug_ready", "product_ready", "other_ready"]:

    if not state.get("is_complete", False):
        return "wait_for_user"

    category = state.get("category", "unclassified")

    if category == "bug":
        return "bug_ready"

    if category in ("new_feature", "enhancement"):
        return "product_ready"

    return "other_ready"
