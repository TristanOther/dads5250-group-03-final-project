"""Create and read confirmed tasks in an explicitly initialized SQLite database."""

import sqlite3
from contextlib import closing
from uuid import UUID, uuid4

from .database import DEFAULT_DB_PATH, get_connection


def _validate_id(value):
    """Validate a UUID string without changing the caller's identifier."""
    if not isinstance(value, str):
        raise ValueError("Expected a UUID string")
    parsed = UUID(value)
    if value.lower() not in (str(parsed), parsed.hex):
        raise ValueError("Invalid UUID formatting")
    return value


def _record_id(record):
    if not isinstance(record, dict):
        raise ValueError("Each task and step must be a dictionary")
    title = record.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Each task and step needs a nonblank title")
    return _validate_id(record["id"]) if "id" in record else str(uuid4())


def _read_tasks(connection, task_id=None):
    """Group one ordered LEFT JOIN into tasks, including those with no steps."""
    query = """
        SELECT t.id, t.title, t.priority, t.deadline, t.status, t.source_message,
               s.id AS step_id, s.title AS step_title, s.done
        FROM tasks AS t LEFT JOIN steps AS s ON s.task_id = t.id
    """
    parameters = ()
    if task_id is not None:
        query += " WHERE t.id = ?"
        parameters = (task_id,)
    query += " ORDER BY t.rowid, s.position"

    connection.row_factory = sqlite3.Row
    tasks = []
    for row in connection.execute(query, parameters):
        if not tasks or tasks[-1]["id"] != row["id"]:
            tasks.append({
                "id": row["id"],
                "title": row["title"],
                "steps": [],
                "priority": row["priority"],
                "deadline": row["deadline"],
                "status": row["status"],
                "source_message": row["source_message"],
            })
        if row["step_id"] is not None:
            tasks[-1]["steps"].append({
                "id": row["step_id"],
                "title": row["step_title"],
                "done": bool(row["done"]),
            })
    return tasks


def create_task(task, db_path=None):
    """Save a confirmed task and its ordered steps atomically and return the saved record.

    Invalid input shapes raise ValueError. SQLite reports duplicate IDs and
    schema constraint violations as sqlite3.IntegrityError.
    """
    task_id = _record_id(task)
    steps = task.get("steps", [])
    if not isinstance(steps, list):
        raise ValueError("steps must be a list")
    for field in ("priority", "deadline", "source_message"):
        if task.get(field) is not None and not isinstance(task[field], str):
            raise ValueError(f"{field} must be a string or None")

    # Omit an absent status so the schema supplies its default.
    columns = ["id", "title", "priority", "deadline", "source_message"]
    if "status" in task:
        if not isinstance(task["status"], str):
            raise ValueError("status must be a string")
        columns.append("status")
    values = [task_id] + [task.get(field) for field in columns[1:]]
    placeholders = ", ".join("?" for _ in columns)
    insert = f"INSERT INTO tasks ({', '.join(columns)}) VALUES ({placeholders})"

    path = DEFAULT_DB_PATH if db_path is None else db_path
    with closing(get_connection(path)) as connection, connection:
        connection.execute(insert, values)
        for position, step in enumerate(steps):
            step_id = _record_id(step)
            done = step.get("done", False)
            if not isinstance(done, bool):
                raise ValueError("Step done must be a boolean")
            connection.execute(
                "INSERT INTO steps (id, task_id, title, position, done) VALUES (?, ?, ?, ?, ?)",
                (step_id, task_id, step["title"], position, done),
            )
        return _read_tasks(connection, task_id)[0]


def get_task(task_id, db_path=None):
    """Return a task by UUID, or None if that UUID is absent."""
    _validate_id(task_id)
    path = DEFAULT_DB_PATH if db_path is None else db_path
    with closing(get_connection(path)) as connection:
        tasks = _read_tasks(connection, task_id)
        return tasks[0] if tasks else None


def get_all_tasks(db_path=None):
    """Return all tasks with ordered steps, or an empty list."""
    path = DEFAULT_DB_PATH if db_path is None else db_path
    with closing(get_connection(path)) as connection:
        return _read_tasks(connection)
