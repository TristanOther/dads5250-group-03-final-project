"""Streamlit workspace for the AI Productivity Assistant prototype."""

from uuid import uuid4

import streamlit as st

# Import the chat service helper.
from src.chat_service import process_chat


st.set_page_config(
    page_title="AI Productivity Assistant",
    page_icon="✓",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.html(
    """
    <style>
      .app-header { display: flex; align-items: center; gap: 12px; padding: 0 0 16px; border-bottom: 1px solid #e0e5df; }
      .app-logo { display: grid; place-items: center; width: 38px; height: 38px; flex: none; border-radius: 10px; background: #365c49; color: white; font: 700 23px/1 system-ui, sans-serif; }
      .app-header h1 { color: #26372e; font: 650 1rem/1.3 system-ui, sans-serif; margin: 0; }
      .app-header p { color: #68736b; font: 400 .75rem/1.4 system-ui, sans-serif; margin: 0; }
      div[role="radiogroup"] { gap: 1.3rem; border-bottom: 1px solid #e0e5df; }
      div[role="radiogroup"] label { padding: .6rem 0; border-bottom: 2px solid transparent; }
      div[role="radiogroup"] label:has(input:checked) { border-bottom-color: #365c49; color: #365c49; }
      .app-welcome { text-align: center; margin: 3.8rem 0 1.9rem; }
      .app-spark { display: grid; place-items: center; width: 58px; height: 58px; margin: 0 auto 1.25rem; border-radius: 15px; background: #e6eee5; color: #365c49; font: 400 2rem/1 system-ui, sans-serif; }
      .app-welcome h2 { color: #26372e; font: 650 2.15rem/1.2 system-ui, sans-serif; letter-spacing: -.035em; margin: 0 0 .5rem; }
      .app-welcome p { color: #68736b; font: 400 .94rem/1.5 system-ui, sans-serif; margin: 0; }
      .app-suggestion-help { color: #68736b; font: 400 .75rem/1.4 system-ui, sans-serif; margin-top: -.45rem; }
      .app-footer { text-align: center; color: #78837b; font: 400 .75rem/1.5 system-ui, sans-serif; margin-top: 1.25rem; }
      .app-section-label { color: #67786b; font: 650 .75rem/1.4 system-ui, sans-serif; letter-spacing: .07em; text-transform: uppercase; margin: 1.8rem 0 .4rem; }
      .app-integration { padding: .45rem 0; }
      .app-integration strong { color: #28332b; }
      .app-integration span { color: #708075; font-size: .82rem; }
      @media (max-width: 640px) { .app-welcome { margin-top: 2rem; } .app-welcome h2 { font-size: 1.7rem; } }
    </style>
    """
)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "tasks" not in st.session_state:
    st.session_state.tasks = []
if "page" not in st.session_state:
    st.session_state.page = "Conversation"
if "active_task_id" not in st.session_state:
    st.session_state.active_task_id = None
if "pending_tasks" not in st.session_state:
    st.session_state.pending_tasks = []


def show_page(name):
    st.session_state.page = name


def open_task(task_id):
    st.session_state.active_task_id = task_id
    st.session_state.page = "Conversation"


def create_task_from_message(message):
    st.session_state.tasks.append(
        {"id": str(uuid4()), "title": message[:100], "done": False, "source_message": message}
    )
    st.session_state.page = "Tasks"

###########################
def local_reply(message, task):
    """Temporary response until the team connects the agent."""
    if task:
        return (
            f"We're working on **{task['title']}**. Tell me what you've done "
            "or where you're stuck. I can keep this conversation linked to the task."
        )
    return (
        "I saved your message in this conversation. You can create a task from it "
        "below, then return here to discuss its progress. AI task breakdown is not connected yet."
    )

def get_ai_reply(message, task_id=None):
    """Process a message using the AI chat service."""

    history = [
        {"role": item["role"], "content": item["content"]}
        for item in st.session_state.messages
        if item["task_id"] == task_id
    ]

    return process_chat(message, history)

###########################

def send_example(message):
    try:
        response = get_ai_reply(message)

        st.session_state.messages.append({
            "role": "user",
            "content": message,
            "task_id": None
        })

        st.session_state.messages.append({
            "role": "assistant",
            "content": response.message,
            "task_id": None
        })

        st.session_state.pending_tasks = [
            task.model_dump() for task in response.tasks
        ]

    except (ValueError, RuntimeError) as error:
        st.error(str(error))


st.html(
    """
    <div class="app-header">
      <span class="app-logo" aria-hidden="true">✓</span>
      <div><h1>AI Productivity Assistant</h1><p>Your personal productivity coach</p></div>
    </div>
    """
)
page = st.radio(
    "Workspace section",
    ("Conversation", "Tasks", "Integrations"),
    key="page",
    horizontal=True,
    label_visibility="collapsed",
)

if page == "Conversation":
    active_task = next(
        (task for task in st.session_state.tasks if task["id"] == st.session_state.active_task_id),
        None,
    )
    visible_messages = [
        message for message in st.session_state.messages
        if message["task_id"] == st.session_state.active_task_id
    ]

    if active_task:
        st.subheader(active_task["title"])
        if active_task["source_message"]:
            st.caption(f'Created from your message: “{active_task["source_message"]}”')
        if st.button("Back to general conversation"):
            st.session_state.active_task_id = None
            st.rerun()
    elif not visible_messages:
        st.html(
            """
            <div class="app-welcome">
              <div class="app-spark" aria-hidden="true">✦</div>
              <h2>Let's make things happen.</h2>
              <p>Tell me what you need to do. We'll figure out the next steps together.</p>
            </div>
            """
        )

    for message in visible_messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    if not active_task:
        latest = next(
            (message["content"] for message in reversed(visible_messages) if message["role"] == "user"),
            None,
        )
        if latest:
            st.button("Make this a task", on_click=create_task_from_message, args=(latest,))
        else:
            examples = (
                ("▤  Plan a project", "Create actionable steps", "Plan my final project"),
                ("☷  Break down a task", "Make big tasks manageable", "Break down a big task"),
                ("⚑  Prioritize my day", "Focus on what matters", "Help me decide what to do first"),
            )
            for column, (label, help_text, example) in zip(st.columns(3, gap="small"), examples):
                with column:
                    with st.container(border=True):
                        st.button(
                            label,
                            key=f'example_{example}',
                            on_click=send_example,
                            args=(example,),
                            use_container_width=True,
                        )
                        st.html(f'<div class="app-suggestion-help">{help_text}</div>')

    with st.container():
        prompt = st.chat_input("What would you like to work on?")
    if prompt and prompt.strip():
        try:
            response = get_ai_reply(
                prompt.strip(),
                st.session_state.active_task_id
            )

            st.session_state.messages.append({
                "role": "user",
                "content": prompt.strip(),
                "task_id": st.session_state.active_task_id
            })

            st.session_state.messages.append({
                "role": "assistant",
                "content": response.message,
                "task_id": st.session_state.active_task_id
            })

            # Save suggested tasks for the UI to handle.
            st.session_state.pending_tasks = [
                task.model_dump()
                for task in response.tasks
            ]

            st.rerun()

        except (ValueError, RuntimeError) as error:
            st.error(str(error))
    if st.session_state.pending_tasks:
        st.subheader("Suggested Tasks")

        for index, task in enumerate(st.session_state.pending_tasks):
            with st.container(border=True):
                st.write(f"**{task['title']}**")

                if task["priority"]:
                    st.caption(f"Priority: {task['priority']}")

                if task["deadline"]:
                    st.caption(f"Deadline: {task['deadline']}")

                for step in task["steps"]:
                    st.write(f"- {step}")

                if st.button(
                    "Add to my tasks",
                    key=f"approve_task_{index}"
                ):
                    st.session_state.tasks.append({
                        "id": str(uuid4()),
                        "title": task["title"],
                        "done": False,
                        "source_message": None,
                        "priority": task["priority"],
                        "deadline": task["deadline"],
                        "steps": [
                            {"title": step, "done": False}
                            for step in task["steps"]
                        ]
                    })

                    st.session_state.pending_tasks.pop(index)
                    st.rerun()
    st.html('<div class="app-footer">Plan smarter. Make progress. Stay accountable.</div>')

elif page == "Tasks":
    st.html('<div class="app-section-label">Your plan</div>')
    st.subheader("Tasks")
    tasks = st.session_state.tasks
    if tasks:
        for task in tasks:
            checkbox_key = f'done_{task["id"]}'
            if checkbox_key in st.session_state:
                task["done"] = st.session_state[checkbox_key]
        completed = sum(task["done"] for task in tasks)
        st.progress(completed / len(tasks), text=f"{completed} of {len(tasks)} tasks completed")
    else:
        st.caption("Keep track of your next steps here.")

    with st.form("new_task", clear_on_submit=True):
        title = st.text_input("Add a task", placeholder="e.g. Prepare the final presentation")
        submitted = st.form_submit_button("Add task")
    if submitted:
        if title.strip():
            st.session_state.tasks.append(
                {"id": str(uuid4()), "title": title.strip(), "done": False, "source_message": None}
            )
            st.rerun()
        st.warning("Enter a task name first.")

    if not tasks:
        st.info("No tasks yet. Add one above or create one from a conversation message.")
    for task in tasks:
        st.divider()
        task_col, action_col = st.columns([4, 1], gap="small")
        with task_col:
            checked = st.checkbox(task["title"], value=task["done"], key=f'done_{task["id"]}')
            task["done"] = checked
            details = ["Completed" if checked else "In progress"]
            if task.get("priority"):
                details.append(f"Priority: {task['priority']}")
            if task.get("deadline"):
                details.append(f"Due: {task['deadline']}")
            if task.get("steps"):
                completed_steps = sum(step.get("done", False) for step in task["steps"])
                details.append(f"{completed_steps}/{len(task['steps'])} steps")
            st.caption(" · ".join(details))
        with action_col:
            st.button(
                "Open chat",
                key=f'discuss_{task["id"]}',
                on_click=open_task,
                args=(task["id"],),
                use_container_width=True,
            )

else:
    st.html('<div class="app-section-label">Connected context</div>')
    st.subheader("Integrations")
    st.caption("Connections described in the project plan will appear here when implemented.")
    st.divider()
    st.html(
        '<div class="app-integration"><strong>Documents</strong> &nbsp; <span>Not connected</span></div>'
    )
    st.write("Use uploaded requirements and project files as context for task planning. Upload is being developed separately.")
    st.divider()
    st.html(
        '<div class="app-integration"><strong>Google Calendar</strong> &nbsp; <span>Not connected</span></div>'
    )
    st.write("Calendar availability may help with deadlines and scheduling when this integration is added.")
