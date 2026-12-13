# ITR Agent: Architecture and Workflow Specification
**Assessment Year 2025–26 (Financial Year 2024–25)**  
*An Agentic Artificial Intelligence System for Autonomous Indian Income Tax Return Filing*

---

## 1. Executive Summary & Core Philosophy

**ITR Agent** is a multi-modal, agentic software system designed to autonomously extract, classify, reconcile, optimize, and compute Indian Income Tax Returns (ITR-1, ITR-2, ITR-3, and ITR-4) under both the Old and New tax regimes (Section 115BAC) for FY 2025-26 (AY 2026-27).

### The Cardinal Rule of Tax Engine Architecture
> **"No LLM Ever Produces a Number."**  
> All mathematical calculations, tax slab applications, deductions, surcharge computations, marginal relief determinations, rebate caps, and final liabilities are executed strictly within pure, deterministic Python modules (`tax/`) with zero machine learning dependencies. LLMs are strictly confined to perception (OCR/extraction), classification, human conversation, and natural language explanations.

---

## 2. System Architecture & Component Topology

```
+---------------------------------------------------------------------------------------+
|                                    USER BROWSER                                       |
|  React 19 + TypeScript + Vite + Tailwind CSS + Zustand Store                          |
|  • Responsive 2-Column Dashboard  • Connected Phase Tracker  • SSE Progress Stream   |
+-------------------------------------------+-------------------------------------------+
                                            | HTTP Multipart / SSE / JSON POST
                                            v
+---------------------------------------------------------------------------------------+
|                                   FASTAPI BACKEND                                     |
|  • /sessions/start   (Non-blocking, spawns background graph execution)                |
|  • /sessions/{id}/events (Server-Sent Events streaming phase & audit log updates)    |
|  • /sessions/{id}/resume (Idempotent resume with interrupt_id validation)             |
|  • /health (Model availability verification & runtime diagnostic)                    |
+-------------------------------------------+-------------------------------------------+
                                            |
                                            v
+---------------------------------------------------------------------------------------+
|                                LANGGRAPH STATE MACHINE                                |
|  19 Nodes | 25 Edges | Human-in-the-Loop Interrupts | Additive Audit Trail Reducer    |
|  Checkpointer: MemorySaver (Dev) / AsyncSqliteSaver (Prod)                            |
+---------------------+---------------------+---------------------+---------------------+
                      |                     |                     |
                      v                     v                     v
            +-------------------+ +-------------------+ +-------------------+
            |  LOCAL RUNTIME    | |   CLOUD MODELS    | | DETERMINISTIC TAX |
            |  Ollama (>=0.32)  | |   • Groq API      | | Pure Python       |
            |  • NuExtract-v3   | |     (GPT OSS 120B | | (tax/)            |
            |    (JSON schema)  | |     / 20B)        | | • Slabs & 87A     |
            |  • Llama-3.2:3B   | |   • Google Gemini | | • Surcharge/Relief|
            |  • Qwen-2.5:7B    | |     (3.1 Flash /  | | • Capital Gains   |
            |  Fallback Scanner | |     3 Pro)        | | • 44AD / 44ADA    |
            +-------------------+ +-------------------+ +-------------------+
```

---

## 3. End-to-End Execution Workflow

The filing lifecycle progresses across 14 linear and conditional phases:

```
[Start Session: Upload PDFs]
         |
         v
[n01_ingest_documents] ------------> pdfplumber (native) -> Fallback EasyOCR (scanned)
         |
         v
[n02_classify_documents] ----------> Ollama (llama3.2:3b) -> Fallback Keyword Signal Matrix
         |
         v
[n03_parse_documents] -------------> Ollama (NuExtract-v3 Q4_K_M) with schema-guided extraction
         |
         v
[n04_verify_pan] ------------------> Cross-document PAN & Name fuzzy matching
         |
         +---------------------------------------+
         |                                       |
    (Salaried)                     (Business / Professional / Mixed)
         |                                       |
         v                                       v
[n05_select_form]                   [nb01_classify_business] (Deterministic keyword resolver)
         |                                       |
         v                                       v
[n06_discover_deductions]           [nb02_parse_financials] (P&L, balance sheet, turnover)
  ^      |                                       |
  | (Loop: Q&A)                                  v
  +------+                          [nb03_evaluate_presumptive] (44AD / 44ADA eligibility)
         |                                       |
         |                                       v
         |                          [INTERRUPT: presumptive_opt_in] (User decision)
         |                                       |
         |                                       v
         |                          [nb04_compute_business_tax] (Unified tax calculation)
         |                                       |
         |                                       v
         |                          [nb05_discover_business_deductions]
         |                                       |
         +-------------------+-------------------+
                             |
                             v
                  [n07_build_deduction_profile] (Caps Chapter VI-A, 80CCD(2), 80TTA/TTB)
                             |
                             v
                  [n08_reconcile_tds] (Form 26AS authoritative vs Form 16 fallback)
                             |
                             v
                  [n09_compute_taxes] (Old vs New Slabs, Surcharge, Relief, Gains)
                             |
                             v
                  [n10_optimize] (Unused 80C/80D/NPS capacity, next-year tax saving)
                             |
                             v
                  [n11_decide_regime] ----> [INTERRUPT: regime_selection] (User confirms)
                             |
                             v
                  [n12_generate_json] (Deterministic ITR-1/2/3/4 JSON assembly)
                             |
                             v
                  [n13_validate_return] (Cross-field consistency & blocking errors)
                             |
                             v
                  [n14_generate_outputs] (Summary PDF with ReportLab + ITR JSON file)
                             |
                             v
                           [END]
```

---

## 4. Detailed Node Architecture

### Node 01: `n01_ingest_documents`
- **Input**: Raw uploaded PDF byte streams.
- **Processing**:
  1. Attempts high-speed digital text extraction via `pdfplumber`.
  2. If character density is low (< 50 characters per page), triggers `EasyOCR` computer vision pipeline for scanned pages.
- **Output**: Cleaned raw text per document with extraction metadata.

### Node 02: `n02_classify_documents`
- **Primary Engine**: `llama3.2:3b` via Ollama with strict label prompts.
- **Resilience Layer**: If Ollama is offline or unconfident, switches to `ocr/fallback_classify.py`.
- **Supported Labels**:
  - `form16_parta`, `form16_partb`, `form26as`, `bank_statement`
  - `pl_statement`, `balance_sheet`, `audit_report`, `turnover_report`, `salary_slip`
- **Dual-Part Handling**: If Form 16 Part A and Part B are combined in a single PDF, both markers are detected, triggering dual parsing in n03.

### Node 03: `n03_parse_documents`
- **Engine**: `numind/nuextract3:Q4_K_M` running locally via Ollama raw API.
- **Templates**: Structured JSON schemas located in `ocr/nuextract_templates/`:
  - Form 16 Part A & B, Form 26AS, P&L Statement, Balance Sheet, Salary Certificate, Capital Gains.
- **Think-Block Stripping**: Cleans `<think>...</think>` tokens generated by Qwen-3.5 architectures before extracting JSON.
- **Annualization**: Salary slips and monthly income proofs (e.g. ₹30,000/month) are automatically annualised ($\times 12$ or multiplied by active employment months).

### Node 04: `n04_verify_pan`
- Extracts PAN and taxpayer name across all parsed documents.
- Validates PAN structure via regular expression `[A-Z]{5}[0-9]{4}[A-Z]{1}`.
- Reconciles identities: verifies that Form 16, Form 26AS, and P&L statements belong to the same taxpayer. Raises non-blocking warning flags on minor spelling mismatches; halts on conflicting PANs.

### Business Nodes: `nb01` to `nb05`
- **`nb01_classify_business`**: Deterministically infers business type (trader, manufacturer, professional) without conflating statutory audit reports with accountancy practices.
- **`nb02_parse_financials`**: Reconciles gross turnover, expenses, and derives net profit arithmetically (`gross_receipts - total_expenses`).
- **`nb03_evaluate_presumptive`**: Checks eligibility for:
  - **Section 44AD**: Turnover $\le$ ₹2 Cr (or ₹3 Cr if cash receipts $\le$ 5%). Deemed profit: 6% (digital/bank) or 8% (cash).
  - **Section 44ADA**: Gross receipts $\le$ ₹50 Lakh (or ₹75 Lakh if cash $\le$ 5%). Deemed profit: 50%.
- **Presumptive Opt-in Interrupt**: If eligible, pauses graph execution for the user to accept presumptive taxation or declare actual books of accounts.
- **`nb04_compute_business_tax`**: Unifies business profits with any secondary salary or capital gains income.

### Node 06: `n06_discover_deductions` (Human-in-the-Loop)
- **Engine**: Gemini Flash / Groq LLM with chat memory.
- **Behavior**: Conducts an intelligent conversation to discover deductions not visible in payroll documents:
  - Section 80C (PPF, ELSS, tuition fees, LIC)
  - Section 80D (Health insurance for self and parents, distinguishing senior citizens)
  - Section 80CCD(1B) (Self NPS up to ₹50,000)
  - Section 24(b) (Home loan interest up to ₹2,00,000)
  - Section 80E (Education loan interest — uncapped)
  - Section 80G (Charitable donations)
  - Section 80TTA / 80TTB (Savings and deposit interest)
  - Rent paid and city (metro vs non-metro for HRA calculations)
- Uses LangGraph `interrupt()` to await user answers, resuming seamlessly upon submission.

### Node 07: `n07_build_deduction_profile`
- Converts conversational statements into a validated numeric profile.
- Applies statutory caps strictly (e.g. 80C at ₹1.5L, 80CCD(1B) at ₹50K).

### Node 08: `n08_reconcile_tds`
- **Rule of Precedence**: Form 26AS is authoritative.
- If Form 26AS is missing, falls back to Form 16 TDS with an audit warning that credit was not cross-verified with the tax department.
- Records Advance Tax and Self-Assessment Tax credits.

### Node 09: `n09_compute_taxes`
- Executes parallel computations for Old Regime and New Regime (Section 115BAC).
- Evaluates marginal relief, surcharge, capital gains tax, and Section 87A rebate.

### Node 10: `n10_optimize`
- Compares unused deduction limits and models "what-if" scenarios.
- Quantifies tax savings for the following financial year.

### Node 11: `n11_decide_regime` (Human-in-the-Loop)
- Generates transparent, plain-English comparative breakdown.
- Emits LangGraph `interrupt()` requiring explicit taxpayer regime selection.

### Nodes 12 to 14: Output Assembly
- **`n12_generate_json`**: Compiles the official, schema-compliant ITR JSON document.
- **`n13_validate_return`**: Runs sanity checks: zero taxable income verification, PAN presence, tax liability vs TDS parity.
- **`n14_generate_outputs`**: Generates a publication-grade ReportLab PDF breakdown and writes artifacts to disk.

---

## 5. Tax Calculation Engine Specifications (FY 2025-26 / AY 2026-27)

All tax arithmetic is housed in `tax/`:

### Slabs & Rebates (`tax/slabs.py`)
- **Old Regime**:
  - Up to ₹2,50,000: Nil (Senior Citizen: ₹3,00,000; Super Senior: ₹5,00,000)
  - ₹2,50,001 – ₹5,00,000: 5%
  - ₹5,00,001 – ₹10,00,000: 20%
  - Above ₹10,00,000: 30%
  - *Section 87A Rebate*: Full rebate up to ₹12,500 if taxable income $\le$ ₹5,00,000.
- **New Regime (Section 115BAC)** — rebuilt by Finance Act 2025:
  - Up to ₹4,00,000: Nil
  - ₹4,00,001 – ₹8,00,000: 5%
  - ₹8,00,001 – ₹12,00,000: 10%
  - ₹12,00,001 – ₹16,00,000: 15%
  - ₹16,00,001 – ₹20,00,000: 20%
  - ₹20,00,001 – ₹24,00,000: 25%
  - Above ₹24,00,000: 30%
  - *Section 87A Rebate*: Full rebate up to ₹60,000 if taxable income $\le$ ₹12,00,000. It is never set against tax on capital gains charged under Section 111A or 112A.
  - *87A Marginal Relief*: Smooths tax for incomes between ₹12,00,000 and roughly ₹12,70,600 so tax payable does not exceed the income exceeding ₹12 Lakh.

### Surcharge and Marginal Relief (`tax/surcharge.py`)
- **Old Regime**:
  - > ₹50 Lakh: 10%
  - > ₹1 Crore: 15%
  - > ₹2 Crore: 25%
  - > ₹5 Crore: 37%
- **New Regime (Section 115BAC)**:
  - Capped at 25% (37% rate eliminated).
- **Special Capital Gains Ceiling**:
  - Surcharge on STCG (111A) and LTCG (112, 112A) is capped at 15%.
- **Marginal Relief**:
  - Enacted at every threshold jump (₹50L, ₹1Cr, ₹2Cr, ₹5Cr) so that incremental tax does not exceed incremental income over the threshold.

### Finance (No. 2) Act 2024 Capital Gains (`tax/capital_gains.py`)
- **Date of Demarcation**: 23 July 2024.
- **Equity STCG (111A)**:
  - Up to 22 July 2024: 15%
  - From 23 July 2024: 20%
- **Equity LTCG (112A)**:
  - Up to 22 July 2024: 10%
  - From 23 July 2024: 12.5%
  - Single annual exemption of ₹1,25,000 (spent against 12.5% gains first).
- **Property LTCG (112)**:
  - Up to 22 July 2024: 20% with indexation.
  - From 23 July 2024: 12.5% without indexation.
  - *Grandfathering Proviso*: For resident individuals/HUFs who acquired property prior to 23 July 2024, the engine computes both methods and selects the lower tax liability.

### Deductions Framework (`tax/deductions.py`)
- **Standard Deduction u/s 16(ia)**:
  - Old Regime: ₹50,000 (limited to gross salary).
  - New Regime: ₹75,000 (limited to gross salary).
- **Employer NPS u/s 80CCD(2)**:
  - Permitted in **both** Old and New regimes (up to 14% of salary under New; 10% private / 14% govt under Old).
- **Professional Tax u/s 16(iii)**:
  - Capped at constitutional limit of ₹2,500/year (Old Regime only).
- **HRA Exemption u/s 10(13A)**:
  - Minimum of: (1) Actual HRA received, (2) Rent paid - 10% of Basic, (3) 50% Basic (Metro) or 40% Basic (Non-Metro).

---

## 6. Frontend Architecture & Design System

The frontend is constructed using **React 19**, **TypeScript**, **Tailwind CSS**, and **Zustand**.

### Visual System
- **11-Step Ink Scale**: From `ink-50` (soft surface) to `ink-950` (deep contrast typography).
- **Accent Palette**: Deep Teal (`#0D9488` / `#115E59`) reserved for recommended regimes and active progress markers.
- **Semantic Liability Tones**:
  - `payable`: Soft red background with dark crimson typography.
  - `refund`: Soft emerald background with dark pine typography.
- **Connected Vertical Rail (`PhaseTracker`)**: Displays live progress across 13 workflow steps with connecting lines and real-time step descriptions.
- **Translucent Navigation & Two-Column Layout**:
  - Overlapping hero section ensuring high visibility of upload areas.
  - Sticky sidebar on desktop for audit logs and document downloads.

---

## 7. Reliability, Diagnostics & Fault Tolerance

1. **Model Decommissioning Resilience**:
   - The `/health` endpoint actively tests whether configured Groq models (e.g. `openai/gpt-oss-120b`) are servable, returning warning banners before a user begins filing.
2. **Local Fallback Engine**:
   - If Ollama is unreachable, keyword matrix classifiers detect Form 16, Form 26AS, turnover registers, and audit reports without failing.
3. **Interrupt Idempotency**:
   - User submissions carry an `interrupt_id`. Double-clicks or network retries are guarded with HTTP 409 Conflict status.
4. **State Checkpointing**:
   - Sessions are persisted via LangGraph checkpointers, enabling seamless recovery across browser reconnects.

---

## 8. Verification & Test Metrics

- **Unit & Integration Tests**: 186 passed in 1.66s.
- **Test Coverage**:
  - `tests/test_tax/test_slabs.py`: Slab thresholds, 87A rebate, and 87A marginal relief.
  - `tests/test_tax/test_surcharge.py`: Old vs New surcharge rates, marginal relief, and senior exemptions.
  - `tests/test_tax/test_capital_gains.py`: Pre/post 23 July splits, property grandfathering, and exemption exhaustion.
  - `tests/test_tax/test_deductions.py`: Standard deduction capping, 80CCD(2), 80TTA/TTB, and professional tax.
  - `tests/test_nodes/test_business_track.py`: Turnover parsing, presumptive taxation, and synthetic document classification.
  - `tests/test_nodes/test_compute.py`: Multi-source TDS reconciliation, gross salary derivation, and contract compliance.
- **Frontend Quality**: Zero TypeScript errors; production build generated in 1.08s.
