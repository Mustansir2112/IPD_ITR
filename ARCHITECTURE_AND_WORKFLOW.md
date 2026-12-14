# Architecture and execution walkthrough

The application runs as one Python worker and one React client. The browser owns interaction state, LangGraph owns workflow state, and pure Python owns tax liability. Files and checkpoints live on the local machine. Live mode can transmit selected input to AI providers. A session URL acts as a bearer capability.

```mermaid
flowchart LR
 UI[React / Zustand] -->|multipart or JSON| API[FastAPI]
 API -->|schedule| Graph[LangGraph]
 Graph --> OCR[PDF text / EasyOCR]
 Graph --> Models[Live providers or demo fixtures]
 Graph --> Engine[Deterministic tax modules]
 Graph --> Saver[Memory or SQLite]
 Graph --> Files[Draft JSON / PDF]
 Saver --> API
 API -->|SSE snapshot| UI
```

## Workflow

The compiled graph has 21 application nodes and 26 directed edges, including entry, exit and two discovery loops. The shared calculation service reads the completed profile on both branches.

```mermaid
flowchart TD
 Start --> n01_ingest --> n02_classify --> n03_parse --> review_extraction --> n04_verify --> nb01_classify_business
 nb01_classify_business --> n05_select_form --> n06_discover_deductions
 n06_discover_deductions --> n06_discover_deductions
 nb01_classify_business --> nb02_parse_financials --> nb03_check_presumptive --> nb05_business_discovery
 nb05_business_discovery --> nb05_business_discovery
 n06_discover_deductions --> n07_build_profile
 nb05_business_discovery --> n07_build_profile
 n07_build_profile --> n08_reconcile_tds
 n08_reconcile_tds --> review_donation
 review_donation --> n09_compute_taxes --> n10_optimize
 review_donation --> nb04_compute_business --> n10_optimize
 n10_optimize --> n11_human_decision --> n12_generate_json --> n13_validate --> n14_generate_outputs --> End
```

| Stage and source | Reads → writes | Side effects and decisions |
|---|---|---|
| LandingPage, api/client, api/uploads.save_uploads | Browser files → staged PDF paths | Validate count, file type, PDF readability, page and byte limits. Reject duplicate contents. Publish the batch after validation. |
| api/routes.start_session | Paths → UUID, initial state | Persist state under the session thread, schedule graph invocation. |
| n01_ingest, n02_classify, n03_parse | Paths → raw text, labels, typed-by-source dictionaries | Read a native text layer. Fall back to local OCR for a short document. NuExtract uses JSON templates. Combined Form 16 can produce two source records. |
| review_extraction, n04_verify | Uncertain source fields → corrected records → identity | The interrupt identifies the source, value and field type. Allowed changes precede every derived decision. Compare available PANs. |
| nb01, n05 or nb02 | Document evidence → track, form candidate or financial statement | Mixed income takes the business branch. Actual receipts and expenses can derive net profit. |
| nb03, n06 or nb05 | Receipts and activity → opt-in. Prior messages → deduction interview | An eligible scheme requires an explicit answer. Discovery appends question/answer pairs and stops at a completion token or eight questions. |
| n07, n08 | Interview and source documents → deduction profile and TDS flags | Normalize personal deductions, cross-check documents and flag discrepancies. |
| n09 or nb04, _computation.compute_comparison | Profile, sources and business basis → old and new regime results | Derive a single credit input per source. Exclude business bank turnover from salary. Both branches call tax/regimes.py. |
| n10, n11 | Both results → suggestions, recommendation, chosen breakdown | Planning suggestions are separate state. Compare liabilities in Python. The regime interrupt can override the recommendation. |
| n12, n13, n14 | Chosen breakdown → export → validation → files | Build a custom draft. Deterministic errors withhold artifacts. Python reconciles liability, credits and the rounded balance. Render JSON and PDF and report write failures. |
| useSessionEvents, ResultsPage | SSE snapshots → decisions or results | A terminal error closes the stream. Validation-blocked sessions show issues and hide downloads. |

## State, contracts and concurrency

`graph/state.py` defines checkpoint channels. Uploaded paths reference raw documents. Parsed channels hold Form 16, Form 26AS, bank, capital-gain, salary and business data. The deduction profile and selected business method feed derived regime dictionaries. The final breakdown is the chosen dictionary. Only messages uses an additive reducer. `graph/audit.py` projects committed nodes into ordered stage events without personal identifiers or amounts. Reconnection receives the current audit snapshot. Client-side chat history is transient.

```mermaid
sequenceDiagram
 participant C as Browser
 participant A as API
 participant G as Graph/checkpointer
 C->>A: POST /sessions/start
 A->>G: Save initial state and schedule
 A-->>C: Session ID
 C->>A: GET events
 G-->>A: Pending question and ID
 A-->>C: waiting_for_input snapshot
 C->>A: POST resume with ID and answer
 A->>A: Lock session, check checkpoint, validate answer
 A->>G: Schedule Command keyed by interrupt ID
 A-->>C: resumed
 G-->>A: Next checkpoint or terminal result
 A-->>C: Updated SSE snapshot
```

| Route | Contract |
|---|---|
| POST /sessions/start | Multipart files. Up to 10 PDFs, 10 MiB each and 32 MiB total. Returns session_id and count. |
| GET /sessions/{id}/events | text/event-stream. Data contains phase, status, percent, ordered audit, current question and ID. Unknown sessions return 404. |
| POST /sessions/{id}/resume | Required interrupt_id plus user_input. A discovery string, correction map, donation decision, boolean opt_in object or chosen_regime object. Invalid answers return 422 and stale answers return 409. |
| POST /sessions/{id}/review-donation | Reopens a saved draft whose sole blocking error is 80G. The graph clears derived amounts and pauses for donation_review. Exclude the claim or confirm an amount, payment method and category. Both tax calculations and the explicit regime decision run again. |
| GET /sessions/{id}/results | Current status, reviewed fields, both calculations, selected result and validation flags. Processing may still be underway. |
| GET /sessions/{id}/download/{json,pdf} | Available after successful rendering and validation. Otherwise 404 or 409. |
| GET /health | Live diagnostics or explicit offline demo status. |

The per-session lock serializes checkpoint inspection and scheduling. An active task suppresses the old interrupt. The API passes the answer keyed by LangGraph interrupt ID. Locks are process-local. Multiple API workers would require a durable compare-and-set or lease. A browser refresh reopens the event stream. Development checkpoints expire at restart. A persistent run interrupted mid-step requires recovery or a new session.

## Design decisions and SOLID

| Principle or pattern | Implementation and trade-off |
|---|---|
| Single responsibility | api/uploads.py owns batch validation and storage. api/answers.py validates the pending question. The route coordinates HTTP and scheduling. Extraction and liability have separate tests. |
| Open/closed | DOC_ROUTING in n03 maps a supported classifier label to an extractor template and state field. New financial semantics still require explicit downstream work. |
| Substitutability | NuExtract and demo.extracted_fields both accept document text and a template path and return a field dictionary. Demo admission is limited to known fixture bytes. |
| Interface segregation | tax/regimes.py takes salary, deductions, income and credits as values. It has no file, HTTP, PDF or graph API. Callers can exercise the arithmetic independently. |
| Dependency inversion | _computation invokes pure tax functions through value arguments. Graph nodes choose the extractor at their boundary. Provider composition remains partly module-level. |
| State machine and observer | LangGraph models branches, pauses and replay. SSE supplies one-way updates. Ordinary POSTs carry user decisions, avoiding a bidirectional socket protocol. |
| Factory and adapters | agents/models.py constructs optional cloud clients. OCR wraps NuExtract HTTP and PDF readers. storage/checkpointer.py selects memory or SQLite and manages its lifetime. |

The fixed assessment year keeps changing legislation explicit. React and Zustand share session snapshots across upload, processing and results routes without making the browser a second tax engine. A queue, separate tax microservice and vector database are unnecessary for one local user. Scaling to multiple users needs authentication, record ownership, encrypted retention, durable background work and distributed interrupt claims.

## Dependencies

FastAPI, Pydantic, pydantic-settings, multipart and Uvicorn serve and validate requests. LangGraph and its savers provide resumable control flow. LangChain Core represents messages and the Groq, Google and Ollama adapters invoke their respective models. HTTPX calls NuExtract and probes health. pdfplumber reads text and tables, PyMuPDF validates and rasterizes PDFs, and EasyOCR, NumPy and Pillow support OCR. ReportLab renders the review report. Pytest and pytest-asyncio run the backend suite. Coverage, Ruff and Pyrefly are development tools. React Router handles routes, Zustand holds session views, Axios and EventSource transport requests and updates, react-dropzone handles input, hot-toast reports errors, and Lucide, Tailwind and Vite build the interface. Playwright tests the browser against the running API.
