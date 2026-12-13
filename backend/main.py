from typing import Literal
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session

from backend.database import Base, engine, get_db
from backend.models.entities import Issue, Message, AuditLog
from backend.schemas.issue import (
    IssueCreate,
    IssueResponse,
    MessageCreate
)
from backend.agent.graph import build_graph
from backend.services.bug_investigator import (
    investigate_collection_dashboard
)

class ReviewRequest(BaseModel):
    reviewer: str = Field(min_length=2, max_length=100)
    decision: Literal["approved", "changes_requested"]
    comments: str = Field(default="", max_length=2000)

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)

    # Build the graph once and reuse it.
    app.state.agent_graph = build_graph()

    yield


app = FastAPI(
    title="Autonomous AI Product & Engineering Agent",
    description="AI-powered issue understanding and engineering workflow",
    version="1.0.0",
    lifespan=lifespan
)


# ============================================================
# BASIC ENDPOINTS
# ============================================================

@app.get("/")
def home():
    return {
        "message": "Autonomous AI Agent API is running!"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# ============================================================
# HELPERS
# ============================================================

def get_thread_config(issue_id: int) -> dict:
    return {
        "configurable": {
            "thread_id": f"issue-{issue_id}"
        }
    }


def get_agent_reply(issue_id: int, result: dict) -> dict:
    """Convert graph output into an API response."""

    return {
        "issue_id": issue_id,
        "category": result.get("category", "unclassified"),
        "status": result.get("workflow_status", "unknown"),
        "collected_information": result.get(
            "collected_information", {}
        ),
        "missing_information": result.get(
            "missing_information", []
        ),
        "follow_up_questions": result.get(
            "follow_up_questions", []
        ),
        "reasoning": result.get(
            "classification_reasoning", ""
        ),
        "prd": result.get("prd")
    }


def record_prd_generation(
    db: Session,
    issue_id: int,
    prd: dict
):
    """Record PRD generation in the audit history."""

    if prd:
        db.add(AuditLog(
            issue_id=issue_id,
            action="prd_generated",
            details="First-draft Product Requirements Document generated."
        ))


# ============================================================
# CREATE ISSUE
# ============================================================

@app.post("/issues")
def create_issue(
    issue: IssueCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create an issue and start its AI conversation."""

    new_issue = Issue(
        title=issue.title,
        description=issue.description
    )

    db.add(new_issue)
    db.flush()

    initial_message = Message(
        issue_id=new_issue.id,
        role="user",
        content=issue.description
    )

    db.add(initial_message)

    db.add(AuditLog(
        issue_id=new_issue.id,
        action="issue_created",
        details="New issue submitted by user."
    ))

    db.commit()
    db.refresh(new_issue)

    thread_id = f"issue-{new_issue.id}"

    initial_state = {
        "conversation_id": thread_id,
        "original_request": issue.description,
        "user_input": issue.description,
        "conversation_history": [
            {
                "role": "user",
                "content": issue.description
            }
        ],
        "collected_information": {},
        "missing_information": []
    }

    config = get_thread_config(new_issue.id)

    try:
        graph = request.app.state.agent_graph

        result = graph.invoke(
            initial_state,
            config=config
        )

        new_issue.category = result.get(
            "category", "unclassified"
        )

        new_issue.status = result.get(
            "workflow_status", "new"
        )

        questions = result.get("follow_up_questions", [])

        assistant_content = (
            "\n".join(questions)
            if questions
            else (
                "Your request has been understood and "
                "is ready for the next workflow action."
            )
        )

        db.add(Message(
            issue_id=new_issue.id,
            role="assistant",
            content=assistant_content
        ))

        record_prd_generation(
            db,
            new_issue.id,
            result.get("prd")
        )

        db.add(AuditLog(
            issue_id=new_issue.id,
            action="agent_intake_completed",
            details=(
                f"Classification: {new_issue.category}; "
                f"status: {new_issue.status}"
            )
        ))

        db.commit()
        db.refresh(new_issue)

        return {
            **get_agent_reply(new_issue.id, result),
            "title": new_issue.title,
            "description": new_issue.description
        }

    except Exception as error:
        db.rollback()

        new_issue = db.query(Issue).filter(
            Issue.id == new_issue.id
        ).first()

        if new_issue:
            new_issue.status = "agent_error"

            db.add(AuditLog(
                issue_id=new_issue.id,
                action="agent_execution_failed",
                details=str(error)[:1000]
            ))

            db.commit()

        raise HTTPException(
            status_code=503,
            detail=(
                "Issue was saved, but the AI agent could not "
                "process it. Please retry."
            )
        )


# ============================================================
# CONTINUE CONVERSATION
# ============================================================

@app.post("/issues/{issue_id}/messages")
def continue_conversation(
    issue_id: int,
    message: MessageCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Continue an existing issue conversation."""

    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(
            status_code=404,
            detail="Issue not found"
        )

    config = get_thread_config(issue_id)
    graph = request.app.state.agent_graph

    previous_state = graph.get_state(config).values

    if not previous_state:
        raise HTTPException(
            status_code=409,
            detail="No saved agent conversation exists for this issue."
        )

    previous_prd = previous_state.get("prd")

    # Save the user's message.
    db.add(Message(
        issue_id=issue_id,
        role="user",
        content=message.content
    ))

    db.commit()

    history = previous_state.get(
        "conversation_history", []
    )

    updated_history = history + [
        {
            "role": "user",
            "content": message.content
        }
    ]

    try:
        result = graph.invoke(
            {
                "user_input": message.content,
                "conversation_history": updated_history
            },
            config=config
        )

        issue.category = result.get(
            "category", issue.category
        )

        issue.status = result.get(
            "workflow_status", issue.status
        )

        questions = result.get(
            "follow_up_questions", []
        )

        assistant_content = (
            "\n".join(questions)
            if questions
            else (
                "Thank you. Your information has been recorded."
            )
        )

        db.add(Message(
            issue_id=issue_id,
            role="assistant",
            content=assistant_content
        ))

        # Record PRD generation only when it first appears.
        current_prd = result.get("prd")

        if current_prd and not previous_prd:
            record_prd_generation(
                db,
                issue_id,
                current_prd
            )

        db.add(AuditLog(
            issue_id=issue_id,
            action="conversation_updated",
            details=f"Agent status: {issue.status}"
        ))

        db.commit()
        db.refresh(issue)

        return get_agent_reply(issue_id, result)

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail=(
                "The agent could not process your message. "
                "Your issue remains saved."
            )
        )


# ============================================================
# RETRIEVE GENERATED PRD
# ============================================================

@app.get("/issues/{issue_id}/prd")
def get_prd(
    issue_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Retrieve the PRD saved in the LangGraph checkpoint."""

    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(
            status_code=404,
            detail="Issue not found"
        )

    graph = request.app.state.agent_graph
    config = get_thread_config(issue_id)

    checkpoint = graph.get_state(config)
    state = checkpoint.values

    prd = state.get("prd")

    if not prd:
        raise HTTPException(
            status_code=404,
            detail="PRD has not been generated for this issue yet."
        )

    return {
        "issue_id": issue_id,
        "title": issue.title,
        "status": issue.status,
        "prd": prd
    }


# ============================================================
# GET ALL ISSUES
# ============================================================

@app.get("/issues", response_model=list[IssueResponse])
def get_issues(db: Session = Depends(get_db)):
    return (
        db.query(Issue)
        .order_by(Issue.created_at.desc())
        .all()
    )


# ============================================================
# GET SINGLE ISSUE
# ============================================================

@app.get("/issues/{issue_id}", response_model=IssueResponse)
def get_issue(
    issue_id: int,
    db: Session = Depends(get_db)
):
    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(
            status_code=404,
            detail="Issue not found"
        )

    return issue


# ============================================================
# GET CONVERSATION MESSAGES
# ============================================================

@app.get("/issues/{issue_id}/messages")
def get_messages(
    issue_id: int,
    db: Session = Depends(get_db)
):
    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(
            status_code=404,
            detail="Issue not found"
        )

    messages = db.query(Message).filter(
        Message.issue_id == issue_id
    ).order_by(Message.created_at.asc()).all()

    return [
        {
            "role": item.role,
            "content": item.content,
            "created_at": item.created_at
        }
        for item in messages
    ]


@app.post("/issues/{issue_id}/review")
def review_prd(
    issue_id: int,
    review: ReviewRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Record a human decision on a generated PRD."""

    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")

    graph = request.app.state.agent_graph
    config = get_thread_config(issue_id)
    state = graph.get_state(config).values

    if not state or not state.get("prd"):
        raise HTTPException(
            status_code=409,
            detail="No generated PRD is available for review."
        )

    if issue.status not in ["ready_for_review", "changes_requested"]:
        raise HTTPException(
            status_code=409,
            detail="Issue is not awaiting PRD review."
        )

    issue.status = review.decision

    db.add(AuditLog(
        issue_id=issue_id,
        action=f"prd_{review.decision}",
        details=(
            f"Reviewer: {review.reviewer}; "
            f"Comments: {review.comments}"
        )
    ))

    db.commit()

    return {
        "issue_id": issue_id,
        "status": issue.status,
        "reviewer": review.reviewer,
        "decision": review.decision,
        "comments": review.comments
    }


@app.get("/issues/{issue_id}/audit")
def get_issue_audit(
    issue_id: int,
    db: Session = Depends(get_db)
):
    """Retrieve the audit history of an issue."""

    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(
            status_code=404,
            detail="Issue not found"
        )

    logs = db.query(AuditLog).filter(
        AuditLog.issue_id == issue_id
    ).order_by(AuditLog.created_at.asc()).all()

    return [
        {
            "action": log.action,
            "details": log.details,
            "created_at": log.created_at
        }
        for log in logs
    ]



# ============================================================
# AUTONOMOUS BUG INVESTIGATION
# ============================================================


@app.post("/issues/{issue_id}/investigate")
def investigate_bug(
    issue_id: int,
    request: Request,
    simulate_failure: bool = Query(default=False),
    db: Session = Depends(get_db)
):
    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(
            status_code=404,
            detail="Issue not found"
        )

    if issue.category != "bug":
        raise HTTPException(
            status_code=409,
            detail="Only bug-classified issues can be investigated."
        )

    if issue.status != "ready_for_investigation":
        raise HTTPException(
            status_code=409,
            detail="Issue is not ready for investigation."
        )

    result = investigate_collection_dashboard(
        simulate_failure=simulate_failure
    )

    action = (
        "bug_investigation_tests_failed"
        if not result["tests_passed"]
        else "bug_investigation_completed"
    )

    db.add(AuditLog(
        issue_id=issue_id,
        action=action,
        details=(
            f"Investigation status: {result['investigation_status']}; "
            f"tests passed: {result['tests_passed']}; "
            f"failure simulation: {simulate_failure}"
        )
    ))

    db.commit()

    return {
        "issue_id": issue_id,
        **result
    }
