
from pydantic import BaseModel, Field, ConfigDict


class IssueCreate(BaseModel):
    title: str = Field(
        min_length=3,
        max_length=255,
        description="Short title describing the issue"
    )

    description: str = Field(
        min_length=5,
        description="Detailed description of the issue"
    )


class IssueResponse(BaseModel):
    id: int
    title: str
    description: str
    category: str
    status: str

    model_config = ConfigDict(from_attributes=True)



class MessageCreate(BaseModel):
    content: str = Field(
        min_length=1,
        description="The user's follow-up message"
    )


class AgentReply(BaseModel):
    issue_id: int
    category: str
    status: str
    collected_information: dict[str, str]
    missing_information: list[str]
    follow_up_questions: list[str]
    reasoning: str = ""
