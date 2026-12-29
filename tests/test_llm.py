import unittest
from unittest.mock import Mock

from scripts.llm import (
    CoverLetterDraft,
    CoverLetterReview,
    JobAnalysis,
    draft_cover_letter,
    review_cover_letter,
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


class CoverLetterSignatureTests(unittest.TestCase):
    def make_client(self, letter: str) -> Mock:
        response = Mock(
            choices=[Mock(message=Mock(parsed=CoverLetterDraft(letter=letter)))]
        )
        client = Mock()
        client.beta.chat.completions.parse.return_value = response
        return client

    def test_adds_candidate_name_when_model_omits_it(self) -> None:
        client = self.make_client("Dear Hiring Team,\n\nMy letter.\n\nKind regards,")

        letter = draft_cover_letter(
            client,
            "draft-model",
            make_analysis(),
            "Candidate context",
            "Job posting",
            candidate_name="João André Roque Costa",
        )

        self.assertTrue(letter.endswith("Kind regards,\nJoão André Roque Costa"))
        system_prompt = client.beta.chat.completions.parse.call_args.kwargs["messages"][0]["content"]
        self.assertIn("João André Roque Costa", system_prompt)

    def test_does_not_duplicate_candidate_name(self) -> None:
        name = "João André Roque Costa"
        client = self.make_client(f"Dear Hiring Team,\n\nMy letter.\n\nKind regards,\n{name}")

        letter = draft_cover_letter(
            client,
            "draft-model",
            make_analysis(),
            "Candidate context",
            "Job posting",
            candidate_name=name,
        )

        self.assertEqual(letter.count(name), 1)

    def test_naturalness_review_rewrites_robotic_text_and_preserves_official_brand(self) -> None:
        review = CoverLetterReview(
            too_robotic=True,
            review_note="The first version relied on generic application language.",
            letter=(
                "Dear Hiring Team,\n\n"
                "I would like to work at FREIHEIT.COM TECHNOLOGIES because I enjoy solving "
                "challenging engineering problems.\n\n"
                "Kind regards,\nJoão André Roque Costa"
            ),
        )
        client = Mock()
        client.beta.chat.completions.parse.return_value = Mock(
            choices=[Mock(message=Mock(parsed=review))]
        )

        result = review_cover_letter(
            client,
            "draft-model",
            make_analysis().model_copy(update={"company": "freiheit.com technologies"}),
            "Candidate facts",
            "Application answers",
            "Job posting",
            "João André Roque Costa",
            "Initial draft",
        )

        self.assertTrue(result.too_robotic)
        self.assertIn("freiheit.com technologies", result.letter)
        self.assertNotIn("FREIHEIT.COM TECHNOLOGIES", result.letter)
        system_prompt = client.beta.chat.completions.parse.call_args.kwargs["messages"][0]["content"]
        self.assertIn("freiheit.com technologies", system_prompt)
        self.assertIn("Do not include website references, links, URLs", system_prompt)

    def test_naturalness_review_rejects_output_containing_urls(self) -> None:
        review = CoverLetterReview(
            too_robotic=False,
            review_note="Already natural.",
            letter="Dear Hiring Team,\n\nVisit example.com.\n\nKind regards,",
        )
        client = Mock()
        client.beta.chat.completions.parse.return_value = Mock(
            choices=[Mock(message=Mock(parsed=review))]
        )

        with self.assertRaisesRegex(RuntimeError, "containing a URL"):
            review_cover_letter(
                client,
                "draft-model",
                make_analysis(),
                "Candidate facts",
                "",
                "Job posting",
                "João André Roque Costa",
                "Initial draft",
            )

    def test_naturalness_review_requires_official_company_name(self) -> None:
        review = CoverLetterReview(
            too_robotic=False,
            review_note="Already natural.",
            letter="Dear Hiring Team,\n\nI would like to join your team.\n\nKind regards,",
        )
        client = Mock()
        client.beta.chat.completions.parse.return_value = Mock(
            choices=[Mock(message=Mock(parsed=review))]
        )

        with self.assertRaisesRegex(RuntimeError, "omitted the employer's official name"):
            review_cover_letter(
                client,
                "draft-model",
                make_analysis(),
                "Candidate facts",
                "",
                "Job posting",
                "João André Roque Costa",
                "Initial draft",
            )


if __name__ == "__main__":
    unittest.main()
