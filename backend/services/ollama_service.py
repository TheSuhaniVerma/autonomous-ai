
import ollama
import os
from dotenv import load_dotenv

load_dotenv()

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:1.7b")


def generate_response(prompt: str) -> str:
    """
    Generate a response using the locally running Ollama model.
    """

    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    try:
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an AI Product and Engineering Agent. "
                        "Analyze user requests carefully. "
                        "Be precise, structured, and do not invent facts."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            options={"temperature": 0.2}
        )

        return response.message.content.strip()

    except Exception as error:
        raise RuntimeError(
            f"Could not generate response using Ollama: {error}"
        ) from error
