# CV tailoring workflow

This project automates tailoring a CV for specific job applications using your factual background in `context/` and rendering a 1-page Awesome CV PDF via LaTeX.

## OpenAI Pipeline (Recommended)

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
- **Analyze (`gpt-4.1-mini`)**: Extracts requirements (`Must Have`, `Strong Match`, `Nice To Have`, `Unsupported`) and maps them strictly to `context/**/*.md` using Structured Outputs (with `context/` placed in the system prompt for OpenAI prompt caching).
- **Draft (`gpt-4.1`)**: Generates a structured CV draft and serializes `applications/<job-slug>/resume.md` matching `scripts/render_resume.py`.
- **Render & Compile**: Runs `scripts/render_resume.py` and `latexmk -pdfxe`, checks the PDF page count, runs one tightening pass if it overflows past 1 page, and saves `applications/<job-slug>/JoaoRoqueCosta.pdf`.

## Workflow:
1. (persistent) Load the candidate's base history into `context/`.
2. Load the job offer description using the `browser` tool.
3. Build the tailored CV application package in `applications/`, including `post.md`, `analysis.json`, `resume.md`, and the PDF.
4. Use the `latexify` custom tool to convert the markdown CV into a PDF format.

## CLI entrypoints (minimal)

Two small helper scripts are provided to make orchestration from Copilot Chat or locally easy and token-cheap:

- scripts/run_renderer_tool.py
  - Wrapper around scripts/render_resume.py. Run:

      python scripts/run_renderer_tool.py applications/<job-slug>/resume.md --json

  - Returns JSON containing success, returncode, stdout/stderr, generated_dir and a list of generated files.

- scripts/orchestrator.py
  - Simple pipeline runner that invokes the renderer wrapper and optionally runs a LaTeX command to produce a PDF. Example:

      python scripts/orchestrator.py --draft applications/<job-slug>/resume.md --latex-cmd "pdflatex -interaction=nonstopmode -output-directory tex/generated tex/JoaoRoqueCosta.tex"

  - The orchestrator prints JSON summaries and exits with a non-zero code on failure.

Typical Copilot Chat usage: run the Planner agent (provide a job posting URL via the browser tool) so it writes `applications/<job-slug>/resume.md`, then call `scripts/orchestrator.py --draft applications/<job-slug>/resume.md` to render the sections and (optionally) build the PDF. This keeps rendering as a local tool call and reduces LLM token usage.