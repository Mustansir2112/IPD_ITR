# Baseline at 08bf05b

On 13 December 2026, local main was one commit ahead of origin/main. The only reported untracked path was .claude/. Both were preserved. The existing Python 3.11 environment ran 218 tests successfully. The frontend passed oxlint and its TypeScript/Vite production build on Node 24.14.0. There was no frontend test script. The API returned 200 (degraded) for health, 404 for unknown results and 422 for an empty upload. The baseline TestClient emitted a Starlette/httpx deprecation warning. A clean installation and live-provider extraction were not established by these checks.

| Issue ID | File/module | Root cause | Severity | Impact | Reproduction | Proposed fix |
|---|---|---|---|---|---|---|
| FY | tax/slabs.py, tax/capital_gains.py, graph/state.py | The latest commit moved calculation, examples and expectations to AY 2026–27 | P0 | Incorrect liability for the requested year | Compare slab tax at ₹8 lakh and pre-July equity gains with AY 2025–26 tables | Restore year-specific rates, samples and expectations together |
| ORDER | graph/builder.py | nb04 precedes nb05, n07 and n08 | P0 | Business and mixed results omit discovered deductions | Follow the edges from nb03 to n10 | Compute after reconciliation |
| BASIS | nb02, nb03, nb04 | Missing split becomes all digital, eligibility doubles as consent, missing profit becomes 8% | P0 | Invented taxable profit | Supply turnover alone, then decline the scheme | Preserve unknowns and require a valid election |
| CORRECT | n13_validate.py | Correction is appended to flags after calculation | P0 | A corrected figure changes no outputs | Follow a correction from the confidence form | Confirm typed source fields before dependent steps |
| EXPORT | n12, n14, download route | Export reconstructs figures and writes files despite errors | P0 | Invalid or inconsistent result available for filing | Compare salary-only standard deduction to a business export | Map from chosen result, label draft and gate artifacts |
| SESSION | api/routes.py | Error phase falls through to processing, resume checks before scheduling | P1 | Endless wait or duplicate answer | Inspect error phase and two reads of one interrupt | Terminal status and single-worker atomic claim |
| SOURCES | n03, n04, nb02 | Multiple documents of one type overwrite each other, P&L identity handled separately | P0 | Mixed identities or lost income | Trace two Form 16 Part B documents | Block conflicting records until supported |
| RULES | n07, n09, n12, n13 | 80E collected but omitted from engine input, 80CCD(2) absent from export, blanket new-regime check | P0 | Deduction or output differs from computation | Trace deduction profile to selected export | Share computation values |
| UPLOAD | sessions/start | Extension-only checks, unbounded reads, original filenames | P1 | Invalid uploads and collisions | Inspect upload loop | Bound and validate batch, assign unique paths |
| PRIVACY | n04, nb02, audit stream | Identity and financial values embedded in audit text | P1 | Sensitive session data exposed | Inspect PAN verification messages | Minimize identifiers and restrict deployment |
| DEMO | scripts/demo_scenarios.py | Scenarios invoke computation nodes directly | P1 | Cannot rehearse graph or interrupts offline | Follow demo entry point | Controlled provider fixtures inside real graph |

The suspected additive audit reducer is absent. Only messages has a reducer. Audit lists are replacement values. Further review is needed for retry idempotence, residency and election eligibility, historical checkpoints, extraction failure, rounding, surcharge, special-rate rebates, and credit provenance. UI redesign and broader package restructuring are deferred until financial and workflow checks pass.

Implementation order is year correctness, source review and business computation, validation and export gating, session lifecycle, synthetic workflow verification, then remaining presentation and hardening work.
