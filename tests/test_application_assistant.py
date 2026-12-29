import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from scripts.application_assistant import (
    answer_question,
    build_messages,
    load_application_context,
)


class ApplicationContextTests(unittest.TestCase):
    def test_loads_only_the_selected_applications_context(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            applications = root / "applications"
            selected = applications / "selected-role"
            other = applications / "other-role"
            selected.mkdir(parents=True)
            other.mkdir()
            (selected / "post.md").write_text("Selected posting", encoding="utf-8")
            (other / "post.md").write_text("Other posting", encoding="utf-8")
            notes = root / "notes"
            notes.mkdir()
            (notes / "selected-role.md").write_text("Selected notes", encoding="utf-8")

            with (
                patch("scripts.application_assistant.APPLICATIONS_DIR", applications),
                patch("scripts.application_assistant.APPLICATION_CONTEXT_DIR", notes),
                patch("scripts.application_assistant.ROOT", root),
            ):
                context = load_application_context("selected-role")

        self.assertIn("Selected posting", context)
        self.assertIn("Selected notes", context)
        self.assertNotIn("Other posting", context)

    def test_rejects_path_traversal_and_missing_applications(self) -> None:
        with self.assertRaisesRegex(ValueError, "kebab-case"):
            load_application_context("../other-role")

        with TemporaryDirectory() as temp_dir:
            with patch("scripts.application_assistant.APPLICATIONS_DIR", Path(temp_dir)):
                with self.assertRaises(FileNotFoundError):
                    load_application_context("missing-role")


class ApplicationAssistantTests(unittest.TestCase):
    def test_build_messages_includes_shared_and_selected_context(self) -> None:
        with patch(
            "scripts.application_assistant.load_prompt",
            side_effect=lambda name, **values: f"{name}: {values}",
        ):
            messages = build_messages("CV facts", "Role facts")

        self.assertEqual(len(messages), 1)
        self.assertIn("CV facts", messages[0]["content"])
        self.assertIn("Role facts", messages[0]["content"])

    def test_answers_question_and_keeps_chat_history(self) -> None:
        messages = [{"role": "system", "content": "Context"}]
        client = Mock()
        client.chat.completions.create.return_value = Mock(
            choices=[Mock(message=Mock(content="A grounded answer."))]
        )

        answer = answer_question(client, "test-model", messages, "How should I answer?")

        self.assertEqual(answer, "A grounded answer.")
        self.assertEqual(messages[-2:], [
            {"role": "user", "content": "How should I answer?"},
            {"role": "assistant", "content": "A grounded answer."},
        ])


if __name__ == "__main__":
    unittest.main()
