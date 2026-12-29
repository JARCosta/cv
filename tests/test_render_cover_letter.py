import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from docx import Document
from pypdf import PdfReader

from scripts.render_cover_letter import LATEX_TIMEOUT_SECONDS, export_cover_letter


LETTER = "Dear Hiring Team,\n\nI build useful software & data tools.\n\nKind regards,\nJoão Costa"


class CoverLetterExportTests(unittest.TestCase):
    def test_exports_markdown_and_plain_text(self) -> None:
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            markdown_path = export_cover_letter(LETTER, root / "cover-letter.md")
            text_path = export_cover_letter(LETTER, root / "cover-letter.txt")
            markdown = markdown_path.read_text(encoding="utf-8")
            plain_text = text_path.read_text(encoding="utf-8")

        self.assertEqual(markdown, f"{LETTER}\n")
        self.assertEqual(plain_text, f"{LETTER}\n")

    def test_exports_readable_docx_paragraphs(self) -> None:
        with TemporaryDirectory() as temp_dir:
            output_path = export_cover_letter(LETTER, Path(temp_dir) / "cover-letter.docx")
            document = Document(output_path)

        self.assertEqual(len(document.paragraphs), 3)
        self.assertEqual(document.paragraphs[1].text, "I build useful software & data tools.")
        self.assertEqual(document.paragraphs[2].text, "Kind regards,\nJoão Costa")

    def test_exports_pdf(self) -> None:
        with TemporaryDirectory() as temp_dir:
            output_path = export_cover_letter(LETTER, Path(temp_dir) / "cover-letter.pdf")
            pdf_bytes = output_path.read_bytes()
            pdf_text = PdfReader(str(output_path)).pages[0].extract_text()

        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertIn("Dear Hiring Team", pdf_text)
        self.assertIn("João Costa", pdf_text)

    def test_pdf_build_has_timeout_and_shows_latex_output_in_terminal(self) -> None:
        timeout = subprocess.TimeoutExpired("latexmk", LATEX_TIMEOUT_SECONDS)
        with TemporaryDirectory() as temp_dir:
            with patch("scripts.render_cover_letter.subprocess.run", side_effect=timeout) as run:
                with self.assertRaisesRegex(RuntimeError, "timed out after 120 seconds"):
                    export_cover_letter(LETTER, Path(temp_dir) / "cover-letter.pdf")

        self.assertEqual(run.call_args.kwargs["timeout"], LATEX_TIMEOUT_SECONDS)
        self.assertNotIn("stdout", run.call_args.kwargs)
        self.assertNotIn("stderr", run.call_args.kwargs)
        command = run.call_args.args[0]
        self.assertIn("-interaction=nonstopmode", command)

    def test_rejects_unknown_extensions_and_empty_letters(self) -> None:
        with TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                export_cover_letter(LETTER, Path(temp_dir) / "cover-letter.rtf")
            with self.assertRaisesRegex(ValueError, "cannot be empty"):
                export_cover_letter(" \n ", Path(temp_dir) / "cover-letter.md")


if __name__ == "__main__":
    unittest.main()
