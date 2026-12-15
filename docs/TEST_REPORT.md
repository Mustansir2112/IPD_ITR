# Tax period migration verification

Verification was run on the local workspace on 15 December 2026 with synthetic inputs. No personal taxpayer files or public tunnel were used.

| Check | Result |
|---|---:|
| Python unit, scenario, and API tests | 352 passed |
| Ruff CI rule set (`F,E9`) | Passed |
| Pyrefly | 0 errors, 1 suppressed |
| Frontend lint | Passed |
| Frontend TypeScript check | Passed |
| Frontend production build | Passed |
| Desktop and mobile Chrome workflows | 20 passed |
| Local Ollama PDF ingestion, one workflow per tax period | 3 passed |

The Chrome workflows exercised period selection, salary and credit uploads, slab display, payable/refund result, JSON download, PDF download, reload persistence and mixed-period rejection. All 20 desktop/mobile cases reported passed. The local Ollama checks used synthetic salary and annual credit PDFs. They returned ₹1,30,000 liability and ₹20,000 payable for FY 2024–25 and ₹97,500 liability and ₹12,500 refund for FY 2025–26 and TY 2026–27. Exported amounts matched the API response. PDF pages were rendered and inspected.

The test inputs use synthetic labelled documents. These runs verify the implementation and pipeline behavior, not OCR accuracy on every real document form or legal compliance for every taxpayer.
