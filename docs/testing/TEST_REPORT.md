# Verification report

For the subsequent live Chrome runs with high-value documents, see the [live browser verification](HIGH_VALUE_BROWSER_REPORT.md). The historical results below describe the earlier offline verification.

Executed on Windows with Python 3.11 and Node 24 against the working tree. No real taxpayer records were used. The clean Python environment installed requirements-dev.txt, including the resolved requirements-demo.lock. Browser automation launched a real FastAPI/Uvicorn service and Vite client with APP_MODE=demo and empty cloud keys.

| Check | Observed result |
|---|---|
| Baseline backend | 218 tests passed before changes. Some expected amounts matched the wrong assessment year. |
| Backend after Section 80G fix | 275 passed. Statement coverage was 81% across api, agents, demo, graph, ocr, storage and tax, with 2,417 statements and 451 missed. |
| Financial modules | tax/regimes.py, tax/business.py, tax/forms.py, tax/hra.py and tax/deductions.py reached 100% statement coverage. tax/capital_gains.py reached 93%, tax/money.py 85%, tax/slabs.py 98% and tax/surcharge.py 97%. |
| Local static checks | Ruff F/E9 checks passed. Pyrefly reported zero errors with one suppression. |
| Browser | 12 Playwright checks passed across desktop Edge at 1366×900 and mobile viewport emulation at 390×844. The desktop payable and mobile blocked views were visually inspected. The tests exercise five interrupt components, page refresh, three example downloads, expired-session recovery and blocked artifacts. |
| Section 80G | Browser checks supply a simulated legacy block and review event. Separate API tests reopen a synthetic blocked graph checkpoint, reject duplicate reopens and invalid cash claims, require renewed regime confirmation and check JSON and PDF results. The tests cover correction, exclusion, both regimes, all four categories and the qualifying limit. |
| Frontend toolchain | npm ci, oxlint, TypeScript and Vite production build succeeded. npm reported zero known vulnerabilities after compatible lockfile updates. |
| Offline fallback | python -m scripts.demo_scenarios reported 19 checks passed and zero failed. |
| Persistence and artifacts | A temporary SQLite checkpoint was recovered after closing and reopening the saver. Successful HTTP cases inspect JSON and actual PDF text. A six-page synthetic report was rendered and visually inspected. |
| Python advisory scan | pip-audit initially identified 42 advisories against Pillow 12.3.0. Pinned Pillow 13.0.0, regenerated the full demo lock and reran the audit. No known vulnerabilities were reported for the applicable pinned demo packages. |
| Installed live environment | Also updated the Torch dependencies filelock and setuptools. Removed the orphaned orjson package after confirming it had no reverse dependencies and the advisory service listed no patched release. The final site-packages audit reported no known vulnerabilities, uv found all 104 installed packages compatible, EasyOCR and PDF imports passed, and all 259 backend tests passed in this environment too. |
| Dependency resolution | The full live and development requirements resolved together and were installed in the project environment on Windows. A hosted Linux CI run and clean live OCR inference were outside the executed checks. |

### Scenario coverage

The numbers below correspond to the original 20 acceptance scenarios. Multiple requirements overlap within one execution.

| Requested scenario | Exercised boundary and observed behavior |
|---|---|
| 1, 2, 3. Salary, additional deductions, missing Form 26AS | Full HTTP upload and real graph. A ₹10,000 eligible education-interest answer reaches the old regime. A Form 16 alone can complete with an unverified credit warning. |
| 4. TDS mismatch | Full HTTP case with separate Form 26AS showing ₹1 lakh against Form 16's ₹1.10 lakh. The calculation gives ₹30,000 payable with the lower credit. The existing blocking reconciliation policy withholds both artifacts pending review. |
| 5. Salary and gains | Full HTTP case with ₹1 lakh section 111A gain dated August 2024. Special-rate tax is ₹20,000. Total liability including cess is ₹1,50,800 and candidate form ITR-2. |
| 6, 7. Business opts in or declines | Browser and HTTP exercise opt-in. ₹72 lakh turnover with the known split gives ₹4.40 lakh under 44AD. A separate HTTP case declines, takes ₹18 lakh actual profit and chooses the old regime, yielding ₹3,63,480 after the specified 80E deduction and cess. |
| 8, 9. Professional and mixed income | HTTP sessions using the synthetic medical practice yield ₹3,01,600 new-regime liability alone and ₹7,46,200 with the matching salary sample. |
| 10, 11, 12. Refund, payable and nil | The browser checks the displayed balances of ₹65,800 refund, ₹20,000 payable and ₹0, respectively. HTTP tests assert the selected liability and output consistency. |
| 13, 14. Missing field and material correction | A required missing salary rejects an empty reply. Entering ₹10 lakh changes the new-regime liability to ₹44,200. The UI waits for explicit regime confirmation afterward. |
| 15, 20. Mixed identities and blocking validation | Full HTTP and browser runs combine a salary document and a different proprietor's P&L. Both downloads are unavailable and the UI displays the blocking issue. |
| 16. Invalid input | A valid sample followed by invalid bytes rejects the upload batch. This test exercises demo admission and atomic batch handling. Live parser handling of arbitrary malformed PDFs has less coverage. |
| 17. Provider failure | Injected timeout at the extraction-provider boundary enters a terminal error and denies download. A separate injected graph exception verifies generic event text. No real provider outage was induced. |
| 18. Reconnection | The browser refreshes while a question is pending. The HTTP tests open the snapshot stream again and check the same question and ID. |
| 19. Concurrent resume | At each interrupt, two simultaneous POSTs using the same ID return one success and one conflict. Missing IDs, stale IDs and IDs from another session are rejected. |

### What remains unverified

- The subsequent live run exercised native-text PDFs and the configured provider workflow. It did not independently attribute every response to a specific provider or exercise EasyOCR on a representative scan corpus.
- Independent official-utility comparison across every supported tax combination and a filing-utility import. Both downloadable artifacts have an application-specific draft contract.
- Multi-worker interruption, load tests, migration of old checkpoint schemas, income-source provenance across multiple employers, accessible interaction with screen readers and a Linux CI execution.
- Frontend statement coverage and Python branch coverage were not measured. The backend percentage excludes scripts, configuration, the frontend and test code.

Use the [setup commands](../SETUP.md) to reproduce the checks. The [defect register](../audit/BUG_FIX_REPORT.md) relates regressions to their original causes.
