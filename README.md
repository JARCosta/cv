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
  - Generates the cover letter and asks follow-up questions when relevant.

Typical Copilot Chat usage: run the CV tuner first, then run the cover letter creator for the same job posting. When follow-up questions are relevant, run the cover letter creator in an interactive terminal and answer each question (enter `none` if you have no additional context).
