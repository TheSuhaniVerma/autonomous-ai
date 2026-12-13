
from pydantic import BaseModel, Field
from typing import Literal
import json

from backend.services.ollama_service import OLLAMA_MODEL
import ollama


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

    Rules:
    - Incorrect existing behaviour is a bug.
    - A request for entirely new functionality is a new_feature.
    - Improving existing functionality is an enhancement.
    - Environment, access, settings or operational problems are
      configuration_operational.
    - A repeated report of an already known issue is a duplicate.
    - If evidence is insufficient, use unclassified.

    Do not invent facts.
    Identify the missing information needed to proceed.

    User request:
    {description}
    """

    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are a precise product and engineering issue classifier."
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

    return ClassificationResult.model_validate(data)
