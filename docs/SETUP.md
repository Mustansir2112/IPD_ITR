# Local development

Run from the repository root. Use Python 3.11 and Node 24. On Windows, activate with `.\.venv\Scripts\Activate.ps1` or invoke `.\.venv\Scripts\python.exe` directly. On Unix use `.venv/bin/python`.

```powershell
uv venv --python 3.11
uv pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci
```

The frontend uses npm ci. The demo uses requirements-demo.lock, a uv-compiled universal resolution for Python 3.11. requirements-dev adds the test and analysis tools. Live mode adds EasyOCR and NumPy via requirements.txt. Install that file before processing scans. The demo requires neither Torch nor model weights. Live OCR transitive wheels depend on the platform.

## Operating modes

| Setting | Effect |
|---|---|
| APP_MODE=demo | Allows only bundled sample PDF content. Uses keyword classification, fixture extraction, a numeric interview and computed explanations. Health responds immediately. |
| APP_MODE=live | Reads native PDF text or calls EasyOCR. Ollama classifies and serves the NuExtract model. Groq and Gemini support live interviews, structured profile construction and prose. |
| ENV=development | Uses an in-memory LangGraph saver. Refresh reconnects to the server. Restart discards the session. |
| ENV=production | Uses the configured SQLite file. This setting controls persistence. Public deployment also requires access control. |
| UPLOAD_DIR, OUTPUT_DIR, SESSIONS_DB | Local sensitive storage. Use distinct directories for live data and demonstrations. |

For live mode, run `uv pip install -r requirements.txt`. Copy the public `.env.example` to `.env` only if you need a new configuration. Set the Groq and Google keys there. Start Ollama and provision the models named in `config.py`. The local defaults are `numind/nuextract3:Q4_K_M` and `llama3.2:3b`. Unavailable interview or profile extraction can block a draft. A configured Gemini key in health diagnostics does not prove a generation will succeed.

```powershell
$env:APP_MODE = "demo"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
# second terminal
npm.cmd --prefix frontend run dev
```

Open localhost:5173. The Vite proxy forwards /api to port 8000. Swagger UI is at localhost:8000/docs. For diagnostics run `Invoke-RestMethod http://127.0.0.1:8000/health`. To switch to live processing, use `$env:APP_MODE = "live"` and restart the first command.

## Code formatting

Use the development environment’s Ruff formatter for Python, for example `python -m ruff format --diff path/to/changed.py` to preview changes before applying them. Existing modules retain some legacy formatting. Frontend lint and TypeScript run separately.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m coverage run --source=api,agents,demo,graph,ocr,storage,tax -m pytest -q
.\.venv\Scripts\python.exe -m coverage report
.\.venv\Scripts\python.exe -m ruff check api agents demo graph ocr storage tax --select F,E9
.\.venv\Scripts\pyrefly.exe check
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
$env:ITR_BROWSER_CHANNEL = "msedge"
npm.cmd --prefix frontend test
```

Browser tests launch isolated demo servers on ports 5179 and 8019. Use installed Edge with the setting above. For bundled Chromium, run `npx playwright install chromium` inside frontend and leave the channel unset. Test uploads and outputs use temporary directories. The unit and integration suite needs no live model calls.

Docker is optional. The local processes keep device access and Ollama configuration simple for a laptop demonstration.
