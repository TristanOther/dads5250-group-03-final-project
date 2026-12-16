"""Integration tests for the task DAO using disposable SQLite files."""

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from src.database import get_connection, initialize_database
from src.task_dao import (
    add_step, create_task, delete_step, delete_task, get_all_tasks, get_task,
    update_step, update_task,
)


class TemporaryDatabaseTestCase(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "tasks.db"
        initialize_database(self.path)


class TaskManagementTests(TemporaryDatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.task = create_task({
            "title": "Presentation",
            "priority": "low",
            "deadline": "2026-12-20T12:00:00Z",
            "source_message": "Prepare slides",
            "steps": [{"title": "Outline"}],
        }, self.path)
        self.task_id = self.task["id"]
        self.step = self.task["steps"][0]
        self.step_id = self.step["id"]

    def assert_saved(self, result, expected):
        self.assertEqual(result, expected)
        self.assertEqual(get_task(self.task_id, self.path), expected)

    def test_partial_task_updates_preserve_other_fields_and_steps(self):
        expected = self.task
        for changes in [
            {"title": "Evan's slides"},
            {"deadline": "2026-12-21T09:00:00-05:00", "priority": "high"},
            {"source_message": "Revise slides"},
            {"priority": None, "deadline": None, "source_message": None},
        ]:
            expected = expected | changes
            self.assert_saved(update_task(self.task_id, changes, self.path), expected)

    def test_complete_and_reopen_task(self):
        for status in ("completed", "in_progress"):
            result = update_task(self.task_id, {"status": status}, self.path)
            self.assert_saved(result, self.task | {"status": status})

    def test_task_deletion_cascades_only_to_its_steps(self):
        other = create_task({"title": "Other", "steps": [{"title": "Keep"}]}, self.path)
        self.assertIs(delete_task(self.task_id, self.path), True)
        self.assertIs(delete_task(self.task_id, self.path), False)
        self.assertEqual(get_all_tasks(self.path), [other])
        with closing(get_connection(self.path)) as connection:
            rows = connection.execute("SELECT task_id FROM steps").fetchall()
            self.assertEqual(rows, [(other["id"],)])

    def test_append_after_middle_deletion(self):
        second = {"id": str(uuid4()), "title": "Draft", "done": True}
        result = add_step(self.task_id, second, self.path)
        self.assert_saved(result, self.task | {"steps": [self.step, second]})
        third = add_step(self.task_id, {"title": "Review"}, self.path)["steps"][-1]
        self.assertEqual(UUID(third["id"]).version, 4)
        self.assertIs(third["done"], False)
        result = delete_step(self.task_id, second["id"], self.path)
        self.assert_saved(result, self.task | {"steps": [self.step, third]})
        last = {"id": str(uuid4()), "title": "Submit", "done": False}
        result = add_step(self.task_id, last, self.path)
        self.assert_saved(result, self.task | {"steps": [self.step, third, last]})

    def test_delete_only_step_then_add_first_step(self):
        result = delete_step(self.task_id, self.step_id, self.path)
        self.assert_saved(result, self.task | {"steps": []})
        result = add_step(self.task_id, {"title": "Start over"}, self.path)
        self.assertEqual([s["title"] for s in result["steps"]], ["Start over"])
        self.assertEqual(get_task(self.task_id, self.path), result)

    def test_step_changes_never_complete_task(self):
        expected_step = self.step
        for changes in [{"done": True}, {"title": "Write outline"}, {"done": False}]:
            expected_step = expected_step | changes
            result = update_step(self.task_id, self.step_id, changes, self.path)
            self.assert_saved(result, self.task | {"steps": [expected_step]})
            self.assertIs(result["steps"][0]["done"], expected_step["done"])

    def test_missing_records(self):
        missing = str(uuid4())
        self.assertIsNone(update_task(missing, {"title": "Missing"}, self.path))
        self.assertIs(delete_task(missing, self.path), False)
        self.assertIsNone(add_step(missing, {"title": "Missing"}, self.path))
        for task_id, step_id in [(missing, self.step_id), (self.task_id, missing)]:
            self.assertIsNone(update_step(task_id, step_id, {"done": True}, self.path))
            self.assertIsNone(delete_step(task_id, step_id, self.path))
        self.assertEqual(get_all_tasks(self.path), [self.task])

    def test_step_cannot_be_changed_through_another_task(self):
        other = create_task({"title": "Other"}, self.path)
        self.assertIsNone(update_step(other["id"], self.step_id, {"done": True}, self.path))
        self.assertIsNone(delete_step(other["id"], self.step_id, self.path))
        self.assertEqual(get_all_tasks(self.path), [self.task, other])

    def test_invalid_ids(self):
        for function, args in [
            (update_task, ("bad", {"title": "New"})),
            (delete_task, ("bad",)),
            (add_step, ("bad", {"title": "New"})),
            (add_step, (self.task_id, {"id": "bad", "title": "New"})),
            (update_step, ("bad", self.step_id, {"done": True})),
            (update_step, (self.task_id, "bad", {"done": True})),
            (delete_step, ("bad", self.step_id)),
            (delete_step, (self.task_id, "bad")),
        ]:
            with self.subTest(function=function.__name__, args=args):
                with self.assertRaises(ValueError):
                    function(*args, db_path=self.path)
        self.assertEqual(get_all_tasks(self.path), [self.task])

    def test_invalid_and_protected_task_fields(self):
        for changes in [
            None, {}, [], {"title": " "}, {"priority": 1}, {"deadline": False},
            {"source_message": []}, {"status": None}, {"steps": []},
            {"title": "New", "id": str(uuid4())}, {"created_at": "now"},
            {"updated_at": "now"}, {"unknown": True}, {"done": False},
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                update_task(self.task_id, changes, self.path)
        self.assertEqual(get_all_tasks(self.path), [self.task])

    def test_invalid_and_protected_step_fields(self):
        for changes in [
            {}, None, {"title": ""}, {"done": 1}, {"done": "false"}, {"position": 4},
            {"id": str(uuid4())}, {"task_id": str(uuid4())}, {"unknown": None},
            {"title": "New", "updated_at": "now"},
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                update_step(self.task_id, self.step_id, changes, self.path)
        self.assertEqual(get_all_tasks(self.path), [self.task])

    def test_constraint_failures_preserve_records(self):
        for changes in [{"priority": "urgent"}, {"status": "cancelled"}]:
            with self.assertRaises(sqlite3.IntegrityError):
                update_task(self.task_id, {"title": "Discard", **changes}, self.path)
        with self.assertRaises(sqlite3.IntegrityError):
            add_step(self.task_id, self.step, self.path)
        self.assertEqual(get_all_tasks(self.path), [self.task])


class TaskDAOTests(TemporaryDatabaseTestCase):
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
