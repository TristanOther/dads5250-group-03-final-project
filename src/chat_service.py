
# Import input/output validation functions.
from src.chat_validation import validate_input, check_scope, validate_output, AgentResponse
# Import agent prompting function.
from src.chat_agent import prompt_agent

def process_chat(message, history=None, document_context="", *, planning_context=None):
    """
    Main chat helper function.
    Processes chat message with optional document upload.

    Workflow:
        1. Validate user input
        2. Prompt the AI agent
        3. Validate AI output
        4. Return validated response
    """

    if planning_context is not None:
        history, document_context = [], ""
    elif history is None:
        history = []

    try:
        # Step 1: Input validation
        message, history = validate_input(message, history, document_context)

        if not isinstance(document_context, str):
            raise ValueError("Invalid document context.")

        scope_result = check_scope(message, document_context)

        if not scope_result["in_scope"]:
            REFUSAL_MESSAGE = (
                "I'm designed to help with productivity, task management, "
                "project planning, prioritization, and organizing information. "
                "I can also help turn uploaded documents into actionable tasks. "
                "Could you ask me something related to those areas?"
            )
            
            return AgentResponse(
                message=REFUSAL_MESSAGE,
                suggested_tasks=[]
            )

        # Step 2: Prompt AI agent
        if planning_context is not None:
            response = prompt_agent(message, history, planning_context=planning_context)
        else:
            response = prompt_agent(message, history, document_context)

        # Step 3: Output validation
        response = validate_output(response)

        return response

    except ValueError:
        raise

    except Exception as error:
        # Log technical errors on the server, not in the chat.
        print(f"Chat service error: {error}")
        raise RuntimeError(
            "The AI assistant encountered an error. Please try again."
        ) from error
