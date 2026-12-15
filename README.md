# ITR Agent

Prepare an illustrative individual tax computation for **FY 2024–25 / AY 2025–26**, **FY 2025–26 / AY 2026–27** or **TY 2026–27**. New returns default to TY 2026–27 under the Income-tax Act, 2025. Saved unversioned AY 2025–26 sessions retain their historical policy. The app compares the old and new regimes, checks source evidence and produces a versioned draft JSON and summary PDF. These are not official filing payloads.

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

## Supported tax periods

Select the period, residence, age group and government employer status before uploading. Use documents from one period. The simulator blocks mixed year labels and unresolved source conflicts. The bundled new period samples are synthetic, labelled test inputs, not official Form 130 or Form 168 layouts.

The shared engine uses frozen tax policies. It retains FY 2024–25 and FY 2025–26 historical policies and defaults newly started sessions to TY 2026–27. The output includes both regime calculations, relevant statutory references and validation warnings. Verify supporting proofs and legal eligibility before relying on the estimate.

See [migration details](docs/TAX_ENGINE_MIGRATION.md), [policy architecture](docs/TAX_POLICY_ARCHITECTURE.md), [statutory mapping](docs/STATUTORY_SECTION_MAPPING.md), [official sources](docs/TAX_RULE_SOURCES.md), [limitations](docs/LIMITATIONS.md) and [test report](docs/TEST_REPORT.md).

### High-value live examples

Extract the [test pack](output/pdf/ITR-high-value-tests.zip) and open the [expected results](output/pdf/expected-results.pdf). Start a new session for each row. The nine synthetic inputs cover twelve cases, including a ₹3 crore trader whose cash receipts change by one rupee. The [browser report](docs/testing/HIGH_VALUE_BROWSER_REPORT.md) explains the inputs and results. These files use live processing. The three offline demo buttons keep their original fixtures.

## Project references

- [Architecture, workflow, state and API contracts](ARCHITECTURE_AND_WORKFLOW.md)
- [Supported rules, official sources and filing limitations](docs/tax/SUPPORTED_RULES.md)
- [Live presentation and sample outputs](docs/presentation/DEMO_GUIDE.md)
- [Interview questions and walkthrough](docs/presentation/INTERVIEW_GUIDE.md)
- [Baseline audit](docs/audit/INITIAL_AUDIT.md), [implementation tracker](docs/IMPLEMENTATION_PROGRESS.md) and [verification report](docs/audit/FINAL_AUDIT.md)
