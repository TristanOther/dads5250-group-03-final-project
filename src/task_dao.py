"""Persist confirmed tasks in an explicitly initialized SQLite database.

With valid inputs, a missing task or a step outside the specified task returns
None, except that delete_task returns False. Invalid inputs raise ValueError
and SQLite constraint violations propagate as sqlite3.IntegrityError.
"""

import sqlite3
from contextlib import closing
from uuid import UUID, uuid4

from .database import DEFAULT_DB_PATH, get_connection


_TASK_FIELDS = ("title", "priority", "deadline", "status", "source_message")
_STEP_FIELDS = ("title", "done")


def _validate_id(value):
    """Validate a UUID string without changing the caller's identifier."""
    if not isinstance(value, str):
        raise ValueError("Expected a UUID string")
    parsed = UUID(value)
    if value.lower() not in (str(parsed), parsed.hex):
        raise ValueError("Invalid UUID formatting")
    return value


def _validate_title(title):
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Each task and step needs a nonblank title")


def _record_id(record):
    if not isinstance(record, dict):
        raise ValueError("Each task and step must be a dictionary")
    _validate_title(record.get("title"))
    return _validate_id(record["id"]) if "id" in record else str(uuid4())


def _validate_task_fields(task):
    for field in ("priority", "deadline", "source_message"):
        if task.get(field) is not None and not isinstance(task[field], str):
            raise ValueError(f"{field} must be a string or None")
    if "status" in task and not isinstance(task["status"], str):
        raise ValueError("status must be a string")


def _step_values(step):
    step_id = _record_id(step)
    done = step.get("done", False)
    if not isinstance(done, bool):
        raise ValueError("Step done must be a boolean")
    return step_id, step["title"], done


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
    _validate_task_fields(task)

    # Omit an absent status so the schema supplies its default.
    columns = ["id", "title", "priority", "deadline", "source_message"]
    if "status" in task:
        columns.append("status")
    values = [task_id] + [task.get(field) for field in columns[1:]]
    placeholders = ", ".join("?" for _ in columns)
    insert = f"INSERT INTO tasks ({', '.join(columns)}) VALUES ({placeholders})"

    path = DEFAULT_DB_PATH if db_path is None else db_path
    with closing(get_connection(path)) as connection, connection:
        connection.execute(insert, values)
        for position, step in enumerate(steps):
            step_id, title, done = _step_values(step)
            connection.execute(
                "INSERT INTO steps (id, task_id, title, position, done) VALUES (?, ?, ?, ?, ?)",
                (step_id, task_id, title, position, done),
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


def _assignments(updates, allowed):
    """Build SET clauses from fixed column names, binding all values separately."""
    if not isinstance(updates, dict) or not updates:
        raise ValueError("updates must be a nonempty dictionary")
    if updates.keys() - set(allowed):
        raise ValueError(f"Only these fields can be updated: {', '.join(allowed)}")
    if "title" in updates:
        _validate_title(updates["title"])
    fields = [field for field in allowed if field in updates]
    return ", ".join(f"{field} = ?" for field in fields), tuple(updates[f] for f in fields)


def _write_and_read(task_id, sql, parameters, db_path):
    """Run one mutation and read its result before committing the transaction."""
    path = DEFAULT_DB_PATH if db_path is None else db_path
    with closing(get_connection(path)) as connection, connection:
        cursor = connection.execute(sql, parameters)
        if cursor.rowcount == 0:
            return None
        return _read_tasks(connection, task_id)[0]


def update_task(task_id, updates, db_path=None):
    """Return the updated task or None. Pass None to clear a nullable field."""
    _validate_id(task_id)
    assignments, values = _assignments(updates, _TASK_FIELDS)
    _validate_task_fields(updates)
    return _write_and_read(
        task_id, f"UPDATE tasks SET {assignments} WHERE id = ?", values + (task_id,), db_path
    )


def delete_task(task_id, db_path=None):
    """Delete a task and cascade to its steps. Return False if it was absent."""
    _validate_id(task_id)
    path = DEFAULT_DB_PATH if db_path is None else db_path
    with closing(get_connection(path)) as connection, connection:
        return connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,)).rowcount == 1


def add_step(task_id, step, db_path=None):
    """Append a step and return its task, or None if the task is absent."""
    _validate_id(task_id)
    step_id, title, done = _step_values(step)
    # Select from the parent so a missing task inserts nothing. MAX handles
    # gaps left by deletions and runs in the same write statement as the insert.
    sql = """
        INSERT INTO steps (id, task_id, title, done, position)
        SELECT ?, t.id, ?, ?,
               COALESCE((SELECT MAX(position) FROM steps WHERE task_id = t.id), -1) + 1
        FROM tasks AS t WHERE t.id = ?
    """
    return _write_and_read(task_id, sql, (step_id, title, done, task_id), db_path)


def update_step(task_id, step_id, updates, db_path=None):
    """Change a step's title or done flag without changing the task's status."""
    _validate_id(task_id)
    _validate_id(step_id)
    assignments, values = _assignments(updates, _STEP_FIELDS)
    if "done" in updates and not isinstance(updates["done"], bool):
        raise ValueError("Step done must be a boolean")
    sql = f"UPDATE steps SET {assignments} WHERE task_id = ? AND id = ?"
    return _write_and_read(task_id, sql, values + (task_id, step_id), db_path)


def delete_step(task_id, step_id, db_path=None):
    """Remove one matching step and return its task, leaving other positions intact."""
    _validate_id(task_id)
    _validate_id(step_id)
    sql = "DELETE FROM steps WHERE task_id = ? AND id = ?"
    return _write_and_read(task_id, sql, (task_id, step_id), db_path)
