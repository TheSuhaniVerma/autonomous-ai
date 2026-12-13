
import os
import sqlite3

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from backend.agent.state import AgentState
from backend.agent.nodes import (
    classification_node,
    requirement_gathering_node,
    product_definition_node,
)
from backend.agent.routing import route_after_requirements


# ============================================================
# WORKFLOW NODES
# ============================================================

def wait_for_user_node(state: AgentState) -> dict:
    return {
        "workflow_status": "waiting_for_user"
    }


def bug_ready_node(state: AgentState) -> dict:
    return {
        "workflow_status": "ready_for_investigation"
    }


def other_ready_node(state: AgentState) -> dict:
    return {
        "workflow_status": "ready_for_review"
    }


# ============================================================
# GRAPH CONSTRUCTION
# ============================================================

def build_graph():

    os.makedirs("data", exist_ok=True)

    connection = sqlite3.connect(
        "data/checkpoints.sqlite",
        check_same_thread=False
    )

    checkpointer = SqliteSaver(connection)
    checkpointer.setup()

    workflow = StateGraph(AgentState)

    # Register workflow nodes.
    workflow.add_node(
        "classify",
        classification_node
    )

    workflow.add_node(
        "gather_requirements",
        requirement_gathering_node
    )

    workflow.add_node(
        "wait_for_user",
        wait_for_user_node
    )

    workflow.add_node(
        "bug_ready",
        bug_ready_node
    )

    workflow.add_node(
        "product_ready",
        product_definition_node
    )

    workflow.add_node(
        "other_ready",
        other_ready_node
    )

    # Initial workflow.
    workflow.add_edge(START, "classify")

    workflow.add_edge(
        "classify",
        "gather_requirements"
    )

    # Route based on requirement completeness and category.
    workflow.add_conditional_edges(
        "gather_requirements",
        route_after_requirements,
        {
            "wait_for_user": "wait_for_user",
            "bug_ready": "bug_ready",
            "product_ready": "product_ready",
            "other_ready": "other_ready"
        }
    )

    # End each workflow branch.
    workflow.add_edge("wait_for_user", END)
    workflow.add_edge("bug_ready", END)
    workflow.add_edge("product_ready", END)
    workflow.add_edge("other_ready", END)

    return workflow.compile(
        checkpointer=checkpointer
    )
