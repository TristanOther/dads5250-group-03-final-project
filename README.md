# AI Productivity Assistant

Final project for DADS5250, Group 3. The planned app helps users turn larger tasks into manageable steps, set priorities and deadlines, and check in on progress through a conversational interface.

## Run locally

Use Python 3.10 or newer. From the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows, activate the environment with `.venv\Scripts\activate` instead. The app currently displays a visual preview of the workspace. The chat and task features are not connected yet.

## Project structure

```text
app.py                 Streamlit entry point and workspace preview
.streamlit/config.toml Streamlit theme colors
requirements.txt       Python dependencies
```

## Team integration

- **Ana:** Streamlit setup, task breakdown with the user, progress check-ins, and output validation.
- **Tristan:** Chat window, input validation, document upload, repository coordination, and technical report draft.
- **Evan:** Task storage, priorities and deadlines, external integrations, and system validation.

`app.py` is the shared entry point. Tristan can replace the chat preview in the main column with the chat and upload interface. Evan can replace the example task cards in the side column with stored tasks. Before connecting the agent, the team should agree on the message input/output shape and a structured task format so Ana's task breakdown and Evan's storage use the same fields.

## Current scope

The current app provides a styled Streamlit shell and clearly labeled sample content only. The agent, document retrieval, storage, integrations, and scheduled check-ins are planned work.
