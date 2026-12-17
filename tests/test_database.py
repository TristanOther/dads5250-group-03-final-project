"""Exercise the SQLite foundation using a fresh temporary database per test."""

import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from src.database import get_connection, initialize_database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "data" / "tasks.db"
        initialize_database(self.path)
        self.db = self.enterContext(closing(get_connection(self.path)))
        self.task_id = str(uuid4())
        self.db.execute(
            "INSERT INTO tasks (id, title) VALUES (?, ?)",
            (self.task_id, "Prepare presentation"),
        )

    def add_step(self, task_id, position=0, done=0):
        self.db.execute(
            "INSERT INTO steps (id, task_id, title, position, done) VALUES (?, ?, ?, ?, ?)",
            (str(uuid4()), task_id, "Draft slides", position, done),
        )

    def test_only_initialization_creates_database(self):
        self.assertTrue(self.path.is_file())
        missing = self.path.with_name("missing.db")
        with self.assertRaises(sqlite3.OperationalError):
            get_connection(missing)
        self.assertFalse(missing.exists())

    def test_reinitialization_preserves_task_and_step(self):
        self.add_step(self.task_id, done=1)
        self.db.commit()
        initialize_database(str(self.path))
        with closing(get_connection(self.path)) as reopened:
            rows = reopened.execute(
                "SELECT tasks.id, tasks.title, steps.title, steps.done "
                "FROM tasks JOIN steps ON tasks.id = steps.task_id"
            ).fetchall()
        self.assertEqual(rows, [(self.task_id, "Prepare presentation", "Draft slides", 1)])

    def test_foreign_keys_on_each_connection(self):
        with closing(get_connection(self.path)) as second:
            for connection in (self.db, second):
                self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone(), (1,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.add_step(str(uuid4()))

    def test_defaults(self):
        task = self.db.execute(
            "SELECT priority, deadline, status, source_message FROM tasks"
        ).fetchone()
        self.assertEqual(task, (None, None, "in_progress", None))
        self.db.execute(
            "INSERT INTO steps (id, task_id, title, position) VALUES (?, ?, ?, ?)",
            (str(uuid4()), self.task_id, "Outline", 0),
        )
        self.assertEqual(self.db.execute("SELECT done FROM steps").fetchone(), (0,))

    def test_allowed_task_values(self):
        deadline = "2026-12-20T15:00:00+00:00"
        for status, priority in [
            ("pending", "low"), ("in_progress", "medium"), ("completed", "high")
        ]:
            self.db.execute(
                "UPDATE tasks SET status = ?, priority = ?, deadline = ?",
                (status, priority, deadline),
            )
            row = self.db.execute("SELECT status, priority, deadline FROM tasks").fetchone()
            self.assertEqual(row, (status, priority, deadline))

    def test_invalid_task_values(self):
        for title, status, priority in [
            ("   ", "pending", None),
            ("Plan", "unknown", None),
            ("Plan", None, None),
            ("Plan", "pending", "urgent"),
        ]:
            with self.subTest(title=title, status=status, priority=priority):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.db.execute(
                        "INSERT INTO tasks (id, title, status, priority) VALUES (?, ?, ?, ?)",
                        (str(uuid4()), title, status, priority),
                    )

    def test_invalid_step_values(self):
        for position, done in [(-1, 0), (1.5, 0), (None, 0), (0, 2), (0, None)]:
            with self.subTest(position=position, done=done):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.add_step(self.task_id, position, done)

    def test_duplicate_position_within_task(self):
        self.add_step(self.task_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.add_step(self.task_id)

    def test_positions_and_cascade_are_scoped_to_task(self):
        other_id = str(uuid4())
        self.db.execute("INSERT INTO tasks (id, title) VALUES (?, ?)", (other_id, "Read"))
        self.add_step(self.task_id, 0)
        self.add_step(self.task_id, 1)
        self.add_step(other_id, 0)
        self.db.execute("DELETE FROM tasks WHERE id = ?", (self.task_id,))
        self.assertEqual(self.db.execute("SELECT task_id FROM steps").fetchall(), [(other_id,)])

    def test_utc_timestamps_on_insert_and_update(self):
        self.add_step(self.task_id)
        for table in ("tasks", "steps"):
            with self.subTest(table=table):
                query = f"SELECT created_at, updated_at FROM {table}"
                created, updated = self.db.execute(query).fetchone()
                self.assertEqual(created, updated)
                self.assertEqual(datetime.fromisoformat(created).utcoffset(), timedelta(0))
                # Use a known old value to avoid relying on clock resolution.
                old = "2000-01-01T00:00:00Z"
                self.db.execute(f"UPDATE {table} SET updated_at = ?", (old,))
                self.db.execute(f"UPDATE {table} SET title = ?", ("Revised",))
                original, refreshed = self.db.execute(query).fetchone()
                self.assertEqual(original, created)
                self.assertNotEqual(refreshed, old)
                self.assertEqual(datetime.fromisoformat(refreshed).utcoffset(), timedelta(0))
