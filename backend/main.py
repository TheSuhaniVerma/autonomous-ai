
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import Base, engine, get_db
from backend.models.entities import Issue, Message, AuditLog
from backend.schemas.issue import IssueCreate, IssueResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Autonomous AI Product & Engineering Agent",
    description="AI-powered issue understanding and resolution platform",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/")
def home():
    return {
        "message": "Autonomous AI Agent API is running!"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.post("/issues", response_model=IssueResponse)
def create_issue(
    issue: IssueCreate,
    db: Session = Depends(get_db)
):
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

    audit = AuditLog(
        issue_id=new_issue.id,
        action="issue_created",
        details="New issue submitted by user."
    )

    db.add(initial_message)
    db.add(audit)

    db.commit()
    db.refresh(new_issue)

    return new_issue


@app.get("/issues", response_model=list[IssueResponse])
def get_issues(db: Session = Depends(get_db)):
    return (
        db.query(Issue)
        .order_by(Issue.created_at.desc())
        .all()
    )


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
