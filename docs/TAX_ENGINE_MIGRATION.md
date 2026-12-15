# Tax engine migration

## Result

The application now routes new returns to TY 2026–27 and preserves explicit policies for FY 2024–25 and FY 2025–26. Its three individual salary policies use one shared computation path. Official rules, rather than proposed rules or calculator examples, informed the year-specific parameters. The statute mapping is recorded in [STATUTORY_SECTION_MAPPING.md](STATUTORY_SECTION_MAPPING.md).

## Regression figures

All three policies apply a ₹75,000 new-regime salary deduction and calculate ₹14,25,000 taxable income from ₹15,00,000 gross salary.

| Period | Slab tax | Cess | Liability | ₹1,10,000 TDS balance |
|---|---:|---:|---:|---:|
| FY 2024–25 / AY 2025–26 | ₹1,25,000 | ₹5,000 | ₹1,30,000 | ₹20,000 payable |
| FY 2025–26 / AY 2026–27 | ₹93,750 | ₹3,750 | ₹97,500 | ₹12,500 refund |
| TY 2026–27 | ₹93,750 | ₹3,750 | ₹97,500 | ₹12,500 refund |

The TY 2026–27 policy adds boundaries at ₹16,00,000, ₹20,00,000 and ₹24,00,000. Its ₹12 lakh rebate and ₹60,000 cap are kept distinct from relief above the threshold. Surcharge marginal relief and rebate marginal relief are independent calculations.

## Architecture and data

The centralized policy registry and formula path are described in [TAX_POLICY_ARCHITECTURE.md](TAX_POLICY_ARCHITECTURE.md). The UI sends period, residence, age band and employer category with each session. Existing unversioned checkpoints resolve against the years they already contain. Unsupported year combinations stop with an error. The JSON schema is version 2 and identifies its policy. Exported JSON explicitly says it is not a government filing schema.

OCR recognizes the rule-based TY 2026–27 Form 130, Form 131 and Form 168 extraction schemas alongside older Form 16 and Form 26AS adapters. A combined Form 168 and certificate is reconciled by PAN, amount paid and TDS. Salary total mismatches, duplicate inputs and year conflicts block the return. Sources and page references are retained when resolvable. Capital gains without required transfer dates, holding period, STT or indexed comparison are sent to manual review. Mixed special-rate income near enhanced surcharge thresholds is also flagged.

HRA keeps the four-city list for the two historical periods. TY 2026–27 uses Rule 279's expanded list. Employee NPS, additional personal NPS and employer NPS remain separate fields. Deductions derived from the interview require explicit confirmation. User confirmations are not legal certification.

## Documentation and setup

- [Statutory section mapping](STATUTORY_SECTION_MAPPING.md)
- [Policy architecture](TAX_POLICY_ARCHITECTURE.md)
- [Official rule sources](TAX_RULE_SOURCES.md)
- [Limitations](LIMITATIONS.md)
- [Test report](TEST_REPORT.md)

Run the Windows demo with the commands in the root README, install the locked dependencies, set `APP_MODE=demo`, start `main:app` on `127.0.0.1`, then start the Vite frontend. Select the intended period before uploading. Demonstration PDFs in `frontend/public/samples` are explicitly synthetic and have labelled rows, not official certificate layouts.
