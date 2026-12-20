"""OpenAI-powered CV tailoring pipeline.

Stages:
1. Load candidate context from context/**/*.md and ingest job posting (URL or --file).
2. Analyze job requirements & map factual evidence (Structured Outputs).
3. Draft tailored CV sections and a cover letter (Structured Outputs).
4. Serialize both drafts under applications/<job_slug>/.
5. Render LaTeX sections via scripts/render_resume.py.
6. Optionally compile PDF via latexmk and check page count (auto-trimming once if > 1 page).
"""

from __future__ import annotations

#region Imports
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader

try:
    from scripts.fetch_job import FetchError, load_or_fetch_job, save_post
except ImportError:
    from fetch_job import FetchError, load_or_fetch_job, save_post

try:
    from scripts.llm import (
        JobAnalysis,
        RequirementMapping,
        ResumeDraft,
        analyze_job,
        draft_cover_letter,
        draft_resume,
    )
except ImportError:
    from llm import JobAnalysis, RequirementMapping, ResumeDraft, analyze_job, draft_cover_letter, draft_resume
#endregion

#region Paths
ROOT = Path(__file__).resolve().parents[1]
CONTEXT_DIR = ROOT / "context"
APPLICATIONS_DIR = ROOT / "applications"
POST_CACHE_DIR = ROOT / ".cache" / "posts"
TEX_DIR = ROOT / "tex"
TEX_FILE = TEX_DIR / "JoaoRoqueCosta.tex"
PDF_FILE = TEX_DIR / "out" / "JoaoRoqueCosta.pdf"
RENDER_SCRIPT = Path(__file__).resolve().parent / "render_resume.py"
#endregion


#region Context
def load_context() -> str:
    """Read all Markdown files under context/ into a single labeled block."""
    parts: list[str] = []
    for path in sorted(CONTEXT_DIR.rglob("*.md")):
        rel = path.relative_to(ROOT).as_posix()
        parts.append(f"=== {rel} ===\n{path.read_text(encoding='utf-8').strip()}")
    if not parts:
        raise RuntimeError(f"No context markdown files found in {CONTEXT_DIR}")
    return "\n\n".join(parts)
#endregion

#region ResumeSerialization
def serialize_markdown(analysis: JobAnalysis, draft: ResumeDraft, source_post_rel: str) -> str:
    """Serialize structured analysis + draft into the exact contract required by render_resume.py."""
    slug = re.sub(r"[^a-z0-9-]+", "-", analysis.job_slug.lower()).strip("-")

    def format_coursework(items: list[str]) -> str:
        selected = [item.strip() for item in items[:5]]
        has_descriptions = [re.search(r":\s+\S", item) is not None for item in selected]
        courses = []
        for index, item in enumerate(selected):
            if index < len(selected) - 1 and has_descriptions[index]:
                item = re.sub(r"(?<!\.)\.(?=\*\*$|$)", "", item)
            courses.append(item)

        separator = "; " if any(has_descriptions) else ", "
        return separator.join(courses) + "." if courses else ""

    def fmt_req(items: list[RequirementMapping]) -> list[str]:
        return [f"- {item.requirement}: {item.evidence}" for item in items] or ["- none"]

    lines = [
        "---",
        f"job_slug: {slug}",
        f"company: {analysis.company}",
        f"role: {analysis.role}",
        f"source_post: {source_post_rel}",
        "---",
        "",
        "# Resume Draft",
        "",
        "## Requirement Ranking",
        "### Must Have",
        *fmt_req(analysis.must_have),
        "### Strong Match",
        *fmt_req(analysis.strong_match),
        "### Nice To Have",
        *fmt_req(analysis.nice_to_have),
        "### Unsupported",
        *([f"- {u}" for u in analysis.unsupported] or ["- none"]),
        "",
        "## Summary",
        draft.summary.strip(),
        "",
        "## Professional Experience",
        "### Deloitte",
        *[f"- {b.strip()}" for b in draft.deloitte_bullets],
        "### Instituto Superior Técnico",
        *[f"- {b.strip()}" for b in draft.ist_bullets],
        "",
        "## Education",
        "### Master's Degree",
        f"- Description: M.Sc. in Computer Science and Engineering, with a self-directed focus on {draft.master_focus.strip().rstrip('.')}.",
        f"- Relevant Coursework: {format_coursework(draft.master_coursework)}",
        f"- Thesis Title: {draft.master_thesis_title.strip()}",
        *[f"  - {p.strip()}" for p in draft.master_thesis_points],
        "### Bachelor's Degree",
        f"- Description: B.Sc. in Computer Science and Engineering, covering {draft.bachelor_coverage.strip().rstrip('.')}.",
        f"- Relevant Coursework: {format_coursework(draft.bachelor_coursework)}",
        "- Relevant Projects:",
        *[f"  - {p.strip()}" for p in draft.bachelor_projects],
        "",
        "## Extracurricular",
        *[f"- {e.strip()}" for e in draft.extracurricular],
        "",
        "## Skills",
        *[f"- {g.area.strip()}: {', '.join(g.items)}" for g in draft.skills],
        "",
    ]
    return "\n".join(lines)
#endregion


#region Rendering
def run_renderer(draft_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(RENDER_SCRIPT), str(draft_path)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Renderer failed:\n{proc.stderr or proc.stdout}")
    print(proc.stdout.strip())


def compile_latex() -> int:
    """Compile tex/JoaoRoqueCosta.tex via latexmk and return PDF page count."""
    proc = subprocess.run(
        ["latexmk", "-f", "-pdfxe", "-outdir=out", str(TEX_FILE)],
        cwd=str(TEX_DIR),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or proc.stdout).splitlines()[-40:])
        raise RuntimeError(f"LaTeX build failed (exit {proc.returncode}):\n{tail}")
    if not PDF_FILE.is_file():
        raise RuntimeError(f"Expected PDF not found at {PDF_FILE}")
    reader = PdfReader(str(PDF_FILE))
    return len(reader.pages)
#endregion


#region Pipeline
def tailor_job_text(
    client: OpenAI,
    job_text: str,
    post_path: Path,
    context_text: str,
    analysis_model: str,
    draft_model: str,
    min_score: int = 0,
    build_pdf: bool = True,
) -> dict:
    """Run analysis -> draft -> render -> optional LaTeX build for a single job text."""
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
    source_post_rel = application_post_path.relative_to(ROOT).as_posix()
    draft_path = draft_dir / "resume.md"
    (draft_dir / "analysis.json").write_text(analysis.model_dump_json(indent=2), encoding="utf-8")

    print(f"Drafting tailored CV with {draft_model}...")
    draft = draft_resume(client, draft_model, analysis, context_text)
    draft_path.write_text(serialize_markdown(analysis, draft, source_post_rel), encoding="utf-8")
    print(f"Draft written: {draft_path}")

    print(f"Drafting tailored cover letter with {draft_model}...")
    cover_letter = draft_cover_letter(client, draft_model, analysis, context_text, job_text)
    cover_letter_path = draft_dir / "cover-letter.md"
    cover_letter_path.write_text(f"{cover_letter}\n", encoding="utf-8")
    print(f"Cover letter written: {cover_letter_path}")

    run_renderer(draft_path)

    pdf_copy: Path | None = None
    pages: int | None = None
    if build_pdf:
        print("Compiling PDF with latexmk...")
        pages = compile_latex()
        print(f"PDF compiled: {PDF_FILE} ({pages} page(s))")
        if pages > 1:
            print("CV overflowed to >1 page; running one tightening pass...")
            feedback = (
                f"The compiled PDF was {pages} pages. Tighten wording, trim lower-priority Skills "
                "and Extracurricular items, and shorten bullets slightly so the entire CV fits on 1 page."
            )
            draft = draft_resume(client, draft_model, analysis, context_text, feedback=feedback)
            draft_path.write_text(serialize_markdown(analysis, draft, source_post_rel), encoding="utf-8")
            run_renderer(draft_path)
            pages = compile_latex()
            print(f"Re-compiled PDF: {PDF_FILE} ({pages} page(s))")
        pdf_copy = draft_dir / PDF_FILE.name
        shutil.copy2(PDF_FILE, pdf_copy)
        print(f"Saved tailored PDF: {pdf_copy}")

    return {
        "skipped": False,
        "analysis": analysis,
        "draft_path": draft_path,
        "cover_letter_path": cover_letter_path,
        "pdf_path": pdf_copy,
        "pages": pages,
    }
#endregion


#region CLI
def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="Tailor CV for a job posting using OpenAI + LaTeX.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", help="Public job posting URL (LinkedIn or other).")
    source.add_argument("--file", help="Path to a local text/markdown file containing the job posting.")
    parser.add_argument("--analysis-model", default=os.getenv("OPENAI_ANALYSIS_MODEL", "gpt-4.1-mini"))
    parser.add_argument("--draft-model", default=os.getenv("OPENAI_DRAFT_MODEL", "gpt-4.1"))
    parser.add_argument("--min-score", type=int, default=0, help="Skip drafting if alignment score < min-score.")
    parser.add_argument("--no-pdf", action="store_true", help="Skip latexmk PDF compilation.")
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

    context_text = load_context()
    client = OpenAI()

    tailor_job_text(
        client=client,
        job_text=job_text,
        post_path=post_path,
        context_text=context_text,
        analysis_model=args.analysis_model,
        draft_model=args.draft_model,
        min_score=args.min_score,
        build_pdf=not args.no_pdf,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
#endregion
