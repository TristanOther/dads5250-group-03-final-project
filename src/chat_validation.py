
from datetime import date
import re

from pydantic import BaseModel, Field, ValidationError, field_validator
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

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        if not value.strip():
            raise ValueError("Task title cannot be empty.")
        return value.strip()

    @field_validator("steps")
    @classmethod
    def validate_steps(cls, values):
        if any(not step.strip() for step in values):
            raise ValueError("Task steps cannot be empty.")
        return [step.strip() for step in values]

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value):
        if value is None:
            return None
        value = value.strip().lower()
        if value not in {"low", "medium", "high"}:
            raise ValueError("Priority must be low, medium, or high.")
        return value

    @field_validator("deadline")
    @classmethod
    def validate_deadline(cls, value):
        if value is None:
            return None
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError("Deadline must use YYYY-MM-DD format.")
        try:
            date.fromisoformat(value)
        except ValueError as error:
            raise ValueError("Deadline must be a valid date.") from error
        return value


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

    @field_validator("message")
    @classmethod
    def validate_message(cls, value):
        if not value.strip():
            raise ValueError("Assistant message cannot be empty.")
        return value.strip()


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
    """Check model output again before it reaches the UI or task approval flow."""
    try:
        if isinstance(response, AgentResponse):
            response = response.model_dump()
        return AgentResponse.model_validate(response)
    except (ValidationError, ValueError, TypeError) as error:
        raise ValueError("The AI returned an invalid response. Please try again.") from error
