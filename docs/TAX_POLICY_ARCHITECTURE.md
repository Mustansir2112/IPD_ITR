# Tax policy architecture

## Supported income periods

| Key | Period | Law | Default |
|---|---|---|---|
| `FY2024-25` | FY 2024–25, AY 2025–26 | Income-tax Act, 1961 and Finance (No. 2) Act 2024 | No |
| `FY2025-26` | FY 2025–26, AY 2026–27 | Income-tax Act, 1961 and Finance Act 2025 | No |
| `TY2026-27` | Tax Year 2026–27 | Income-tax Act, 2025 and Finance Act 2026 | Yes |

Each new workflow asks `/policies` for the options and posts an explicit policy key with residence, age band and government employer status. The backend rejects unknown keys. `tax.policies.for_state` infers the original FY 2024–25 policy only for unversioned checkpoints whose stored year fields agree. The inference is read-only. Each policy has an immutable ID and schema version.

## Calculation path

The policies in `tax/policies.py` own effective dates, slabs, deduction and rebate parameters, HRA city lists, document names, capital gains parameters, surcharge bands and statutory cross references. `tax/regimes.py` computes both regimes with shared operations. The rebate helper reports regular rebate and rebate marginal relief separately. `tax/surcharge.py` handles surcharge relief separately and caps gains surcharge before cess. Ordinary gains and each supported special-rate category remain separate. `tax/money.py` implements decimal statutory rounding.

Extraction adapters turn printed period labels, Forms 16/26AS and Forms 130/131/168 into the same internal records. A mismatch in labels, a duplicate statement, an unexplained non-salary credit, or an unclassified gain blocks the draft for review. Evidence rows retain document, printed field, amount, page when resolvable, confidence, income period and a policy-mapped provision. The LLM does not calculate rates or limits. Interview-suggested deductions receive a separate taxpayer confirmation before they enter the computation.

`tax.rules.retrieve` filters reviewed rule summaries by period and legislation before ranking them. Recommendations simulate one supported claim at a time through the deterministic engine. The JSON export declares its schema version and policy ID, marks itself as an illustrative draft, and includes sources, validation warnings and both regime results. The PDF presents the same figures and period. Neither is an official filing payload.

## Saved returns and database migration

The existing SQLite checkpoint schema remains usable. Existing FY 2024–25 checkpoints have no policy key, so the application reads their stored financial and assessment years and assigns the historical policy in memory. It does not recalculate saved tax values. New runs save the explicit policy metadata. Back up `data/sessions.db` before deployment and retain the older application build if exact historical replay is required. There is no destructive schema migration.

If a checkpoint has a missing or conflicting tax year, the application stops it for review instead of selecting a current policy. Starting a new calculation creates a new session. It never silently changes an existing return's year.

## Adding a policy

Add a frozen `Policy` instance with official sources, then add independent boundary and regression tests. Add extraction and report mappings only when the official form or field is verified. Never update an existing policy's parameters to represent a later period. Update `tax/rules.py` and the statutory source register alongside it. Unsupported periods must continue to fail explicitly.

For verified law and known gaps, see [statutory mapping](STATUTORY_SECTION_MAPPING.md), [official sources](TAX_RULE_SOURCES.md) and [limitations](LIMITATIONS.md).
