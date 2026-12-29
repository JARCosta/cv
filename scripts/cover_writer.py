"""Generate a tailored cover letter and collect any relevant candidate context."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

try:
    from scripts.context import CANDIDATE_NAME, load_context
    from scripts.fetch_job import FetchError, load_or_fetch_job, save_post
    from scripts.llm import (
        CoverLetterQuestion,
        JobAnalysis,
        analyze_job,
        draft_cover_letter,
        identify_cover_letter_questions,
        review_cover_letter,
    )
    from scripts.render_cover_letter import export_cover_letter
except ImportError:
    from context import CANDIDATE_NAME, load_context
    from fetch_job import FetchError, load_or_fetch_job, save_post
    from llm import (
        CoverLetterQuestion,
        JobAnalysis,
        analyze_job,
        draft_cover_letter,
        identify_cover_letter_questions,
        review_cover_letter,
    )
    from render_cover_letter import export_cover_letter


ROOT = Path(__file__).resolve().parents[1]
APPLICATIONS_DIR = ROOT / "applications"
POST_CACHE_DIR = ROOT / ".cache" / "posts"
COVER_LETTER_CONTEXT_DIR = ROOT / "context" / "cover-letter"
COVER_LETTER_PROFILE = COVER_LETTER_CONTEXT_DIR / "profile.md"
COVER_LETTER_APPLICATIONS = COVER_LETTER_CONTEXT_DIR / "applications"


class InteractiveContextRequiredError(RuntimeError):
    """Raised when relevant questions need a terminal for candidate answers."""


def load_cover_letter_context(job_slug: str) -> str:
    """Load application-specific notes to supplement the shared candidate context."""
    application_notes = COVER_LETTER_APPLICATIONS / f"{job_slug}.md"
    if not application_notes.is_file():
        return ""
    return (
        f"=== Notes for this application ({job_slug}) ===\n"
        + application_notes.read_text(encoding="utf-8").strip()
    )


def save_cover_letter_answer(
    question: CoverLetterQuestion,
    answer: str,
    job_slug: str,
    company: str,
    role: str,
) -> Path:
    """Persist an answer as reusable profile context or application-specific context."""
    if question.scope == "reusable":
        path = COVER_LETTER_PROFILE
        heading = "## Additional reusable context"
    else:
        path = COVER_LETTER_APPLICATIONS / f"{job_slug}.md"
        heading = f"## {company} — {role}"

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(f"\n\n{heading}\n\nQ: {question.question}\n\nA: {answer}\n")
    return path


def collect_cover_letter_context(
    client: OpenAI,
    model: str,
    analysis: JobAnalysis,
    job_slug: str,
    context_text: str,
    job_text: str,
    interactive: bool,
) -> str:
    """Ask relevant follow-up questions and persist the candidate's answers."""
    application_context = load_cover_letter_context(job_slug)
    questions = identify_cover_letter_questions(
        client,
        model,
        analysis,
        context_text,
        job_text,
        application_context,
    )
    if questions and not interactive:
        raise InteractiveContextRequiredError(
            "Additional cover-letter context is needed. Rerun this task in an interactive terminal "
            "to answer the follow-up questions."
        )
    if not questions:
        print("No additional cover-letter context needed.")
        return application_context

    print("\nA few questions could help make the cover letter more specific.")
    new_answers = []
    for question in questions:
        scope_label = "Reusable profile" if question.scope == "reusable" else "This application only"
        print(f"\n[{scope_label}]")
        print(f"Already in context: {question.known_context}")
        print(f"Question: {question.question}")
        answer = ""
        while not answer:
            answer = input("Answer (or enter 'none' if you have no additional context): ").strip()
            if not answer:
                print("Please answer the question, or enter 'none'.")

        if answer.casefold() == "none":
            new_answers.append(f"[{question.scope}]\nQ: {question.question}\nA: No additional context provided.")
            continue

        saved_path = save_cover_letter_answer(
            question,
            answer,
            job_slug,
            analysis.company,
            analysis.role,
        )
        scope = "reusable profile" if question.scope == "reusable" else "this application"
        print(f"Saved answer for {scope}: {saved_path}")
        new_answers.append(f"[{scope}]\nQ: {question.question}\nA: {answer}")

    return "\n\n".join(
        part
        for part in (application_context, "New candidate answers:\n" + "\n\n".join(new_answers))
        if part
    )


def run_cover_letter_pipeline(
    *,
    client: OpenAI,
    job_text: str,
    post_path: Path,
    context_text: str,
    analysis_model: str,
    draft_model: str,
    min_score: int = 0,
    interactive_questions: bool | None = None,
    output_format: str = ".md",
) -> dict:
    """Analyze the posting, collect relevant context, and write its cover letter."""
    print(f"Analyzing job requirements with {analysis_model}...")
    analysis = analyze_job(client, analysis_model, job_text, context_text)
    print(f"Role: {analysis.role} @ {analysis.company} | Alignment: {analysis.alignment_score}/100")
    if analysis.alignment_score < min_score:
        print(f"Alignment {analysis.alignment_score} is below --min-score {min_score}; skipping draft.")
        return {"skipped": True, "analysis": analysis}

    slug = re.sub(r"[^a-z0-9-]+", "-", analysis.job_slug.lower()).strip("-")
    draft_dir = APPLICATIONS_DIR / slug
    draft_dir.mkdir(parents=True, exist_ok=True)
    application_post_path = draft_dir / "post.md"
    shutil.copy2(post_path, application_post_path)
    (draft_dir / "analysis.json").write_text(analysis.model_dump_json(indent=2), encoding="utf-8")

    application_context = collect_cover_letter_context(
        client,
        analysis_model,
        analysis,
        slug,
        context_text,
        job_text,
        interactive=sys.stdin.isatty() if interactive_questions is None else interactive_questions,
    )
    print(f"Drafting tailored cover letter with {draft_model}...")
    cover_letter = draft_cover_letter(
        client,
        draft_model,
        analysis,
        context_text,
        job_text,
        application_context=application_context,
        candidate_name=CANDIDATE_NAME,
    )
    print(f"Reviewing cover letter for naturalness with {draft_model}...")
    review = review_cover_letter(
        client,
        draft_model,
        analysis,
        context_text,
        application_context,
        job_text,
        CANDIDATE_NAME,
        cover_letter,
    )
    print(f"Naturalness review (too robotic: {'yes' if review.too_robotic else 'no'}): {review.review_note}")
    cover_letter = review.letter
    cover_letter_path = draft_dir / "cover-letter.md"
    cover_letter_path.write_text(f"{cover_letter}\n", encoding="utf-8")
    print(f"Cover letter written: {cover_letter_path}")
    output_path = export_cover_letter(cover_letter, draft_dir / f"cover-letter{output_format}")
    if output_path != cover_letter_path:
        print(f"Cover letter exported: {output_path}")
    return {
        "skipped": False,
        "analysis": analysis,
        "cover_letter_path": cover_letter_path,
        "output_path": output_path,
    }


def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="Create a tailored cover letter using OpenAI.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", help="Public job posting URL (LinkedIn or other).")
    source.add_argument("--file", help="Path to a local text/markdown file containing the job posting.")
    parser.add_argument("--analysis-model", default=os.getenv("OPENAI_ANALYSIS_MODEL", "gpt-4.1-mini"))
    parser.add_argument("--draft-model", default=os.getenv("OPENAI_DRAFT_MODEL", "gpt-4.1"))
    parser.add_argument("--min-score", type=int, default=0, help="Skip drafting if alignment score < min-score.")
    parser.add_argument(
        "--format",
        choices=(".pdf", ".docx", ".md", ".txt"),
        default=".md",
        help="Cover-letter export format. The Markdown source draft is always saved.",
    )
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY is not set (put it in .env or environment).", file=sys.stderr)
        return 2

    if args.url:
        print(f"Fetching job posting: {args.url}")
        try:
            fetched, post_path = load_or_fetch_job(args.url, POST_CACHE_DIR)
        except FetchError as exc:
            print(f"Fetch error: {exc}", file=sys.stderr)
            return 1
        job_text = fetched.text
    else:
        input_path = Path(args.file)
        if not input_path.is_file():
            print(f"File not found: {input_path}", file=sys.stderr)
            return 2
        job_text = input_path.read_text(encoding="utf-8")
        post_path = save_post(POST_CACHE_DIR, input_path.stem, str(input_path), job_text)

    try:
        run_cover_letter_pipeline(
            client=OpenAI(),
            job_text=job_text,
            post_path=post_path,
            context_text=load_context(),
            analysis_model=args.analysis_model,
            draft_model=args.draft_model,
            min_score=args.min_score,
            output_format=args.format,
        )
    except InteractiveContextRequiredError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
