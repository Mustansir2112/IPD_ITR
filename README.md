# ITR Agent

An agentic AI system that prepares an Indian Income Tax Return for **FY 2024-25
(AY 2025-26)**. Upload your tax documents; it reads them, interviews you about
deductions you may have missed, computes your liability under both the old and
new regimes, recommends the better one with a reason, and produces a
ready-to-file ITR JSON plus a summary PDF.

Handles both salaried taxpayers (ITR-1 / ITR-2) and business or professional
taxpayers (ITR-3 / ITR-4, including presumptive taxation under 44AD / 44ADA).

---

## Requirements

- **Python 3.11** — not 3.12+. LangChain still ships pydantic v1 compatibility
  shims that misbehave on newer versions.
- **Node 20+**
- **Ollama 0.32+** — NuExtract3 uses the `qwen35` architecture, which older
  builds cannot load (`unknown model architecture: 'qwen35'`).

## Setup

```bash
# Backend
uv venv --python 3.11
uv pip install -r requirements.txt

# Local models
ollama pull numind/nuextract3:Q4_K_M
ollama pull llama3.2:3b
ollama pull qwen2.5:7b

# Frontend
cd frontend && npm install
```

Create a `.env` in the project root:

```bash
GROQ_API_KEY=              # console.groq.com
GOOGLE_API_KEY=            # aistudio.google.com
ENV=development            # "production" switches to the SQLite checkpointer
UPLOAD_DIR=data/uploads
OUTPUT_DIR=data/outputs
CONFIDENCE_THRESHOLD_WARN=0.70
CONFIDENCE_THRESHOLD_ERROR=0.50
```

> Gemini's free tier is roughly 20 requests per day on a new project, which is
> less than one filing session needs. The discovery loop and the explanation
> writer both fall back to Groq automatically, so the app works without Gemini —
> link a billing account to Google AI Studio if you want Gemini to stay primary.

## Running

```bash
python main.py                    # backend on :8000
cd frontend && npm run dev        # frontend on :5173
```

Open http://localhost:5173.

## Testing

```bash
pytest tests/ -v                  # 75 unit tests
cd frontend && npm run build      # type check + production build
```

---

## How it works

A LangGraph state machine of 19 nodes. `/sessions/start` saves the files and
returns a `session_id` immediately; the graph runs in a background task and the
browser follows along over Server-Sent Events.

```
n01 ingest -> n02 classify -> n03 parse -> n04 verify -> nb01 classify business
                                                            |
        salaried -----------------------------------+       +--- business / professional / mixed
                                                    |                        |
        n05 select form -> n06 discover <-+         |    nb02 parse -> nb03 presumptive -> nb04 tax
                                |         |         |                        |
                                +---------+         |    nb05 discover <-----+
                                                    |         |
                          n07 build profile <-------+---------+
                                |
        n08 reconcile TDS -> [salaried] n09 compute -> n10 optimise -> n11 decide
                                |                                          |
                                +-- [business] --------------------------->+
                                                                           |
                        n12 generate JSON -> n13 validate -> n14 outputs -> END
```

Three human decision points pause the graph: the deduction interview, the
regime confirmation, and — on the business track — the presumptive opt-in. A
fourth appears only when extraction confidence is low.

### Design rules worth knowing

**No LLM ever touches a number.** All tax arithmetic lives in `tax/` as pure
Python with no LLM or LangGraph imports. Language models classify documents,
conduct the interview, and write prose. `n12` builds the filed JSON as a plain
dict for the same reason — a model transcribing rupee figures could silently
alter one.

**Form 26AS is authoritative for TDS.** Form 16 may claim more tax than was
actually deposited, and only what 26AS shows is claimable, so `n09` reads TDS
from 26AS alone.

**Standard deduction differs by regime.** ₹50,000 under the old regime,
₹75,000 under the new. Finance (No. 2) Act 2024 raised it for the new regime
only; using one figure for both understates tax on every old-regime return.

**Interrupts are idempotent.** Every SSE event carries an `interrupt_id` that
the client echoes back on resume. Without it, a client reconnecting in the
window after `/resume` returns can answer the same question twice, and the
duplicate is consumed by the following question.

## Layout

```
config.py          settings and FY 2024-25 tax constants
tax/               pure-Python tax engine, zero LLM imports
ocr/               pdfplumber -> EasyOCR -> NuExtract3 extraction
tax_rules/         plain-text knowledge base loaded into prompts
graph/             ITRState, the 19-node graph, and every node
api/               FastAPI routes and schemas
storage/           MemorySaver (dev) / AsyncSqliteSaver (prod)
frontend/          React + TypeScript + Tailwind
tests/             unit tests for the tax engine and nodes
```

## Not included

Aadhaar/OTP verification, payment gateway, submission to the income tax portal,
broker statement import, multi-year comparison, Docker, and CI.
