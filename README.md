# ITR Agent

Prepare and compare a resident individual’s income tax computation for **FY 2024–25 / AY 2025–26**. The application reads PDFs, interviews the taxpayer, computes both regimes and asks the user which one to use. It produces a draft computation JSON and a summary PDF. Use the official utility for filing.

## Run the offline demo on Windows

From the repository root, with Python 3.11, uv and Node 24 installed, run:

```powershell
uv venv --python 3.11
uv pip install -r requirements-demo.lock
npm.cmd --prefix frontend ci
$env:APP_MODE = "demo"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In another terminal at the repository root, run `npm.cmd --prefix frontend run dev` and open [the local application](http://localhost:5173). Choose **Salaried example**, **Business example** or **Extraction review**, then **Start preparing return**. The demo uses local synthetic provider responses. The graph, choices, calculation and files are real.

## Run live document processing

Change `APP_MODE` to `live` and restart the backend. Use the keys, models and startup instructions in [Setup](docs/SETUP.md). Live processing sends selected document excerpts, deduction answers and financial context to configured providers. Keep the API on loopback with a single worker.

### High-value live examples

Extract the [test pack](output/pdf/ITR-high-value-tests.zip) and open the [expected results](output/pdf/expected-results.pdf). Start a new session for each row. The nine synthetic inputs cover twelve cases, including a ₹3 crore trader whose cash receipts change by one rupee. The [browser report](docs/testing/HIGH_VALUE_BROWSER_REPORT.md) explains the inputs and results. These files use live processing. The three offline demo buttons keep their original fixtures.

## Project references

- [Architecture, workflow, state and API contracts](ARCHITECTURE_AND_WORKFLOW.md)
- [Supported rules, official sources and filing limitations](docs/tax/SUPPORTED_RULES.md)
- [Live presentation and sample outputs](docs/presentation/DEMO_GUIDE.md)
- [Interview questions and walkthrough](docs/presentation/INTERVIEW_GUIDE.md)
- [Baseline audit](docs/audit/INITIAL_AUDIT.md), [implementation tracker](docs/IMPLEMENTATION_PROGRESS.md) and [verification report](docs/audit/FINAL_AUDIT.md)
