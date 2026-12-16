"""Integration tests for the task DAO using disposable SQLite files."""

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from src.database import get_connection, initialize_database
from src.task_dao import create_task, get_all_tasks, get_task


class TaskDAOTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "tasks.db"
        initialize_database(self.path)

    def test_empty_database(self):
        self.assertEqual(get_all_tasks(self.path), [])

    def test_missing_task(self):
        create_task({"title": "Existing"}, self.path)
        self.assertIsNone(get_task(str(uuid4()), self.path))

    def test_task_without_steps_uses_defaults(self):
        task = {"title": "Review slides"}
        saved = create_task(task, self.path)
        self.assertEqual(task, {"title": "Review slides"})
        self.assertEqual(saved, {
            "id": saved["id"],
            "title": "Review slides",
            "steps": [],
            "priority": None,
            "deadline": None,
            "status": "in_progress",
            "source_message": None,
        })
        self.assertEqual(get_task(saved["id"], self.path), saved)

    def test_explicit_nulls_and_empty_steps(self):
        task = {
            "id": str(uuid4()), "title": "Read", "priority": None,
            "deadline": None, "source_message": None, "steps": [], "status": "pending",
        }
        self.assertEqual(create_task(task, self.path), task)

    def test_supplied_ids_step_order_and_boolean_types(self):
        task = {
            "id": str(uuid4()),
            "title": "Evan's presentation",
            "steps": [
                {"id": str(uuid4()), "title": "Write outline", "done": True},
                {"id": str(uuid4()), "title": "Create slides", "done": False},
                {"id": str(uuid4()), "title": "Rehearse", "done": False},
            ],
            "priority": "high",
            "deadline": "2026-12-20T12:00:00-05:00",
            "status": "in_progress",
            "source_message": "Let's prepare the presentation.",
        }
        self.assertEqual(create_task(task, self.path), task)
        fetched = get_task(task["id"], self.path)
        self.assertEqual(fetched, task)
        for step in fetched["steps"]:
            self.assertIsInstance(step["done"], bool)

    def test_generated_ids_and_default_step_completion(self):
        saved = create_task({
            "title": "Plan", "steps": [{"title": "One"}, {"title": "Two"}]
        }, self.path)
        ids = [saved["id"]] + [step["id"] for step in saved["steps"]]
        self.assertEqual(len(set(ids)), 3)
        for value in ids:
            self.assertIsInstance(value, str)
            self.assertEqual(UUID(value).version, 4)
        for step in saved["steps"]:
            self.assertIs(step["done"], False)

    def test_all_tasks_group_steps_under_correct_parent(self):
        first = create_task({"title": "A", "steps": [{"title": "A1"}]}, self.path)
        second = create_task({"title": "B"}, self.path)
        third = create_task({
            "title": "C", "steps": [{"title": "C1"}, {"title": "C2"}]
        }, self.path)
        self.assertEqual(get_all_tasks(self.path), [first, second, third])
        self.assertEqual(get_task(second["id"], self.path), second)

    def test_committed_rows_visible_to_separate_connection(self):
        saved = create_task({
            "title": "Read", "steps": [{"title": "Chapter 1", "done": True}]
        }, str(self.path))
        with closing(get_connection(self.path)) as connection:
            row = connection.execute(
                "SELECT tasks.title, steps.title, steps.done, steps.position "
                "FROM tasks JOIN steps ON tasks.id = steps.task_id WHERE tasks.id = ?",
                (saved["id"],),
            ).fetchone()
        self.assertEqual(row, ("Read", "Chapter 1", 1, 0))

    def test_malformed_identifiers(self):
        for value in (None, 123, "", "invalid", "a" * 31, "a-" * 32):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    create_task({"id": value, "title": "Plan"}, self.path)
                with self.assertRaises(ValueError):
                    get_task(value, self.path)
                with self.assertRaises(ValueError):
                    create_task({
                        "title": "Plan", "steps": [{"id": value, "title": "Read"}]
                    }, self.path)
        self.assertEqual(get_all_tasks(self.path), [])

    def test_duplicate_task_id_preserves_original(self):
        saved = create_task({"title": "Original"}, self.path)
        with self.assertRaises(sqlite3.IntegrityError):
            create_task({"id": saved["id"], "title": "Duplicate"}, self.path)
        self.assertEqual(get_all_tasks(self.path), [saved])

    def test_duplicate_second_step_rolls_back_parent_and_first_step(self):
        original = create_task({"title": "Keep", "steps": [{"title": "Keep me"}]}, self.path)
        duplicate = original["steps"][0]["id"]
        with self.assertRaises(sqlite3.IntegrityError):
            create_task({
                "title": "Roll back",
                "steps": [{"title": "First"}, {"id": duplicate, "title": "Second"}],
            }, self.path)
        self.assertEqual(get_all_tasks(self.path), [original])
        with closing(get_connection(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT id FROM steps").fetchall(), [(duplicate,)])

    def test_invalid_task_inputs(self):
        for task in (None, [], {}, {"title": 4}, {"title": "   "},
                     {"title": "A", "steps": None}, {"title": "B", "steps": {}},
                     {"title": "C", "deadline": 10}, {"title": "D", "status": None}):
            with self.subTest(task=task), self.assertRaises(ValueError):
                create_task(task, self.path)
        for fields in ({"status": "unknown"}, {"priority": "urgent"}):
            with self.subTest(fields=fields), self.assertRaises(sqlite3.IntegrityError):
                create_task({"title": "Invalid", **fields}, self.path)
        self.assertEqual(get_all_tasks(self.path), [])

    def test_invalid_step_inputs_roll_back(self):
        for step in (None, "one", {}, {"title": ""}, {"title": 3},
                     {"title": "A", "done": 1}, {"title": "B", "done": "false"}):
            with self.subTest(step=step), self.assertRaises(ValueError):
                create_task({"title": "Plan", "steps": [{"title": "OK"}, step]}, self.path)
        self.assertEqual(get_all_tasks(self.path), [])
