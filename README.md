# CV tailoring workflow

This project automates tailoring a CV for specific job applications using your factual background in `context/cv/` and `context/cover-letter/`, then renders a 1-page Awesome CV PDF via LaTeX.

## Run the pipeline

1. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv .venv315
   .venv315\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set `OPENAI_API_KEY`.
3. Run the pipeline on a job URL (or a saved text file):
   ```powershell
   .venv315\Scripts\python.exe scripts/tailor.py --url "https://www.linkedin.com/jobs/view/4490315524/"
   # Or from a local text file if a site requires login:
   .venv315\Scripts\python.exe scripts/tailor.py --file .cache/posts/my-job.txt
   ```

What `scripts/tailor.py` does:
- **Fetch (`scripts/fetch_job.py`)**: Uses `httpx` + LinkedIn's public guest job endpoint first (caching to `.cache/posts/<id>.md` and stripping cookie boilerplate), with optional `playwright` fallback.
- **Analyze (`gpt-4.1-mini`)**: Extracts requirements (`Must Have`, `Strong Match`, `Nice To Have`, `Unsupported`) and maps them to the shared facts in `context/cv/` and reusable context in `context/cover-letter/`, excluding application-specific notes.
- **Draft (`gpt-4.1`)**: Generates a structured CV draft and serializes `applications/<job-slug>/resume.md` matching `scripts/render_resume.py`.
- **Cover letter (`gpt-4.1`)**: Before drafting, asks up to three job-specific follow-up questions in an interactive terminal when useful. Answers can be skipped; reusable facts are saved under `context/cover-letter/profile.md`, with application-specific notes saved separately under `context/cover-letter/applications/`. The `context/` folder is gitignored; relevant content is sent to OpenAI when used in a request.
- **Draft**: Generates a separate, job-specific `applications/<job-slug>/cover-letter.md`, grounded in the posting, candidate context, and any supplied personal context. It prioritizes the two strongest evidence-backed matches and avoids unsupported claims.
- **Render & Compile**: Runs `scripts/render_resume.py` and `latexmk -pdfxe`, checks the PDF page count, runs one tightening pass if it overflows past 1 page, and saves `applications/<job-slug>/JoaoRoqueCosta.pdf`.

The output package includes `post.md`, `analysis.json`, `resume.md`, `cover-letter.md`, and (unless `--no-pdf` is set) the PDF.

## Prompt templates

Natural-language instructions for analysis, resume drafting, and cover-letter drafting live in `prompts/`. Structured LLM calls and response schemas are in `scripts/llm.py`; `scripts/tailor.py` orchestrates the pipeline. Edit the Markdown files to adjust prompt wording, or add a new LLM operation in `scripts/llm.py` and explicitly place it in the pipeline.

Candidate information is organized under `context/cv/` and `context/cover-letter/`. Both shared sources are loaded for analysis and drafting; resume prompts are instructed to keep personal motivation out of CV sections. Notes specific to a company or role live under `context/cover-letter/applications/` and are only passed to the matching cover-letter request. All context files are gitignored. Relevant context is sent to OpenAI when included in a request. Run the CLI in an interactive terminal to answer questions. If useful questions are found but standard input is non-interactive, the pipeline stops and asks you to rerun interactively; pass `--skip-cover-letter-questions` to intentionally use saved context only.