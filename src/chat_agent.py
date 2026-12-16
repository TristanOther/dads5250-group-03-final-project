# Package Imports
import os
from dotenv import load_dotenv
from openai import OpenAI

# Helper Imports
from src.chat_validation import AgentResponse

# Load env variables.
load_dotenv()

# Connect to the OpenAI model.
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
MODEL = "gpt-5.4-mini"

# System prompt for the agent.
SYSTEM_PROMPT = """
You are an AI productivity assistant.

Your purpose is to help users organize their responsibilities,
break down large projects, prioritize work, and stay accountable.

Behavior:
1. Communicate naturally and conversationally.
2. Help users turn vague ideas into actionable tasks.
3. Ask clarifying questions when important details are missing.
4. Break large tasks into smaller, manageable steps.
5. Suggest realistic priorities and deadlines when appropriate.
6. Never invent deadlines or claim the user agreed to something.
7. Be encouraging without being overly persistent.
8. Help users overcome procrastination by suggesting manageable
   next steps.

Task creation:
- Return task suggestions when the user expresses an intention
  to complete something.
- Do not create duplicate tasks unnecessarily.
- If a task needs clarification, ask the user a question.
- Tasks are suggestions and must be approved by the user
  before being added to their task list.

Return a conversational message and any relevant task suggestions.
"""

def prompt_agent(message, history):
    """Send the conversation to the OpenAI agent."""

    conversation = history + [
        {"role": "user", "content": message}
    ]

    response = client.responses.parse(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=conversation,
        text_format=AgentResponse,
    )

    if response.output_parsed is None:
        raise ValueError("The AI did not return a valid structured response.")

    return response.output_parsed
