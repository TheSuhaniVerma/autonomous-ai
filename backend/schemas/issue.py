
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
