# Individual computation crosswalk

The historical columns apply to FY 2024–25 and FY 2025–26 under the 1961 Act. The final provisions apply from 1 April 2026 through 31 March 2027 in this release. Each row describes the simulator's coverage. Matching outcomes do not imply identical legal tests.

| Historical provision and rule | TY 2026–27 provision and rule | Implementation and source |
|---|---|---|
| 115BAC. FY24 starts at ₹3 lakh. FY25 starts at ₹4 lakh. | 202(1) and (2). ₹4 lakh nil, then six rates through 30%. Most personal deductions excluded. | tax/policies.py, slabs.py, regimes.py [A §202](#sources) |
| 87A. Resident only. Old ₹5 lakh / ₹12,500. New FY24 ₹7 lakh / ₹25,000, FY25 ₹12 lakh / ₹60,000. | 156. Old unchanged. New ₹12 lakh / ₹60,000. Marginal relief above threshold limited to eligible ordinary tax. Apply §198(7) separately. | tax/slabs.py, regimes.py [A §§155–156, 198](#sources) |
| 16(ia). Salary up to ₹50,000 old or ₹75,000 new | 19(1) table row 2. Same lower-of-salary test, once per individual | tax/regimes.py [A p.46](#sources) |
| 16(iii). Employment tax paid, old only | 19(1) row 1, denied under 202(2). Model single-state ceiling ₹2,500. | tax/regimes.py [A §§19, 202](#sources) |
| 10(13A), Rule 2A. HRA least of allowance, rent above 10% and 50% or 40% of salary | 11, Schedule III row 11, Rule 279. Hyderabad, Pune, Ahmedabad and Bengaluru join Mumbai, Delhi, Kolkata and Chennai at 50%. Old regime only. | tax/hra.py, graph/nodes/n07* [R rule 279](#sources) |
| 10(5), Rule 2B. Qualifying leave travel | 11, Schedule III row 8, Rule 278. Only employer-certified exempt component in old regime. No fare determination. | tax/regimes.py, ocr/nuextract_templates [R pp.244 and 744](#sources) |
| 80C, 80CCC, 80CCD(1), aggregate 80CCE. Qualifying investments, annuities and employee NPS share ₹1.5 lakh. | 123 read with Schedule XV. Aggregate ₹1.5 lakh. Own notified pension contribution limited to 10% of employee salary or 20% of qualifying gross income for other individuals. | tax/deductions.py [A §123, Sch XV](#sources) |
| 80CCD(1B). Separate personal top-up up to ₹50,000 | 124(3). Same limit. No reuse of the employee contribution. Minor accounts and UPS exceptions outside scope. | graph/nodes/n07*, tax/deductions.py [A §124](#sources) |
| 80CCD(2). Employer NPS separate from employee contribution | 124(1)–(2), 202(2). Central or state government 14%, other employers 10% old and 14% new. Basic plus contractually qualifying DA, excluding other allowances and perquisites. | graph/nodes/_computation.py, tax/deductions.py [A §124](#sources) |
| 80D. Self/family and parents have separate eligible health limits | 126. ₹25,000 per supported group, ₹50,000 for qualifying resident senior coverage. Non-cash premiums only in this workflow. | tax/deductions.py, review_claims.py [A §126](#sources) |
| 80E. Interest on eligible higher education borrowing | 129. Actual qualifying interest for first year and seven following years or until paid, whichever occurs earlier. | tax/deductions.py, review_claims.py [A §129](#sources) |
| 80G. Confirm recipient, category, payment and limit | 133. 50% or 100% with or without 10% adjusted income cap. Cash above ₹2,000 excluded. UI category letters are internal. | tax/donations.py, review_donation.py [A §133](#sources) |
| 80TTA, 80TTB. Savings or resident senior deposit interest | 153(2)(a)–(b). ₹10,000 savings or ₹50,000 eligible deposits, respectively. Include income before relief. | _income.py, tax/deductions.py [A §153](#sources) |
| 24(b). Interest for self-occupied property | 22(1)(b), (2)–(5), 202(2). Old only. ₹2 lakh for qualifying certified acquisition or construction within five years from borrowing year end, ₹30,000 other eligible cases. | tax/deductions.py, review_claims.py [A §22](#sources) |
| 111A. Qualifying short-term listed equity gains, 15% before 23 July 2024 and 20% from that date | 196. 20%, subject to STT conditions. Resident unused basic exemption may apply. | tax/capital_gains.py [A §196](#sources) |
| 112A. Eligible equity long gains. FY24 split 10% / 12.5% with shared ₹1.25 lakh exemption | 198. 12.5% above ₹1.25 lakh. No rebate against this tax. | tax/capital_gains.py, slabs.py [A §198](#sources) |
| 112. Other long gains and transition relief | 197. Generally 12.5%. Resident pre-23 July 2024 land or building comparison against 20% indexed. Require both computed gains. | tax/capital_gains.py [A §197(3)](#sources) |
| 2(42A). Holding classification subject to asset and transfer date | 2(101). Listed securities and equity-oriented funds use 12 months. Ordinary immovable property uses 24 months. Short-term through the anniversary. | tax/capital_gains.py [A §2](#sources) |
| 44AD and 44ADA. Trading and specified profession presumptive methods | 58(2) rows 1 and 3. Eligible residents only. Business 6% qualifying digital and 8% otherwise. Profession 50%. Higher declared profit controls. Thresholds ₹2/3 crore and ₹50/75 lakh with cash at most 5% for higher limits. | tax/business.py, graph/nodes/business [A §58](#sources) |
| Annual Finance Acts. Old age bands, surcharge and cess | Finance Act 2026 §3 and First Schedule Part I-B. Resident old-regime nil limits ₹2.5/3/5 lakh. Non-residents ₹2.5 lakh. 10/15/25/37% surcharge, 25% maximum new, protected gains maximum 15%, relief before 4% cess. | tax/policies.py, surcharge.py [F](#sources) |
| 288A and 288B. Round total income and balance | 516. Discard paise, round to nearest ₹10, last digit 5 rounds up. Refund magnitude rounded before restoring sign. | tax/money.py [A §516](#sources) |
| Form 16 Parts A/B. Form 16A is a separate non-salary certificate. | Rule 215, Form 130 TDS details and salary annexure, Form 131 non-salary TDS, §395(4). | ocr/documents.py, n03_parse.py [R pp.743–749](#sources) |
| 26AS, AIS and TIS can overlap | §510 and Rule 245, Form 168 annual statement. Normalize tax credits separately. No automatic merger of two annual summaries. | ocr/documents.py, n03_parse.py, n08_reconcile_tds.py [R rule 245](#sources) |

## Sources

- [A • Income-tax Act, 2025 consolidated with Finance Act 2026](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf)
- [F • Finance Act, 2026, Gazette text](https://www.incometaxindia.gov.in/documents/d/guest/finance-act-2026-pdf-1)
- [R • Income-tax Rules, 2026 including notified forms](https://www.incometaxindia.gov.in/documents/81799/11848482/En-Notified-IT-Rules-2026-20-03-2026.pdf/a332bf2a-da14-8b94-dde2-5a2ea1428318?t=1773990110473)
- The [source register](TAX_RULE_SOURCES.md) links the historical rate tables and guidance. See [limitations](LIMITATIONS.md) for unsupported evidence and statutory exceptions.
