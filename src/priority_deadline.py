"""Date-only reminders and priority changes for confirmed task dictionaries.

Filters preserve input order and exclude completed tasks. Pass a datetime.date
for the user's local day when it differs from the host's local date.
"""

from datetime import date, datetime

from .task_dao import update_task


_PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2, None: 3}


def normalize_priority(priority: str | None) -> str | None:
    """Return a lowercase priority or None for an unknown priority."""
    if priority is None:
        return None
    if isinstance(priority, str):
        priority = priority.strip().lower()
        if priority in _PRIORITY_RANK:
            return priority
    raise ValueError("Priority must be low, medium, high, or None.")


def _parse_date(value):
    if value is None:
        return None
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError as error:
            raise ValueError("Deadline must be a valid calendar date.") from error
        # fromisoformat also accepts compact and ISO week dates.
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("Deadline must use YYYY-MM-DD or be None.")


def validate_deadline(deadline: str | None) -> str | None:
    """Validate a deadline and retain its JSON-compatible representation."""
    _parse_date(deadline)
    return deadline


def _local_day(reference_date):
    if reference_date is None:
        return date.today()
    if not isinstance(reference_date, date) or isinstance(reference_date, datetime):
        raise ValueError("reference_date must be a datetime.date.")
    return reference_date


def incomplete_tasks(tasks):
    """Return tasks whose task-level status is not completed."""
    return [task for task in tasks if task.get("status") != "completed"]


def _dated_tasks(tasks, reference_date):
    today = _local_day(reference_date)
    for task in incomplete_tasks(tasks):
        deadline = _parse_date(task.get("deadline"))
        if deadline is not None:
            yield task, (deadline - today).days


def overdue_tasks(tasks, reference_date=None):
    """Return incomplete tasks due before the reference day."""
    return [task for task, days in _dated_tasks(tasks, reference_date) if days < 0]


def tasks_due_today(tasks, reference_date=None):
    """Return incomplete tasks due on the reference day."""
    return [task for task, days in _dated_tasks(tasks, reference_date) if days == 0]


def upcoming_tasks(tasks, days=7, reference_date=None):
    """Return incomplete tasks due tomorrow through day N, inclusive."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 0:
        raise ValueError("days must be a nonnegative integer.")
    return [task for task, offset in _dated_tasks(tasks, reference_date) if 0 < offset <= days]


def tasks_without_deadlines(tasks):
    """Return incomplete tasks with a missing or null deadline."""
    return [task for task in incomplete_tasks(tasks) if task.get("deadline") is None]


def prioritize_tasks(tasks, reference_date=None):
    """Rank all incomplete tasks without modifying the input or stored values.

    All future dates participate, regardless of the upcoming reminder window.
    Task IDs break ties, with stable input order for equal or missing IDs.
    """
    today = _local_day(reference_date)

    def sort_key(task):
        deadline = _parse_date(task.get("deadline"))
        if deadline is None:
            category = 3
        elif deadline < today:
            category = 0
        elif deadline == today:
            category = 1
        else:
            category = 2
        priority = normalize_priority(task.get("priority"))
        return category, _PRIORITY_RANK[priority], deadline, task.get("id", "")

    return sorted(incomplete_tasks(tasks), key=sort_key)


def update_priority(task_id, priority, db_path=None):
    """Set or clear priority and return the saved task, or None if absent."""
    return update_task(task_id, {"priority": normalize_priority(priority)}, db_path)


def update_deadline(task_id, deadline, db_path=None):
    """Set or clear a date-only deadline and return the saved task, or None if absent."""
    return update_task(task_id, {"deadline": validate_deadline(deadline)}, db_path)
