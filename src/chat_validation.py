
from pydantic import BaseModel, Field, ValidationError
from typing import Optional


# -----------------------------------------
# AI RESPONSE STRUCTURE
# -----------------------------------------

class TaskSuggestion(BaseModel):
    title: str = Field(description="Short, actionable task title")
    priority: Optional[str] = Field(
        default=None,
        description="Low, Medium, or High"
    )
    deadline: Optional[str] = Field(
        default=None,
        description="Deadline in YYYY-MM-DD format, if known"
    )
    steps: list[str] = Field(
        default_factory=list,
        description="Suggested steps to complete the task"
    )


class AgentResponse(BaseModel):
    message: str = Field(
        description="Natural language response to the user"
    )
    tasks: list[TaskSuggestion] = Field(
        default_factory=list,
        description="Tasks suggested based on the conversation"
    )
    needs_clarification: bool = Field(
        default=False,
        description="Whether additional information is needed"
    )


# -----------------------------------------
# INPUT VALIDATION
# -----------------------------------------

def validate_input(message, history):
    """Validate user input and conversation history."""

    if not isinstance(message, str):
        raise ValueError("Message must be text.")

    message = message.strip()

    if not message:
        raise ValueError("Message cannot be empty.")

    if len(message) > 5000:
        raise ValueError("Message is too long.")

    if not isinstance(history, list):
        raise ValueError("Conversation history must be a list.")

    valid_roles = {"user", "assistant"}

    clean_history = []

    for item in history:
        if not isinstance(item, dict):
            raise ValueError("Invalid conversation history.")

        if item.get("role") not in valid_roles:
            raise ValueError("Invalid message role.")

        if not isinstance(item.get("content"), str):
            raise ValueError("Invalid message content.")

        clean_history.append({
            "role": item["role"],
            "content": item["content"]
        })

    return message, clean_history


# -----------------------------------------
# OUTPUT VALIDATION
# -----------------------------------------

def validate_output(response):
    # stub
    return response