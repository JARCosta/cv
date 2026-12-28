"""Structured LLM requests and response models used by the tailoring pipeline."""

from __future__ import annotations

#region Imports
import re
from pathlib import Path
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel, Field
#endregion

#region Paths
ROOT = Path(__file__).resolve().parents[1]
PROMPTS_DIR = ROOT / "prompts"
#endregion

#region ResponseModels
class RequirementMapping(BaseModel):
    requirement: str = Field(description="Concise requirement extracted from the job posting.")
    evidence: str = Field(
        description="Exact factual evidence from context/ or 'not evidenced'. Never inflate prototypes/coursework."
    )


class JobAnalysis(BaseModel):
    job_slug: str = Field(description="Lowercase kebab-case slug, e.g. 'acme-ai-engineer-lisbon'.")
    company: str
    role: str
    alignment_score: int = Field(ge=0, le=100, description="Strict factual alignment score 0..100.")
    keywords: list[str] = Field(description="Core technical and domain keywords from the job post.")
    must_have: list[RequirementMapping]
    strong_match: list[RequirementMapping]
    nice_to_have: list[RequirementMapping]
    unsupported: list[str] = Field(description="Requirements with zero evidence in candidate context.")


class SkillGroup(BaseModel):
    area: str = Field(description="Skill category, e.g. 'AI & ML', 'Cloud & Data', 'Engineering'.")
    items: list[str] = Field(description="Comma-separated technologies/capabilities supported by context/.")


class ResumeDraft(BaseModel):
    summary: str = Field(
        description="One concise paragraph highlighting profile, technologies, and alignment. Use **bold** selectively."
    )
    deloitte_bullets: list[str] = Field(
        min_length=2,
        max_length=5,
        description="Job-tailored factual bullets for Deloitte. Use **bold** on 1-2 key phrases per bullet.",
    )
    ist_bullets: list[str] = Field(
        min_length=1,
        max_length=3,
        description="Job-tailored factual bullets for Instituto Superior Técnico.",
    )
    master_focus: str = Field(description="Short phrase completing 'self-directed focus on <focus>'.")
    master_coursework: list[str] = Field(
        min_length=1,
        max_length=5,
        description="Course titles with concise descriptions and Markdown links where useful.",
    )
    master_thesis_title: str = Field(description="Exact thesis title from context, optionally as Markdown link.")
    master_thesis_points: list[str] = Field(min_length=1, max_length=3)
    bachelor_coverage: str = Field(description="Short phrase completing 'covering <coverage>'.")
    bachelor_coursework: list[str] = Field(
        min_length=1,
        max_length=5,
        description="Course titles with concise descriptions and Markdown links where useful.",
    )
    bachelor_projects: list[str] = Field(min_length=1, max_length=3)
    extracurricular: list[str] = Field(
        min_length=1,
        max_length=4,
        description="Only the strongest job-relevant extracurriculars from context/.",
    )
    skills: list[SkillGroup] = Field(min_length=2, max_length=5)


class CoverLetterDraft(BaseModel):
    letter: str = Field(description="Complete cover letter, with greeting, paragraphs, and sign-off.")


class CoverLetterQuestion(BaseModel):
    known_context: str = Field(
        description="A short, verbatim quote from the supplied sources that makes the question relevant."
    )
    question: str = Field(description="One concise question for the candidate.")
    scope: Literal["reusable", "application"] = Field(
        description="Whether the answer is broadly reusable or specific to this application."
    )


class CoverLetterQuestionSet(BaseModel):
    questions: list[CoverLetterQuestion] = Field(max_length=3)
#endregion

#region PromptLoading
def load_prompt(name: str, **values: str) -> str:
    """Load a Markdown prompt template and substitute its named placeholders."""
    template = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(f"Missing value for prompt placeholder: {key}")
        return values[key]

    return re.sub(r"\{\{([a-z_]+)\}\}", replace, template)
#endregion

#region LLMCalls
def analyze_job(client: OpenAI, model: str, job_text: str, context_text: str) -> JobAnalysis:
    resp = client.beta.chat.completions.parse(
        model=model,
        temperature=0.1,
        messages=[
            {
                "role": "system",
                "content": load_prompt("analyze_job.system", candidate_context=context_text),
            },
            {"role": "user", "content": load_prompt("analyze_job.user", job_text=job_text)},
        ],
        response_format=JobAnalysis,
    )
    parsed = resp.choices[0].message.parsed
    if parsed is None:
        raise RuntimeError("OpenAI returned empty parsed analysis.")
    return parsed


def draft_resume(
    client: OpenAI,
    model: str,
    analysis: JobAnalysis,
    context_text: str,
    feedback: str | None = None,
) -> ResumeDraft:
    resp = client.beta.chat.completions.parse(
        model=model,
        temperature=0.2,
        messages=[
            {
                "role": "system",
                "content": load_prompt("draft_resume.system", candidate_context=context_text),
            },
            {
                "role": "user",
                "content": load_prompt(
                    "draft_resume_revision.user" if feedback else "draft_resume.user",
                    job_analysis=analysis.model_dump_json(indent=2),
                    **({"revision_feedback": feedback} if feedback else {}),
                ),
            },
        ],
        response_format=ResumeDraft,
    )
    parsed = resp.choices[0].message.parsed
    if parsed is None:
        raise RuntimeError("OpenAI returned empty parsed draft.")
    return parsed


def identify_cover_letter_questions(
    client: OpenAI,
    model: str,
    analysis: JobAnalysis,
    context_text: str,
    job_text: str,
    application_context: str,
) -> list[CoverLetterQuestion]:
    resp = client.beta.chat.completions.parse(
        model=model,
        temperature=0.1,
        messages=[
            {
                "role": "system",
                "content": load_prompt(
                    "cover_letter_questions.system",
                    candidate_context=context_text,
                    application_context=application_context or "No application-specific notes saved yet.",
                ),
            },
            {
                "role": "user",
                "content": load_prompt(
                    "cover_letter_questions.user",
                    job_analysis=analysis.model_dump_json(indent=2),
                    job_text=job_text,
                ),
            },
        ],
        response_format=CoverLetterQuestionSet,
    )
    parsed = resp.choices[0].message.parsed
    if parsed is None:
        raise RuntimeError("OpenAI returned empty cover-letter questions.")
    source_text = "\n".join(
        (
            context_text,
            application_context,
            job_text,
            analysis.model_dump_json(indent=2),
        )
    )
    for question in parsed.questions:
        if not question.known_context.strip() or question.known_context not in source_text:
            raise RuntimeError(
                "OpenAI returned a cover-letter question without an exact supporting context quote."
            )
    return parsed.questions


def draft_cover_letter(
    client: OpenAI,
    model: str,
    analysis: JobAnalysis,
    context_text: str,
    job_text: str,
    application_context: str = "",
) -> str:
    resp = client.beta.chat.completions.parse(
        model=model,
        temperature=0.4,
        messages=[
            {
                "role": "system",
                "content": load_prompt("draft_cover_letter.system", candidate_context=context_text),
            },
            {
                "role": "user",
                "content": load_prompt(
                    "draft_cover_letter.user",
                    job_analysis=analysis.model_dump_json(indent=2),
                    job_text=job_text,
                    application_context=application_context or "No application-specific notes supplied.",
                ),
            },
        ],
        response_format=CoverLetterDraft,
    )
    parsed = resp.choices[0].message.parsed
    if parsed is None or not parsed.letter.strip():
        raise RuntimeError("OpenAI returned an empty parsed cover letter.")
    return parsed.letter.strip()
#endregion
