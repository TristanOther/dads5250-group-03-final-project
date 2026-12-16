import unittest

from src.chat_validation import AgentResponse, TaskSuggestion, validate_output


class OutputValidationTests(unittest.TestCase):
    def test_valid_response_is_normalized_and_retains_optional_values(self):
        response = validate_output({
            "message": "  Here is a plan.  ",
            "tasks": [{
                "title": "  Prepare slides  ",
                "steps": ["  Draft outline  "],
                "priority": "High",
                "deadline": "2026-12-20",
            }],
            "needs_clarification": False,
        })
        self.assertIsInstance(response, AgentResponse)
        self.assertEqual(response.message, "Here is a plan.")
        self.assertEqual(response.tasks[0].title, "Prepare slides")
        self.assertEqual(response.tasks[0].steps, ["Draft outline"])
        self.assertEqual(response.tasks[0].priority, "high")

        draft = validate_output(AgentResponse(message="Question?", tasks=[TaskSuggestion(title="Plan", steps=[])]))
        self.assertIsNone(draft.tasks[0].priority)
        self.assertIsNone(draft.tasks[0].deadline)

    def test_rejects_invalid_assistant_content(self):
        invalid = [
            {"message": "  ", "tasks": []},
            {"message": "OK", "tasks": [{"title": " ", "steps": []}]},
            {"message": "OK", "tasks": [{"title": "Plan", "steps": [" "]}]},
            {"message": "OK", "tasks": [{"title": "Plan", "priority": "urgent"}]},
            {"message": "OK", "tasks": [{"title": "Plan", "deadline": "2026-02-30"}]},
            {"message": "OK", "tasks": [{"title": "Plan", "deadline": "12/20/2026"}]},
            {"message": "OK", "tasks": "Plan"},
        ]
        for output in invalid:
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "invalid response"):
                validate_output(output)


if __name__ == "__main__":
    unittest.main()
