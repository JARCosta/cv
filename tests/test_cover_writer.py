import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from scripts.cover_writer import (
    InteractiveContextRequiredError,
    collect_cover_letter_context,
    load_cover_letter_context,
    run_cover_letter_pipeline,
    save_cover_letter_answer,
)
from scripts.llm import (
    CoverLetterQuestion,
    CoverLetterQuestionSet,
    CoverLetterReview,
    JobAnalysis,
    identify_cover_letter_questions,
)


def make_analysis() -> JobAnalysis:
    return JobAnalysis(
        job_slug="example-role",
        company="Example",
        role="Engineer",
        alignment_score=50,
        keywords=[],
        must_have=[],
        strong_match=[],
        nice_to_have=[],
        unsupported=[],
    )


class CoverLetterQuestionGenerationTests(unittest.TestCase):
    def test_accepts_questions_anchored_to_exact_supplied_context(self) -> None:
        known_context = "Cross-functional LLM prototype for data migration using Azure AI Foundry."
        question = CoverLetterQuestion(
            known_context=known_context,
            question="What part did you personally contribute?",
            scope="application",
        )
        response = Mock()
        response.choices = [Mock(message=Mock(parsed=CoverLetterQuestionSet(questions=[question])))]
        client = Mock()
        client.beta.chat.completions.parse.return_value = response

        questions = identify_cover_letter_questions(
            client=client,
            model="analysis-model",
            analysis=make_analysis(),
            context_text=known_context,
            job_text="Job posting",
            application_context="",
        )

        self.assertEqual(questions, [question])

    def test_rejects_questions_that_cite_facts_not_in_supplied_sources(self) -> None:
        question = CoverLetterQuestion(
            known_context="Integrated with SAP",
            question="What did you build?",
            scope="application",
        )
        response = Mock()
        response.choices = [Mock(message=Mock(parsed=CoverLetterQuestionSet(questions=[question])))]
        client = Mock()
        client.beta.chat.completions.parse.return_value = response

        with self.assertRaisesRegex(RuntimeError, "exact supporting context quote"):
            identify_cover_letter_questions(
                client=client,
                model="analysis-model",
                analysis=make_analysis(),
                context_text="Cross-functional LLM prototype using Azure AI Foundry.",
                job_text="Job posting",
                application_context="",
            )


class CoverLetterContextTests(unittest.TestCase):
    def test_loads_only_matching_application_notes(self) -> None:
        with TemporaryDirectory() as temp_dir:
            applications_dir = Path(temp_dir) / "applications"
            applications_dir.mkdir()
            (applications_dir / "target-role.md").write_text("Target notes", encoding="utf-8")
            (applications_dir / "other-role.md").write_text("Other notes", encoding="utf-8")
            with patch("scripts.cover_writer.COVER_LETTER_APPLICATIONS", applications_dir):
                context = load_cover_letter_context("target-role")

        self.assertIn("Target notes", context)
        self.assertNotIn("Other notes", context)

    def test_saves_reusable_and_application_answers_to_separate_files(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            profile_path = root / "profile.md"
            applications_dir = root / "applications"
            with (
                patch("scripts.cover_writer.COVER_LETTER_PROFILE", profile_path),
                patch("scripts.cover_writer.COVER_LETTER_APPLICATIONS", applications_dir),
            ):
                reusable_path = save_cover_letter_answer(
                    CoverLetterQuestion(known_context="Interested in AI", question="Why AI?", scope="reusable"),
                    "I have been interested in AI since childhood.",
                    "example-role",
                    "Example",
                    "Engineer",
                )
                application_path = save_cover_letter_answer(
                    CoverLetterQuestion(
                        known_context="AI Engineer role",
                        question="Why this company?",
                        scope="application",
                    ),
                    "I am interested in its product.",
                    "example-role",
                    "Example",
                    "Engineer",
                )

            self.assertIn("interested in AI", reusable_path.read_text(encoding="utf-8"))
            self.assertIn("this company", application_path.read_text(encoding="utf-8"))
            self.assertNotEqual(reusable_path, application_path)

    def test_asks_and_persists_answers_without_allowing_blank_skips(self) -> None:
        question = CoverLetterQuestion(
            known_context="Interested in AI",
            question="Why this role?",
            scope="reusable",
        )
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with (
                patch("scripts.cover_writer.COVER_LETTER_PROFILE", root / "profile.md"),
                patch("scripts.cover_writer.COVER_LETTER_APPLICATIONS", root / "applications"),
                patch("scripts.cover_writer.identify_cover_letter_questions", return_value=[question]),
                patch("builtins.input", side_effect=["", "I enjoy AI."]) as input_prompt,
            ):
                context = collect_cover_letter_context(
                    client=Mock(),
                    model="analysis-model",
                    analysis=make_analysis(),
                    job_slug="example-role",
                    context_text="Candidate context",
                    job_text="Job posting",
                    interactive=True,
                )

            self.assertEqual(input_prompt.call_count, 2)
            self.assertIn("I enjoy AI.", context)
            self.assertIn("I enjoy AI.", (root / "profile.md").read_text(encoding="utf-8"))

    def test_requires_an_interactive_terminal_when_questions_are_available(self) -> None:
        question = CoverLetterQuestion(
            known_context="Interested in AI",
            question="Why this role?",
            scope="reusable",
        )
        with (
            patch("scripts.cover_writer.identify_cover_letter_questions", return_value=[question]),
            self.assertRaises(InteractiveContextRequiredError),
        ):
            collect_cover_letter_context(
                client=Mock(),
                model="analysis-model",
                analysis=make_analysis(),
                job_slug="example-role",
                context_text="Candidate context",
                job_text="Job posting",
                interactive=False,
            )


class CoverWriterPipelineTests(unittest.TestCase):
    def test_writes_only_the_cover_letter_and_does_not_invoke_cv_build(self) -> None:
        letter = "Dear Hiring Team,\n\nI am interested in the role.\n\nKind regards,"
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            post_path = root / "post.md"
            post_path.write_text("Job posting", encoding="utf-8")
            with (
                patch("scripts.cover_writer.ROOT", root),
                patch("scripts.cover_writer.APPLICATIONS_DIR", root / "applications"),
                patch("scripts.cover_writer.analyze_job", return_value=make_analysis()),
                patch("scripts.cover_writer.collect_cover_letter_context", return_value="Application context"),
                patch("scripts.cover_writer.draft_cover_letter", return_value=letter) as draft_letter,
                patch(
                    "scripts.cover_writer.review_cover_letter",
                    return_value=CoverLetterReview(
                        too_robotic=False,
                        review_note="The draft sounds natural.",
                        letter=letter,
                    ),
                ) as review_letter,
            ):
                result = run_cover_letter_pipeline(
                    client=Mock(),
                    job_text="Job posting",
                    post_path=post_path,
                    context_text="Context",
                    analysis_model="analysis-model",
                    draft_model="draft-model",
                    interactive_questions=True,
                )

                draft_letter.assert_called_once()
                review_letter.assert_called_once()
                self.assertEqual(result["cover_letter_path"].name, "cover-letter.md")
                self.assertEqual(result["cover_letter_path"].read_text(encoding="utf-8"), f"{letter}\n")
                self.assertFalse((root / "applications" / "example-role" / "resume.md").exists())

    def test_exports_selected_format_and_keeps_markdown_source(self) -> None:
        letter = "Dear Hiring Team,\n\nI am interested in the role.\n\nKind regards,"
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            post_path = root / "post.md"
            post_path.write_text("Job posting", encoding="utf-8")
            with (
                patch("scripts.cover_writer.ROOT", root),
                patch("scripts.cover_writer.APPLICATIONS_DIR", root / "applications"),
                patch("scripts.cover_writer.analyze_job", return_value=make_analysis()),
                patch("scripts.cover_writer.collect_cover_letter_context", return_value="Application context"),
                patch("scripts.cover_writer.draft_cover_letter", return_value=letter),
                patch(
                    "scripts.cover_writer.review_cover_letter",
                    return_value=CoverLetterReview(
                        too_robotic=True,
                        review_note="Improved the phrasing.",
                        letter=letter,
                    ),
                ),
            ):
                result = run_cover_letter_pipeline(
                    client=Mock(),
                    job_text="Job posting",
                    post_path=post_path,
                    context_text="Context",
                    analysis_model="analysis-model",
                    draft_model="draft-model",
                    interactive_questions=True,
                    output_format=".txt",
                )

                self.assertEqual(result["output_path"].name, "cover-letter.txt")
                self.assertEqual(result["output_path"].read_text(encoding="utf-8"), f"{letter}\n")
                self.assertEqual(result["cover_letter_path"].name, "cover-letter.md")
                self.assertEqual(result["cover_letter_path"].read_text(encoding="utf-8"), f"{letter}\n")


if __name__ == "__main__":
    unittest.main()
