# Final audit of the local demonstration milestone

The repository runs a credential-free document-to-draft demonstration for FY 2024–25 / AY 2025–26. A salary-only run with ₹15 lakh gross, ₹75,000 standard deduction and ₹1,10,000 TDS yields ₹20,000 payable under the new regime. A 44AD election, actual-profit alternative, professional practice, mixed income, dated equity gain and correction all traverse the same application entry points. Verification includes both successful drafts and cases where withholding the draft is the correct outcome. [Test report](../testing/TEST_REPORT.md)

### Architecture change

| Baseline | Current milestone |
|---|---|
| Salary and business nodes supplied different inputs and computed at different times | Both consume reviewed records and reconciled credits through compute_comparison. |
| An extraction acknowledgment happened after regime selection | Source review precedes all calculations and the explicit regime decision. |
| Resume used a read-then-schedule check with a race | A session lock serializes question validation and keyed scheduling in one worker. |
| Exceptions could leave a browser waiting and invalid files were downloadable | The API and UI recognize terminal error and validation-blocked states. Downloads require successful output generation. |
| CLI scenarios bypassed the graph and the presentation depended on live services | An explicit demo adapter substitutes bounded language/extraction responses. The on-screen figures come from the real tax engine. |

The [architecture and code walkthrough](../../ARCHITECTURE_AND_WORKFLOW.md) covers module responsibilities, SOLID trade-offs, dependency choices, sequence diagram and route contracts. The [bug fix report](BUG_FIX_REPORT.md) links root causes and regression evidence.

### Remaining issues, ordered by impact

| Priority and scope | Consequence | Next verification or implementation |
|---|---|---|
| P0 if used for actual filing | Custom JSON lacks the official envelope, eligibility decisions and schedules. A draft can omit 234A/B/C interest, fees, TCS, loss offsets, complete HRA periods, property treatment or election history. | Compare independent worked returns with the official AY-specific utility, implement unsupported facts and schedules and add explicit validation gates before enabling filing. |
| P0 if exposed to multiple users | A session URL grants access. PDFs and checkpoints can contain full identities and financial information. | Implement ownership checks on every session endpoint, retention and encrypted storage. Keep the current server on loopback. |
| P1 live extraction | Business source review, combined or mixed scanned pages, annualization and deduction overlap can require manual reconciliation. Bank-derived salary is estimated. | Add representative consented or anonymized scans, source/page provenance, typed P&L correction and evidence-based deduction reconciliation. |
| P1 deployment reliability | Per-process locks and tasks do not coordinate multiple workers. A failure between upload publication and checkpoint initialization can leave local files. A crash may require starting over. | Add storage cleanup, durable task recovery and atomic claims before scaling. |
| P1 live provider availability | This audit did not establish an end-to-end live-model run. Demo success cannot measure extraction accuracy, latency or cloud quotas. | Verify the named models with the configured providers on anonymized documents. Measure field-level errors and timeout behavior. |
| P2 maintenance and operations | Legacy numeric helpers and dictionary-shaped state remain. Live models, OCR weights, platform-specific live dependencies, hosted CI and accessibility require further verification. | Extend typed source boundaries and coverage of live adapters. Run hosted checks and accessibility review. |

Within the three bundled presentation cases, no unresolved P0 or P1 prevents the rehearsed local demonstration. [Tax scope and official sources](../tax/SUPPORTED_RULES.md)

### Run and present

Follow [setup](../SETUP.md) for the live and demo commands, including health, install, build and test steps. The [demo guide](../presentation/DEMO_GUIDE.md) includes a 60-second introduction, timed presentations, expected amounts and fallback. The [interview guide](../presentation/INTERVIEW_GUIDE.md) contains 48 questions. No changes were pushed to a remote repository.
