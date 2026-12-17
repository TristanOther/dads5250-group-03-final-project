
# Import input/output validation functions.
from src.chat_validation import validate_input, validate_output
# Import agent prompting function.
from src.chat_agent import prompt_agent

def process_chat(message, history=None, document_context=""):
    """
    Main chat helper function.
    Processes chat message with optional document upload.

    Workflow:
        1. Validate user input
        2. Prompt the AI agent
        3. Validate AI output
        4. Return validated response
    """

    if history is None:
        history = []

    try:
        # Step 1: Input validation
        message, history = validate_input(message, history)

        if not isinstance(document_context, str):
            raise ValueError("Invalid document context.")

        # Step 2: Prompt AI agent
        response = prompt_agent(
            message,
            history,
            document_context
        )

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
