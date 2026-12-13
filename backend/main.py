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

class ConflictResolutionRequest(BaseModel):
    selected_requirement: Literal["existing", "new"]
    reviewer: str = Field(min_length=2, max_length=100)
    reason: str = Field(min_length=5, max_length=1000)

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

        elif current_prd and current_prd != previous_prd:
            versions = result.get("prd_versions", [])

            db.add(AuditLog(
                issue_id=issue_id,
                action="prd_updated",
                details=(
                    f"PRD updated. "
                    f"Version: {len(versions)}"
                )
            ))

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


@app.post("/issues/{issue_id}/reclassify")
def reclassify_issue(
    issue_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Reassess an issue using its complete conversation."""

    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")

    config = get_thread_config(issue_id)
    graph = request.app.state.agent_graph
    previous_state = graph.get_state(config).values

    if not previous_state:
        raise HTTPException(
            status_code=409,
            detail="No saved conversation exists."
        )

    from backend.services.classification import classify_request

    history = previous_state.get("conversation_history", [])

    complete_context = "\n".join(
        f"{item.get('role', 'user')}: {item.get('content', '')}"
        for item in history
    )

    complete_context += (
        f"\nOriginal request: {issue.description}"
        f"\nPrevious classification: {issue.category}"
    )

    result = classify_request(complete_context)
    old_category = issue.category

    issue.category = result.category

    graph.update_state(
        config,
        {
            "category": result.category,
            "subcategory": result.subcategory,
            "classification_reasoning": result.reasoning,
            "classification_confidence": result.confidence,
        }
    )

    db.add(AuditLog(
        issue_id=issue_id,
        action="classification_reassessed",
        details=(
            f"Previous: {old_category}; "
            f"New: {result.category}; "
            f"Reason: {result.reasoning}"
        )
    ))

    db.commit()

    return {
        "issue_id": issue_id,
        "previous_category": old_category,
        "new_category": result.category,
        "reasoning": result.reasoning,
        "confidence": result.confidence,
        "reassessment_recorded": True
    }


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


# ============================================================
# HISTORICAL KNOWLEDGE RETRIEVAL
# ============================================================

@app.get("/knowledge/search")
def search_historical_knowledge(
    q: str = Query(min_length=3, max_length=300),
    db: Session = Depends(get_db)
):
    """
    Search historical issues and retrieve their audit history.
    Useful for identifying recurring or potentially duplicate issues.
    """

    terms = list(dict.fromkeys(
        word.lower()
        for word in q.split()
        if len(word) >= 3
    ))

    if not terms:
        raise HTTPException(
            status_code=400,
            detail="Enter at least one meaningful search term."
        )

    issues = db.query(Issue).order_by(
        Issue.created_at.desc()
    ).all()

    matches = []

    for issue in issues:
        searchable_text = (
            f"{issue.title} {issue.description}"
        ).lower()

        matched_terms = [
            term for term in terms
            if term in searchable_text
        ]

        if not matched_terms:
            continue

        score = len(matched_terms) / len(terms)

        logs = db.query(AuditLog).filter(
            AuditLog.issue_id == issue.id
        ).order_by(AuditLog.created_at.asc()).all()

        matches.append({
            "issue_id": issue.id,
            "title": issue.title,
            "description": issue.description,
            "category": issue.category,
            "status": issue.status,
            "matched_terms": matched_terms,
            "similarity_score": round(score, 2),
            "audit_history": [
                {
                    "action": log.action,
                    "details": log.details
                }
                for log in logs
            ]
        })

    matches.sort(
        key=lambda item: (
            item["similarity_score"],
            item["issue_id"]
        ),
        reverse=True
    )

    return {
        "query": q,
        "total_matches": len(matches),
        "historical_issues": matches[:5],
        "note": (
            "Keyword-based retrieval only. Similarity scores "
            "are not semantic similarity or proof of duplication. "
            "Verify historical evidence before reusing a resolution."
        )
    }


# ============================================================
# ISSUE OWNERSHIP AND LIFECYCLE
# ============================================================

class LifecycleNote(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


@app.post("/issues/{issue_id}/resolve")
def resolve_issue(
    issue_id: int,
    note: LifecycleNote,
    db: Session = Depends(get_db)
):
    """Mark an issue resolved and record the decision."""

    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")

    if issue.status == "resolved":
        raise HTTPException(
            status_code=409,
            detail="Issue is already resolved."
        )

    previous_status = issue.status
    issue.status = "resolved"

    db.add(AuditLog(
        issue_id=issue_id,
        action="issue_resolved",
        details=(
            f"Previous status: {previous_status}; "
            f"Resolution: {note.reason}"
        )
    ))

    db.commit()

    return {
        "issue_id": issue_id,
        "previous_status": previous_status,
        "status": issue.status,
        "resolution": note.reason
    }


@app.post("/issues/{issue_id}/reopen")
def reopen_issue(
    issue_id: int,
    note: LifecycleNote,
    db: Session = Depends(get_db)
):
    """Reopen an issue when its resolution is unsuccessful."""

    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")

    if issue.status != "resolved":
        raise HTTPException(
            status_code=409,
            detail="Only resolved issues can be reopened."
        )

    issue.status = "reopened"

    db.add(AuditLog(
        issue_id=issue_id,
        action="issue_reopened",
        details=f"Reason for reopening: {note.reason}"
    ))

    db.commit()

    return {
        "issue_id": issue_id,
        "status": issue.status,
        "reason": note.reason,
        "message": "Issue reopened for further investigation."
    }



@app.post("/issues/{issue_id}/resolve-conflict")
def resolve_conflict(
    issue_id: int,
    resolution: ConflictResolutionRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Resolve a stakeholder conflict through a human decision."""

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

    state = graph.get_state(config).values

    if not state:
        raise HTTPException(
            status_code=409,
            detail="No saved agent conversation exists."
        )

    collected = dict(state.get("collected_information", {}))
    conflicts = list(collected.get("_conflicts", []))

    unresolved = next(
        (
            conflict for conflict in conflicts
            if conflict.get("status") == "unresolved"
        ),
        None
    )

    if unresolved is None:
        raise HTTPException(
            status_code=409,
            detail="No unresolved stakeholder conflict found."
        )

    if resolution.selected_requirement == "existing":
        selected_value = unresolved["existing_value"]
    else:
        selected_value = unresolved["new_value"]

    # Update the accepted requirement.
    collected[unresolved["field"]] = selected_value

    # Mark the conflict as resolved.
    unresolved["status"] = "resolved"
    unresolved["selected_requirement"] = resolution.selected_requirement
    unresolved["selected_value"] = selected_value
    unresolved["reviewer"] = resolution.reviewer
    unresolved["reason"] = resolution.reason

    collected["_conflicts"] = conflicts

    # Remove conflict-specific missing information.
    missing = [
        item for item in state.get("missing_information", [])
        if item != "stakeholder_conflict_resolution"
    ]

    remaining_conflicts = [
        item for item in conflicts
        if item.get("status") == "unresolved"
    ]

    if remaining_conflicts:
        workflow_status = "waiting_for_user"
    elif missing:
        workflow_status = "waiting_for_user"
    elif issue.category == "bug":
        workflow_status = "ready_for_investigation"
    elif issue.category in ("new_feature", "enhancement"):
        workflow_status = "ready_for_product_definition"
    else:
        workflow_status = "ready_for_review"

    # Persist the decision in LangGraph checkpoint state.
    graph.update_state(
        config,
        {
            "collected_information": collected,
            "missing_information": missing,
            "workflow_status": workflow_status,
            "is_complete": len(missing) == 0,
            "follow_up_questions": []
        }
    )

    issue.status = workflow_status

    db.add(AuditLog(
        issue_id=issue_id,
        action="stakeholder_conflict_resolved",
        details=(
            f"Reviewer: {resolution.reviewer}; "
            f"Selected: {selected_value}; "
            f"Reason: {resolution.reason}"
        )
    ))

    db.add(Message(
        issue_id=issue_id,
        role="assistant",
        content=(
            f"Stakeholder conflict resolved. "
            f"Accepted requirement: {selected_value}"
        )
    ))

    db.commit()

    return {
        "issue_id": issue_id,
        "conflict_status": "resolved",
        "selected_requirement": selected_value,
        "reviewer": resolution.reviewer,
        "reason": resolution.reason,
        "workflow_status": workflow_status
    }


@app.get("/issues/{issue_id}/prd-versions")
def get_prd_versions(
    issue_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    issue = db.query(Issue).filter(
        Issue.id == issue_id
    ).first()

    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")

    config = get_thread_config(issue_id)

    state = request.app.state.agent_graph.get_state(config).values

    return {
        "issue_id": issue_id,
        "versions": state.get("prd_versions", [])
    }