# GenAI Prompt Toolkit

A Python CLI built for the **Codomax Digital Solutions — Generative AI Internship (Module 02: Prompt Engineering & AI Productivity)**. It uses Gemini to summarize technical material, draft emails, improve résumé bullets, and diagnose code. Each workflow returns validated JSON. A benchmark compares prompt variants on fixed inputs and records the results in Markdown.

## Architecture

```text
main.py (menu, flags, demo)
  |
  +--> toolkit/workflows.py <--- prompts/*.txt
  |       |
  |       +--> toolkit/client.py ---> Gemini API
  |       |
  |       +<-- Pydantic-validated result
  |
  +--> toolkit/evaluator.py
          |--> v1 free-form call / v2 workflow call
          |--> zero-shot / few-shot résumé workflow calls
          +--> terminal table + reports/prompt_evaluation_report.md
```

| Path | Purpose |
| --- | --- |
| `main.py` | Interactive menu, individual workflow flags, demo, and evaluation entry point |
| `prompts/` | Four reusable templates with input fields, delimiters, and output instructions |
| `toolkit/client.py` | Environment setup, Gemini SDK requests, retries, and local JSON validation |
| `toolkit/workflows.py` | Template rendering, four Pydantic schemas, and reusable workflow functions |
| `toolkit/evaluator.py` | Paired evaluation cases, metric calculations, and report generation |
| `reports/` | Benchmark output directory |
| `.env.example`, `requirements.txt` | Configuration template and Python dependencies |

## Quickstart

Use Python 3.10+ and a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). Run these commands from the repository root.

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS, Linux, or Git Bash**

```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# On Windows Git Bash, use: source .venv/Scripts/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env`. The default model is `gemini-3.5-flash-lite`. Set `GEMINI_MODEL` to another structured-output-capable Gemini model if your key has access to a different model. Existing environment variables take precedence over `.env`.

## CLI usage

```bash
python main.py              # Interactive menu
python main.py --demo       # Four built-in inputs with formatted JSON and latency
python main.py --eval       # Prompt benchmark and Markdown report
python main.py --summarize  # Summarize technical articles or notes
python main.py --email      # Draft an email from audience, tone, and key points
python main.py --resume     # Rewrite project details into résumé bullets
python main.py --debug      # Diagnose code, tracebacks, or technical questions
python main.py --help
```

Finish multiline input by entering a single `.` on its own line. The debugger provides a correction and test suggestions when the input supports them. It can also explain code behavior or propose verification steps from the supplied context. The toolkit sends inputs to Gemini and does not execute submitted or generated code.

## Prompt engineering techniques

| Technique | Where it appears |
| --- | --- |
| Zero-shot | The summarizer, email drafter, and debugger give task instructions without examples. The résumé benchmark also runs the résumé prompt with its examples removed. |
| Few-shot | Two résumé examples demonstrate an evidence-backed numerical bullet and a qualitative bullet. |
| System roles | Gemini receives a role appropriate to each workflow through `system_instruction`. |
| Delimiters | Templates enclose supplied content in `<input_data>` tags and tell the model to treat the enclosed text as source material. |
| Explicit constraints | Prompts specify fields, length, facts to preserve, and how to handle uncertainty. |
| Pydantic JSON schemas | The SDK receives `response_mime_type="application/json"` and a Pydantic `response_schema`. The client validates the returned JSON locally before returning a typed result. |

Summarization combines extraction, classification, and generation in one object. It extracts takeaways, assigns domain tags, and generates a TL;DR and next steps. The email, résumé, and debugging schemas capture the corresponding drafts, bullets, and code corrections. A blocked, empty, or invalid response surfaces as a CLI error. Transient API errors receive up to three attempts using 2- and 4-second delays, with an extra one-second buffer for rate-limit retries.

## Benchmark

`python main.py --eval` sends 10 requests. It compares zero-shot and few-shot résumé optimization on one case, plus v1 and v2 on two summarization and two debugging cases. The résumé variants share a role, constraints, and schema. The v1 and v2 comparison measures the combined effect of role, delimiters, constraints, and schema enforcement.

The report includes JSON validity, schema completeness, a text richness score, response latency, and the outputs for review. Richness measures the amount of detail in correctly typed fields. Review the outputs directly to judge factual accuracy or whether a code fix preserves the expected behavior. Failed requests appear in the report and cause a nonzero exit code. After a successful live evaluation, commit `reports/prompt_evaluation_report.md` to share the measured results.

## SDK reference

- [Google Gen AI Python SDK](https://googleapis.github.io/python-genai/)
- [Gemini model documentation](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)
