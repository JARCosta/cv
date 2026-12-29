"""Export a cover letter to common application formats."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt

LATEX_TIMEOUT_SECONDS = 120


def _paragraphs(letter: str) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", letter.strip()) if part.strip()]
    if not paragraphs:
        raise ValueError("Cover letter cannot be empty.")
    return paragraphs


def _write_docx(letter: str, output_path: Path) -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.85)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(9)
    normal.paragraph_format.line_spacing = 1.08

    for text in _paragraphs(letter):
        paragraph = document.add_paragraph()
        lines = text.splitlines()
        for index, line in enumerate(lines):
            if index:
                paragraph.add_run().add_break()
            paragraph.add_run(line)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)


def _escape_latex(value: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(character, character) for character in value)


def _write_pdf(letter: str, output_path: Path) -> None:
    tex_paragraphs = [
        r"\\".join(_escape_latex(line) for line in paragraph.splitlines())
        for paragraph in _paragraphs(letter)
    ]
    source = "\n\n".join(tex_paragraphs)
    tex = rf"""\documentclass[11pt,a4paper]{{article}}
\usepackage[margin=2.5cm]{{geometry}}
\usepackage{{fontspec}}
\setmainfont{{Latin Modern Roman}}
\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{0.8em}}
\pagestyle{{empty}}
\begin{{document}}
{source}
\end{{document}}
"""

    with tempfile.TemporaryDirectory(prefix="cover-letter-") as temp_dir:
        temp_path = Path(temp_dir)
        tex_path = temp_path / "cover-letter.tex"
        tex_path.write_text(tex, encoding="utf-8")
        command = [
                "latexmk",
                "-pdfxe",
                "-interaction=nonstopmode",
                "-halt-on-error",
                f"-outdir={temp_path}",
                str(tex_path),
        ]
        try:
            result = subprocess.run(
                command,
                cwd=temp_path,
                timeout=LATEX_TIMEOUT_SECONDS,
                text=True,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"Cover-letter PDF build timed out after {LATEX_TIMEOUT_SECONDS} seconds. "
                "LaTeX output is shown above."
            ) from exc
        pdf_path = temp_path / "cover-letter.pdf"
        if result.returncode != 0 or not pdf_path.is_file():
            raise RuntimeError(
                f"Cover-letter PDF build failed (exit {result.returncode}). "
                "LaTeX output is shown above."
            )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pdf_path, output_path)


def export_cover_letter(letter: str, output_path: Path) -> Path:
    """Write the selected format while leaving format validation explicit."""
    output_format = output_path.suffix.lower()
    if output_format in {".md", ".txt"}:
        _paragraphs(letter)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(f"{letter.strip()}\n", encoding="utf-8")
    elif output_format == ".docx":
        _write_docx(letter, output_path)
    elif output_format == ".pdf":
        _write_pdf(letter, output_path)
    else:
        raise ValueError(f"Unsupported cover-letter format: {output_format or '(no extension)'}")
    return output_path
