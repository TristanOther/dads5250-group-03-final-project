import os
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.chat_validation import AgentResponse, TaskSuggestion


class TaskReviewTests(unittest.TestCase):
    def test_draft_requires_confirmation_and_saves_edits(self):
        response = AgentResponse(
            message="Here is a plan.",
            tasks=[TaskSuggestion(title="Prepare slides", priority="medium", steps=["Outline"])],
        )
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-placeholder"}):
            app = AppTest.from_file("app.py").run()
            with patch("src.chat_service.process_chat", return_value=response):
                app.chat_input[0].set_value("Help me prepare").run()

            self.assertEqual(app.session_state["tasks"], [])
            self.assertFalse(app.exception)

            app.text_input[0].set_value(" ").run()
            app.button[0].click().run()
            self.assertEqual(app.session_state["tasks"], [])
            self.assertTrue(app.error)

            app.text_input[0].set_value("Make final slides").run()
            app.text_input[1].set_value("2026-12-20").run()
            app.text_area[0].set_value("Outline\nCreate slides").run()
            app.selectbox[0].set_value("High").run()
            app.button[0].click().run()

            self.assertFalse(app.exception)
            saved = app.session_state["tasks"]
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["title"], "Make final slides")
            self.assertEqual(saved[0]["priority"], "high")
            self.assertEqual(saved[0]["deadline"], "2026-12-20")
            self.assertEqual(saved[0]["source_message"], "Help me prepare")
            self.assertEqual([step["title"] for step in saved[0]["steps"]],
                             ["Outline", "Create slides"])
            self.assertEqual(app.session_state["messages"][-1]["suggested_tasks"], [])


if __name__ == "__main__":
    unittest.main()
