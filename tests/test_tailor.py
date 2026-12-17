import unittest

from scripts.tailor import JobAnalysis, ResumeDraft, SkillGroup, serialize_markdown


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

if __name__ == "__main__":
    unittest.main()
