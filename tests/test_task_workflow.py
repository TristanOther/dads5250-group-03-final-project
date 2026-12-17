import unittest

from src.task_workflow import (make_task, edit_task, set_step_done,
                               set_task_done, task_context)


class TaskWorkflowTests(unittest.TestCase):
    def test_approved_steps_progress_edit_and_context(self):
        task = make_task({
            "title": "Research market size and competitors",
            "priority": "medium", "deadline": None,
            "steps": ["Identify customers", "Estimate market", "Compare competitors"],
        }, "Plan my research")
        self.assertEqual([step["title"] for step in task["steps"]],
                         ["Identify customers", "Estimate market", "Compare competitors"])
        original_id = task["id"]
        first_step_id = task["steps"][0]["id"]
        set_step_done(task, first_step_id, True)
        self.assertFalse(task["done"])
        self.assertEqual(sum(step["done"] for step in task["steps"]), 1)
        edit_task(task, {"title": "Research competitors", "priority": "high",
                         "deadline": "2026-12-20",
                         "steps": ["Identify customers", "Compare pricing"]})
        self.assertEqual(task["id"], original_id)
        self.assertEqual(task["steps"][0]["id"], first_step_id)
        self.assertTrue(task["steps"][0]["done"])
        self.assertFalse(task["steps"][1]["done"])
        self.assertIn("Research competitors", task_context(task))
        self.assertIn("Priority: high", task_context(task))
        self.assertIn("[x] Identify customers", task_context(task))
        set_step_done(task, task["steps"][1]["id"], True)
        self.assertTrue(task["done"])
        set_step_done(task, first_step_id, False)
        self.assertFalse(task["done"])
        set_task_done(task, True)
        self.assertTrue(all(step["done"] for step in task["steps"]))

    def test_reopening_preserves_completed_steps_until_manually_unchecked(self):
        task = make_task({"title": "Plan launch", "priority": "medium",
                          "deadline": None, "steps": ["Draft", "Review"]})
        set_task_done(task, True)
        set_task_done(task, False)
        self.assertFalse(task["done"])
        self.assertEqual([step["done"] for step in task["steps"]], [True, True])
        set_step_done(task, task["steps"][0]["id"], False)
        self.assertEqual([step["done"] for step in task["steps"]], [False, True])
        self.assertFalse(task["done"])


if __name__ == "__main__":
    unittest.main()
