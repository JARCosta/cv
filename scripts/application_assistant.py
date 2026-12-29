"""Chat with an LLM about candidate context and one selected application."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

try:
    from scripts.context import load_context
    from scripts.llm import load_prompt
except ImportError:
    from context import load_context
    from llm import load_prompt


ROOT = Path(__file__).resolve().parents[1]
APPLICATIONS_DIR = ROOT / "applications"
APPLICATION_CONTEXT_DIR = ROOT / "context" / "cover-letter" / "applications"
APPLICATION_FILES = ("post.md", "analysis.json", "resume.md", "cover-letter.md")


def load_application_context(application_slug: str | None) -> str:
    """Load facts for one application without blending in other applications."""
    if not application_slug:
        return ""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", application_slug):
        raise ValueError("Application must be a lowercase kebab-case slug.")

    application_dir = APPLICATIONS_DIR / application_slug
    if not application_dir.is_dir():
        raise FileNotFoundError(f"Application not found: {application_dir}")

    parts = []
    for filename in APPLICATION_FILES:
        path = application_dir / filename
        if path.is_file():
            parts.append(f"=== {path.relative_to(ROOT).as_posix()} ===\n{path.read_text(encoding='utf-8').strip()}")

    notes_path = APPLICATION_CONTEXT_DIR / f"{application_slug}.md"
    if notes_path.is_file():
        parts.append(f"=== {notes_path.relative_to(ROOT).as_posix()} ===\n{notes_path.read_text(encoding='utf-8').strip()}")
    return "\n\n".join(parts)


def build_messages(context_text: str, application_context: str) -> list[dict[str, str]]:
    """Build the system context used throughout one chat session."""
    return [
        {
            "role": "system",
            "content": load_prompt(
                "application_assistant.system",
                candidate_context=context_text,
                application_context=application_context or "No application-specific context was selected.",
            ),
        }
    ]


def answer_question(client: OpenAI, model: str, messages: list[dict[str, str]], question: str) -> str:
    """Add a question and answer to the in-memory conversation history."""
    if not question.strip():
        raise ValueError("Question cannot be empty.")
    messages.append({"role": "user", "content": question.strip()})
    response = client.chat.completions.create(
        model=model,
        temperature=0.3,
        messages=messages,
    )
    answer = response.choices[0].message.content
    if answer is None or not answer.strip():
        raise RuntimeError("OpenAI returned an empty answer.")
    answer = answer.strip()
    messages.append({"role": "assistant", "content": answer})
    return answer


def run_chat(
    client: OpenAI,
    model: str,
    messages: list[dict[str, str]],
    first_question: str | None = None,
) -> None:
    """Answer an optional initial question and continue as a terminal chatbot."""
    if first_question:
        print(f"\nAssistant: {answer_question(client, model, messages, first_question)}")
    if not sys.stdin.isatty():
        return

    print("\nAsk follow-up questions. Enter /exit to finish.")
    while True:
        try:
            question = input("\nYou: ").strip()
        except EOFError:
            return
        if question.casefold() in {"/exit", "/quit"}:
            return
        if not question:
            continue
        print(f"\nAssistant: {answer_question(client, model, messages, question)}")


def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(
        description="Ask questions about your CV, cover-letter context, and a selected application."
    )
    parser.add_argument("--application", help="Application slug under applications/ (optional).")
    parser.add_argument("--question", help="Start the chat with this question.")
    parser.add_argument(
        "--model",
        default=os.getenv("OPENAI_ASSISTANT_MODEL", os.getenv("OPENAI_DRAFT_MODEL", "gpt-4.1")),
    )
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY is not set (put it in .env or environment).", file=sys.stderr)
        return 2
    try:
        context_text = load_context()
        application_context = load_application_context(args.application)
        messages = build_messages(context_text, application_context)
        run_chat(OpenAI(), args.model, messages, args.question)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
