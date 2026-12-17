"""Deterministic reminder tests and isolated DAO integration tests."""

import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from src.database import initialize_database
from src.priority_deadline import (
    incomplete_tasks,
    normalize_priority,
    overdue_tasks,
    prioritize_tasks,
    tasks_due_today,
    tasks_without_deadlines,
    upcoming_tasks,
    update_deadline,
    update_priority,
    validate_deadline,
)
from src.task_dao import create_task, get_task


class ValidationTests(unittest.TestCase):
    def test_normalization_and_unknown_priority(self):
        for raw, expected in [(" Low ", "low"), ("MEDIUM", "medium"), ("\thiGh", "high"),
                              (None, None)]:
            self.assertEqual(normalize_priority(raw), expected)

    def test_invalid_priorities(self):
        for value in ("", "  ", "urgent", "unknown", 1, False, []):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_priority(value)

    def test_valid_dates_and_unknown_deadline(self):
        for value in ("2026-01-01", "2000-02-29", "2024-02-29", None):
            self.assertEqual(validate_deadline(value), value)

    def test_impossible_dates(self):
        for value in ("1900-02-29", "2025-02-29", "2026-04-31", "2026-13-01", "0000-01-01"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_deadline(value)

    def test_only_date_strings_in_team_format(self):
        for value in ("", "2026-1-01", "20260101", "2026-W01-1", " 2026-01-01",
                      "2026-01-01T00:00:00Z", date(2026, 1, 1), 42):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_deadline(value)


class ReminderTests(unittest.TestCase):
    today = date(2026, 12, 31)

    def test_year_boundary_and_full_due_day(self):
        yesterday = {"deadline": "2026-12-30", "status": "pending"}
        today = {"deadline": "2026-12-31", "status": "in_progress"}
        tomorrow = {"deadline": "2027-01-01", "status": "pending"}
        tasks = [yesterday, today, tomorrow]
        self.assertEqual(overdue_tasks(tasks, self.today), [yesterday])
        self.assertEqual(tasks_due_today(tasks, self.today), [today])
        self.assertEqual(upcoming_tasks(tasks, 1, self.today), [tomorrow])
        self.assertEqual(overdue_tasks(tasks, date(2027, 1, 1)), [yesterday, today])

    def test_window_includes_last_day_across_leap_month(self):
        start = date(2024, 2, 28)
        tasks = [{"deadline": value} for value in
                 ("2024-02-29", "2024-03-01", "2024-03-06", "2024-03-07")]
        self.assertEqual(upcoming_tasks(tasks, 0, start), [])
        self.assertEqual(upcoming_tasks(tasks, 2, start), tasks[:2])
        self.assertEqual(upcoming_tasks(tasks, reference_date=start), tasks[:3])

    def test_invalid_window(self):
        for days in (-1, True, 1.5, "7"):
            with self.subTest(days=days), self.assertRaises(ValueError):
                upcoming_tasks([], days, self.today)

    def test_missing_and_null_values(self):
        tasks = [{"id": "a"}, {"id": "b", "deadline": None, "priority": None}]
        self.assertEqual(tasks_without_deadlines(tasks), tasks)
        self.assertEqual(prioritize_tasks(tasks, self.today), tasks)
        self.assertEqual(overdue_tasks(tasks, self.today), [])

    def test_completed_tasks_excluded_from_every_result(self):
        tasks = [{"status": "completed", "deadline": value} for value in
                 ("2026-12-30", "2026-12-31", "2027-01-01", None)]
        self.assertEqual(incomplete_tasks(tasks), [])
        self.assertEqual(tasks_without_deadlines(tasks), [])
        for function in (overdue_tasks, tasks_due_today, upcoming_tasks, prioritize_tasks):
            with self.subTest(function=function.__name__):
                self.assertEqual(function(tasks, reference_date=self.today), [])

    def test_task_status_controls_completion_even_if_steps_are_done(self):
        task = {"status": "in_progress", "steps": [{"done": True}]}
        self.assertEqual(incomplete_tasks([task]), [task])

    def test_order_by_category_priority_date_and_id_without_mutation(self):
        tasks = [
            {"id": "z", "priority": "high"},
            {"id": "b", "priority": "low", "deadline": "2026-12-01"},
            {"id": "a", "priority": "low", "deadline": "2026-12-01"},
            {"id": "c", "priority": "HIGH", "deadline": "2026-12-30"},
            {"id": "d", "deadline": "2026-12-31"},
            {"id": "e", "priority": "high", "deadline": "2028-01-01"},
            {"id": "f", "priority": "medium", "deadline": "2027-01-02"},
            {"id": "g", "priority": "medium", "deadline": "2027-01-01"},
            {"id": "h", "priority": "low", "deadline": "2027-01-01"},
            {"id": "i", "deadline": "2027-01-01"},
        ]
        original = deepcopy(tasks)
        for records in (tasks, tasks[::-1]):
            ranked = prioritize_tasks(records, self.today)
            self.assertEqual([task["id"] for task in ranked], list("cabdegfhiz"))
        self.assertEqual(tasks, original)

    def test_empty_lists(self):
        for function in (incomplete_tasks, tasks_without_deadlines, overdue_tasks,
                         tasks_due_today, upcoming_tasks, prioritize_tasks):
            with self.subTest(function=function.__name__):
                self.assertEqual(function([]), [])


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "tasks.db"
        initialize_database(self.path)
        self.task = create_task({
            "title": "Presentation", "priority": "low", "deadline": "2026-12-31",
            "steps": [{"title": "Outline", "done": True}, {"title": "Present"}],
            "source_message": "Prepare slides", "status": "pending",
        }, self.path)
        self.task_id = self.task["id"]

    def test_changes_and_clears_survive_reopening(self):
        expected = self.task
        for function, field, value, saved in [
            (update_priority, "priority", " High ", "high"),
            (update_deadline, "deadline", "2027-01-01", "2027-01-01"),
            (update_priority, "priority", None, None),
            (update_deadline, "deadline", None, None),
        ]:
            expected = expected | {field: saved}
            self.assertEqual(function(self.task_id, value, self.path), expected)
            self.assertEqual(get_task(self.task_id, self.path), expected)

    def test_invalid_updates_preserve_original(self):
        for function, value in [(update_priority, "urgent"), (update_deadline, "2027-02-29")]:
            with self.assertRaises(ValueError):
                function(self.task_id, value, self.path)
            self.assertEqual(get_task(self.task_id, self.path), self.task)

    def test_missing_task_preserves_dao_behavior(self):
        missing = str(uuid4())
        self.assertIsNone(update_priority(missing, "medium", self.path))
        self.assertIsNone(update_deadline(missing, None, self.path))
