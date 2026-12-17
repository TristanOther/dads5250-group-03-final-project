# AI Productivity Assistant

DADS5250 Group 3 final project. The goal is a conversational productivity assistant that helps a user turn larger goals into actionable steps, set priorities and deadlines, and check in on progress. The proposal also describes using uploaded documents as context and possibly connecting an external app such as Google Calendar.

## What works now

The current app is an **interactive UI prototype**, not the full AI system:

1. Use the top navigation to open **Conversation**, **Tasks**, or **Integrations**. In **Conversation**, type into the compact chat input or use a suggested prompt. Messages stay in the current Streamlit session.
2. Select **Make this a task** to turn that message into a task, or add a task directly in **Tasks**.
3. Mark a task complete, or select **Open chat** to open a conversation associated with its task ID. The original message is shown when the task came from the general conversation.
4. **Integrations** shows the planned document and calendar connection points. It does not connect to an external service yet.

Assistant replies are fixed placeholder text. Tasks and messages are held in `st.session_state`, so restarting or ending the session loses them. The app does not yet generate steps, infer priorities or deadlines, retrieve document content, send reminders, or call an AI agent.

## Run locally

Use Python 3.10 or newer. From the repository root, run Streamlit with the
project's virtual environment explicitly so it does not pick up another Python
installation (such as Anaconda):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.
If the default port is busy, add `--server.port PORT` to the Streamlit command,
replacing `PORT` with a free local port number.
Open the local URL printed by Streamlit and stop the server with `Ctrl+C`.
In an IDE, select `.venv/bin/python` (or `.venv\Scripts\python.exe` on Windows)
as the project interpreter before using its Run button. The chat agent needs
`OPENAI_API_KEY` in the environment for live responses.

## Folder structure

```text
.
├── app.py                  Streamlit entry point, styles, navigation, and local UI flows
├── requirements.txt        Python dependencies for the current prototype
├── .streamlit/
│   └── config.toml         Streamlit theme colors
├── .gitignore              Local environment and secret-file exclusions
├── .codex/
│   └── changes.md          Local change history
└── README.md               Setup and integration guide
```

`.venv/` is a local virtual environment created by the run instructions and is ignored by Git. As features grow, the agent, task storage, document retrieval, and integrations can move into separate Python modules; those modules do not exist yet.

## How the pieces fit together

```text
User message or document
    → input validation (Tristan)
    → agent + relevant document context (team integration)
    → proposed task/steps, priority, deadline, or progress response
    → output validation and user confirmation (Ana)
    → task storage (Evan)
    → later check-in or calendar action (Ana / Evan)
```

The proposal calls for structured outputs so a task can move between the agent, UI, and database without each part guessing at the format. The standalone Calendar tool below is separate from the UI and chat.

## Current in-memory data shapes

These are the exact shapes currently used inside `app.py`. They are implementation details of the UI prototype, **not yet an agreed backend contract**.

```python
message = {
    "role": "user",              # or "assistant"
    "content": "Prepare slides",
    "task_id": None,            # task UUID string when discussing a task
}

task = {
    "id": "uuid-string",
    "title": "Prepare slides",
    "done": False,
    "source_message": "Prepare slides",  # None for a task added directly
}
```

`task_id` is the link between a task and its dedicated conversation. General conversation messages use `None`. The UI filters messages by `task_id` when a user opens a task.

## Proposed integration contracts for the team

These are **suggestions to agree on before implementation**. They are not APIs implemented by this repository yet.

### 1. Chat and agent boundary — Tristan + Ana

A chat handler should receive a validated user message, conversation history, optional active task ID, and optional document references. It should return text for the chat and, when appropriate, a *draft* structured task. Keep a draft separate from a saved task until the user confirms it.

```python
handle_message(
    message: str,
    history: list[dict],
    active_task_id: str | None,
    document_ids: list[str],
) -> dict
```

Suggested result:

```json
{
  "reply": "We can start by outlining the presentation. Does this plan look right?",
  "task_draft": {
    "title": "Prepare final presentation",
    "steps": [
      {"title": "Outline the key points", "done": false},
      {"title": "Create the slides", "done": false}
    ],
    "priority": null,
    "deadline": null
  },
  "needs_confirmation": true
}
```

`reply` is always displayable text. `task_draft` may be `null` when no task is proposed. `priority` and `deadline` should remain `null` until known or confirmed; the agent should ask rather than present guesses as facts. Ana's output validation checks the result before the UI displays or saves it.

### 2. Confirmed task and storage boundary — Ana + Evan

After user confirmation, the UI should send a task with an ID and explicit steps to Evan's storage layer. The storage layer should return the saved task in the same agreed shape. Suggested fields:

```json
{
  "id": "uuid-string",
  "title": "Prepare final presentation",
  "steps": [
    {"id": "uuid-string", "title": "Outline the key points", "done": false}
  ],
  "priority": null,
  "deadline": null,
  "status": "in_progress",
  "source_message": "I need to prepare my final presentation"
}
```

Agree on allowed priority/status values, deadline timezone and format, and whether IDs are created by the UI or storage layer. The current `done` boolean is only a simple prototype and does not represent the planned step-level progress.

### 3. Documents and external apps — Tristan + Evan

For document upload, PDF, DOCX, TXT, and MD files are accepted in the chat window. Their contents is parsed into text and added to the conversation history to be stored.

... PLACEHHOLDER External apps PLACEHHOLDER...

## Read-only Google Calendar availability

Run these commands from the repository root with the virtual environment active.

1. Follow the [Google Calendar Python setup guide](https://developers.google.com/workspace/calendar/api/quickstart/python) to enable the Calendar API, configure OAuth consent and create a **Desktop app** client. Add your Google account as a test user if required. Use only `https://www.googleapis.com/auth/calendar.freebusy` for this project.
2. Create `~/.dads5250` under your home directory. Save the downloaded Desktop client JSON there as `credentials.json`. Keep this directory private and outside the repository.
3. Run `python -m src.calendar_auth` and complete consent in your browser. The command saves `token.json` beside the credentials. Queries refresh expired tokens automatically. Rerun this command if access is revoked or the client changes.
4. Adjust the timestamps below to cover a known busy period on your primary calendar. Compare the UTC intervals with your calendar.

```powershell
python -c "import asyncio; from src.calendar_client import get_calendar_availability as check; print(asyncio.run(check('2027-01-04T09:00:00-05:00', '2027-01-04T17:00:00-05:00')))"
```

The async helper launches `python -m src.calendar_server` over local stdio. The server exposes one tool, `get_calendar_availability(start, end)`. Both timestamps require a UTC offset or `Z`. The end is exclusive. The tool calls only [FreeBusy query](https://developers.google.com/workspace/calendar/api/v3/reference/freebusy/query) for `primary` and never reads or writes events.

Use `busy` and `free` only when `status` is `ok`. Each list contains UTC start/end pairs within the requested range. A status of `unknown` includes an error code and message and supplies no intervals. Never schedule based on that result.

Run the full offline suite with `python -m unittest discover -s tests`. No Google account or OAuth files are needed.

## Team responsibilities

- **Ana:** Streamlit setup, task breakdown with the user, progress check-ins, and output validation.
- **Tristan:** Chat window, input validation, document upload, repository coordination, and technical report draft.
- **Evan:** Task storage, priorities and deadlines, external integrations, and system validation.

The current chat UI is a working local prototype that can connect to the agent. The task UI is a local prototype that can connect to storage.

### TBD
 replace the temporary `local_reply` and session-only task list rather than duplicating these flows elsewhere.
