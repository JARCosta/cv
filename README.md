# CV tailoring workflow

This project automates the process of tailoring a CV for specific job applications.

## Workflow
1. Load the candidate's base history into `context/`.
2. Load the job offer description using the `browser` tool.
3. Run the CV tuner to draft the tailored resume and compile the PDF.
4. Run the cover letter creator to draft the cover letter and ask follow-up questions when needed.

## CLI entrypoints

- `scripts/cv_tuner.py`
  - CV tuner entrypoint.
  - Generates the tailored resume and compiles the LaTeX PDF.

- `scripts/cover_writer.py`
  - Cover-letter-only entrypoint.
  - Generates the cover letter, asks follow-up questions when relevant, then runs a second LLM pass to assess and improve naturalness. The employer's official spelling is preserved, and website links/URLs are excluded.
  - Always saves a Markdown source draft; `--format` also exports `.pdf`, `.docx`, `.md`, or `.txt`. LaTeX PDF builds print compiler output to the terminal and stop after 120 seconds.
- `scripts/application_assistant.py`
  - Interactive Q&A about shared CV/profile context and one selected application.
  - Use `--application <slug>` to include that application’s saved posting, analysis, tailored CV, cover letter, and notes. Without it, only shared candidate context is used.
  - Use `--question "..."` to ask an opening question; in a terminal, continue the conversation until entering `/exit`.

Typical Copilot Chat usage: run the CV tuner first, then run the cover letter creator for the same job posting. When follow-up questions are relevant, run the cover letter creator in an interactive terminal and answer each question (enter `none` if you have no additional context).

For applications, PDF is the usual final attachment and preserves layout; DOCX is useful when an employer requests an editable document. Markdown is kept as the source draft, while TXT is convenient for application-form text boxes. Exported letters use a restrained, readable layout and the same natural-language draft.
