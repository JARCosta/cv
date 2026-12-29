import unittest
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from scripts.llm import JobAnalysis, RequirementMapping, ResumeDraft, SkillGroup, load_prompt
from scripts.context import load_context
from scripts.cv_tuner import LATEX_TIMEOUT_SECONDS, compile_latex, serialize_markdown, tailor_job_text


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


def make_draft(master_coursework: list[str], bachelor_coursework: list[str]) -> ResumeDraft:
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


class SharedContextTests(unittest.TestCase):
    def test_loads_shared_context_but_skips_application_notes(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "context"
            (root / "cv").mkdir(parents=True)
            (root / "cover-letter" / "applications").mkdir(parents=True)
            (root / "cv" / "experience.md").write_text("CV facts", encoding="utf-8")
            (root / "cover-letter" / "profile.md").write_text("Reusable facts", encoding="utf-8")
            (root / "cover-letter" / "applications" / "example-role.md").write_text(
                "Application notes", encoding="utf-8"
            )
            with (
                patch("scripts.context.CONTEXT_DIR", root),
                patch("scripts.context.ROOT", root.parent),
            ):
                context = load_context()

        self.assertIn("CV facts", context)
        self.assertIn("Reusable facts", context)
        self.assertNotIn("Application notes", context)


class LatexBuildTests(unittest.TestCase):
    def test_cv_pdf_build_has_timeout_and_shows_latex_output_in_terminal(self) -> None:
        timeout = subprocess.TimeoutExpired("latexmk", LATEX_TIMEOUT_SECONDS)
        with patch("scripts.cv_tuner.subprocess.run", side_effect=timeout) as run:
            with self.assertRaisesRegex(RuntimeError, "timed out after 120 seconds"):
                compile_latex()

        self.assertEqual(run.call_args.kwargs["timeout"], LATEX_TIMEOUT_SECONDS)
        self.assertNotIn("stdout", run.call_args.kwargs)
        self.assertNotIn("stderr", run.call_args.kwargs)
        self.assertIn("-interaction=nonstopmode", run.call_args.args[0])


class CourseworkSerializationTests(unittest.TestCase):
    def serialize(self, master: list[str], bachelor: list[str]) -> str:
        return serialize_markdown(make_analysis(), make_draft(master, bachelor), ".cache/posts/example.md")

    def test_serializes_exact_professional_experience_headings(self) -> None:
        markdown = self.serialize(["Course"], ["Course"])

        self.assertIn("### Deloitte\n", markdown)
        self.assertIn("### Instituto Superior Técnico\n", markdown)
        self.assertNotIn("Instituto Superior TÃ©cnico", markdown)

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


class TailorPipelineTests(unittest.TestCase):
    def test_writes_resume_and_compiles_only_when_requested(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            post_path = root / "post.md"
            post_path.write_text("Job posting", encoding="utf-8")
            with (
                patch("scripts.cv_tuner.ROOT", root),
                patch("scripts.cv_tuner.APPLICATIONS_DIR", root / "applications"),
                patch("scripts.cv_tuner.analyze_job", return_value=make_analysis()),
                patch("scripts.cv_tuner.draft_resume", return_value=make_draft(["Course"], ["Course"])),
                patch("scripts.cv_tuner.run_renderer") as run_renderer,
                patch("scripts.cv_tuner.compile_latex") as compile_latex,
            ):
                result = tailor_job_text(
                    client=Mock(),
                    job_text="Job posting",
                    post_path=post_path,
                    context_text="Candidate context",
                    analysis_model="analysis-model",
                    draft_model="draft-model",
                    build_pdf=False,
                )

                self.assertEqual(result["draft_path"].name, "resume.md")
                self.assertTrue(result["draft_path"].is_file())
                self.assertNotIn("cover_letter_path", result)
                run_renderer.assert_called_once()
                compile_latex.assert_not_called()


if __name__ == "__main__":
    unittest.main()
