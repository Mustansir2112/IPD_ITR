# Official source register

Reviewed on 15 December 2026. The scope is the supported individual simulation, including the particular provisions listed in the [mapping](STATUTORY_SECTION_MAPPING.md).

| Official text | Use and period |
|---|---|
| [Department consolidated Act](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf) | TY 2026–27. §2(101), 11, 19, 22, 58, 123, 124, 126, 129, 133, 153, 156, 196–198, 202, 516 and Schedules III and XV. |
| [Finance Act 2026, published Gazette](https://www.incometaxindia.gov.in/documents/d/guest/finance-act-2026-pdf-1) | §3 and First Schedule Part I-B. Charge, older regime, surcharge treatment and cess. See also [Gazette publication](https://egazette.gov.in/WriteReadData/2026/271439.pdf). |
| [CBDT Notification 22/2026, 20 March 2026](https://www.incometaxindia.gov.in/documents/81799/11848482/En-Notified-IT-Rules-2026-20-03-2026.pdf/a332bf2a-da14-8b94-dde2-5a2ea1428318?t=1773990110473) | Income-tax Rules 2026, Rules 215, 245, 278 and 279. Printed Forms 130, 131 and 168. |
| [Form 168 guidance](https://www.incometaxindia.gov.in/documents/d/guest/fn-168) and [annual statement service](https://www.incometaxindia.gov.in/tax-services/process-annual-tax-statement-e-filing-form-26as-form-168) | TDS, TCS, payment and transaction reporting. Data may also cover demands/refunds and proceedings. A statement is evidence, not automatically an income ledger. |
| [Department AY 2025–26 rate table](https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-3) | FY 2024–25 salary and historical rebate. |
| [CBDT Circular 3/2025](https://incometaxindia.gov.in/news/circular-no-03-2025.pdf) | FY 2024–25 salary TDS guidance. |
| [Department AY 2026–27 rate table](https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1) | FY 2025–26 salary, §115BAC slabs, rebate and surcharge. |
| [CBDT Circular 2/2026](https://wmstatic-prd.incometaxindia.gov.in/documents/81799/15520974/Circular-2-2026.pdf/b6319b70-ef3c-0496-867e-a50ca390b724?t=1774515911888) | Certificate timing for the quarter ending December 2025. Historical administrative context only. |

## Retrieval provenance

The repository originally read four plain text files. There was no embedding service, vector database or ingestion job to migrate. The active index uses reviewed summaries and official links. It does not redistribute government PDFs. Full source downloads from this workstation returned HTTP 403 or TLS verification errors. The official texts were inspected through web document access. No TLS checks were disabled.

Run `python -m scripts.index_rules` to export the current reviewed chunks. Each record stores its income period, policy ID, legislation, effective date, topic, provision, source URL, content version and superseded flag. The effective date refers to the income period, not the publication date of every circular. Retrieval rebuilds sparse word vectors from reviewed notes for the selected policy and excludes superseded or wrong-period records before scoring. The exported JSONL is for review. Changes to it cannot alter runtime tax calculations. Legacy text files are retained for historical audit only. A missing verified match produces no recommendation. Add a reviewed summary and test when extending coverage.

This register is a selected set of authorities. It does not certify exhaustive coverage of every circular, amendment or filing-utility schema.
