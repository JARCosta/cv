# CV tailoring workflow

This project automates tailoring a CV for specific job applications using your factual background in `context/` and rendering a 1-page Awesome CV PDF via LaTeX.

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
- **Analyze (`gpt-4.1-mini`)**: Extracts requirements (`Must Have`, `Strong Match`, `Nice To Have`, `Unsupported`) and maps them strictly to `context/**/*.md` using Structured Outputs.
- **Draft (`gpt-4.1`)**: Generates a structured CV draft and serializes `applications/<job-slug>/resume.md` matching `scripts/render_resume.py`.
- **Cover letter (`gpt-4.1`)**: Generates a separate, job-specific `applications/<job-slug>/cover-letter.md`, grounded in the posting and candidate context. It uses a concise, human-sounding style and avoids unsupported claims and generic clichés.
- **Render & Compile**: Runs `scripts/render_resume.py` and `latexmk -pdfxe`, checks the PDF page count, runs one tightening pass if it overflows past 1 page, and saves `applications/<job-slug>/JoaoRoqueCosta.pdf`.

The output package includes `post.md`, `analysis.json`, `resume.md`, `cover-letter.md`, and (unless `--no-pdf` is set) the PDF.

## Prompt templates

Natural-language instructions for analysis, resume drafting, and cover-letter drafting live in `prompts/`. Structured LLM calls and response schemas are in `scripts/llm.py`; `scripts/tailor.py` orchestrates the pipeline. Edit the Markdown files to adjust prompt wording, or add a new LLM operation in `scripts/llm.py` and explicitly place it in the pipeline.