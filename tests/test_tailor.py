import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.llm import JobAnalysis, ResumeDraft, SkillGroup, load_prompt
from scripts.tailor import (
    serialize_markdown,
    tailor_job_text,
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


def make_draft(
    master_coursework: list[str],
    bachelor_coursework: list[str],
) -> ResumeDraft:
    return ResumeDraft(
        summary="Summary",
        deloitte_bullets=["Experience one", "Experience two"],
        ist_bullets=["Teaching experience"],
        master_focus="AI",
        master_coursework=master_coursework,
        master_thesis_title="Thesis",
        master_thesis_points=["Thesis point"],
        bachelor_coverage="Computer Science",
        bachelor_coursework=bachelor_coursework,
        bachelor_projects=["Project"],
        extracurricular=["Activity"],
        skills=[
            SkillGroup(area="Engineering", items=["Python"]),
            SkillGroup(area="Data", items=["SQL"]),
        ],
    )


class PromptTemplateTests(unittest.TestCase):
    def test_load_prompt_substitutes_named_values(self) -> None:
        prompt = load_prompt("analyze_job.user", job_text="Example posting")

        self.assertEqual(prompt, "JOB POSTING:\nExample posting\n")

    def test_load_prompt_reports_missing_values(self) -> None:
        with self.assertRaisesRegex(KeyError, "job_text"):
            load_prompt("analyze_job.user")


class CourseworkSerializationTests(unittest.TestCase):
    def serialize(self, master: list[str], bachelor: list[str]) -> str:
        return serialize_markdown(make_analysis(), make_draft(master, bachelor), ".cache/posts/example.md")

    def test_separates_descriptions_with_semicolons_without_losing_content(self) -> None:
        markdown = self.serialize(
            [
                "[Deep Learning](https://example.test): neural networks.",
                "Machine Learning: models.",
                "**Artificial Intelligence: machine learning.**",
            ],
            ["Databases: relational design."],
        )

        self.assertIn(
            "- Relevant Coursework: [Deep Learning](https://example.test): neural networks; "
            "Machine Learning: models; **Artificial Intelligence: machine learning.**\n",
            markdown,
        )
        self.assertIn("- Relevant Coursework: Databases: relational design.\n", markdown)
        self.assertNotIn(".,", markdown)

    def test_keeps_commas_for_titles_and_preserves_abbreviations_and_ellipses(self) -> None:
        markdown = self.serialize(
            ["[Deep Learning](https://example.test)", "**A.I.**", "Models..."],
            ["Distributed Systems"],
        )

        self.assertIn(
            "- Relevant Coursework: [Deep Learning](https://example.test), **A.I.**, Models...\n",
            markdown,
        )


class CoverLetterOutputTests(unittest.TestCase):
    def test_tailoring_writes_cover_letter_separately_from_resume(self) -> None:
        letter = "Dear Hiring Team,\n\nI am interested in the role.\n\nKind regards,"
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            post_path = root / "post.md"
            post_path.write_text("Job posting", encoding="utf-8")
            with (
                patch("scripts.tailor.ROOT", root),
                patch("scripts.tailor.APPLICATIONS_DIR", root / "applications"),
                patch("scripts.tailor.analyze_job", return_value=make_analysis()),
                patch("scripts.tailor.draft_resume", return_value=make_draft(["Course"], ["Course"])),
                patch("scripts.tailor.draft_cover_letter", return_value=letter),
                patch("scripts.tailor.run_renderer"),
            ):
                result = tailor_job_text(
                    client=None,
                    job_text="Job posting",
                    post_path=post_path,
                    context_text="Candidate context",
                    analysis_model="analysis-model",
                    draft_model="draft-model",
                    build_pdf=False,
                )

            cover_letter_path = result["cover_letter_path"]
            self.assertEqual(cover_letter_path.name, "cover-letter.md")
            self.assertEqual(cover_letter_path.read_text(encoding="utf-8"), f"{letter}\n")
            self.assertTrue(result["draft_path"].is_file())


if __name__ == "__main__":
    unittest.main()
