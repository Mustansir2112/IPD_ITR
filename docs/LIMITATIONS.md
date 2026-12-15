# Supported scope and limitations

This repository prepares an illustrative computation. It does not submit returns, make payments or issue a filing JSON that conforms to a government utility.

## Requires review or is outside scope

- The RAG index contains reviewed summaries with official links, not full-text indexed copies of every notification, circular, Gazette corrigendum or later clarification. Rule-specific source passages should be checked before extending coverage.
- Form 130 and Form 168 have rule-informed field templates, but the sample documents are synthetic labelled summaries, not realistic notified layouts. A real statement layout with ambiguous or unreadable fields needs extraction review. The application does not claim complete coverage of every officially allowed form variant.
- Multiple employers with overlapping allowances or deductions, and prior-employer adjustments, require manual reconciliation. The application refuses ambiguous duplicate totals.
- AIS/Form 168 amounts can overlap Form 130 and bank evidence. They are not summed automatically. A non-salary certificate is supported only when PAN, income kind, payment and annual credit reconcile. Other interest and receipts need manual classification and confirmation.
- HRA and LTA require employer evidence, actual rent or travel evidence, salary definitions, dates and statutory conditions. The UI can only confirm information represented in its supported fields. Rule 279 HRA city rates are period-specific.
- Deduction eligibility often depends on recipient status, relationship, age, payment mode, proof and election history. Interview confirmation is not a replacement for certificates or legal review. Donation categories are subject to additional review.
- The standard listed equity and property holding periods and selected rates are implemented. Asset-specific reorganization rules, foreign securities, derivatives, unlisted-share distinctions, grandfathering edge cases, loss netting/carry-forward, buybacks, virtual digital assets and complex cost bases need a complete broker/tax-lot schedule and remain unsupported. The engine blocks unclassified gains where detected.
- Rebate interactions and special-rate income are implemented for supported cases. Historical FY 2024–25 mixed special-rate gains near enhanced surcharge thresholds are blocked for manual calculation. TY 2026–27 mixed gains close to surcharge limits are flagged because the capped surcharge and threshold base require review.
- Presumptive taxation requires verified activity classification, cash/digital split, election history, turnover and declared profit. Tonnage methods, audit consequences and all special categories under Section 58 need individual support.
- Interest and late fees, tax losses, foreign tax relief, AMT, agricultural income integration, deductions outside the listed scope, other heads requiring source documents and filing-time changes are not a complete assessment of liability. Verify them before relying on a refund or payment estimate.
- The three implemented personal periods have selected official authority and deterministic regression coverage. This is not a legal opinion or a representation that every individual taxpayer condition is covered.

See the [source register](TAX_RULE_SOURCES.md) and [crosswalk](STATUTORY_SECTION_MAPPING.md) for the material reviewed.
