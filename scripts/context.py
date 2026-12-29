"""Shared candidate-context loading for the application generators."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTEXT_DIR = ROOT / "context"
CANDIDATE_NAME = "João André Roque Costa"


def load_context() -> str:
    """Read shared CV and cover-letter context, excluding application-specific notes."""
    parts: list[str] = []
    for path in sorted(CONTEXT_DIR.rglob("*.md")):
        relative = path.relative_to(CONTEXT_DIR)
        if relative.parts[:2] == ("cover-letter", "applications"):
            continue
        rel = path.relative_to(ROOT).as_posix()
        parts.append(f"=== {rel} ===\n{path.read_text(encoding='utf-8').strip()}")
    if not parts:
        raise RuntimeError(f"No context markdown files found in {CONTEXT_DIR}")
    return "\n\n".join(parts)
