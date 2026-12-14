# Live browser verification with high-value PDFs

14 December 2026 · Windows · Chrome 159 · FY 2024–25 · AY 2025–26

[Download the test pack](../../output/pdf/ITR-high-value-tests.zip) · [Open the one-page expected results](../../output/pdf/expected-results.pdf) · [Screenshots, CSV and network events](../../output/browser/ITR-browser-evidence.zip)

Each row is a separate **live** session. Extract the ZIP first. Upload only the named files from its PDFs folder. The built-in demo accepts a separate set of known documents. To regenerate this pack from the repository root, run `.\.venv\Scripts\python.exe scripts\make_stress_documents.py`.

## How to reproduce the checks

Use a resident aged 38, with no additional income, rent, investments, insurance, loans, interest or deductions beyond the documents and the explicit donation in case 05. End the interview after giving these facts. Choose the **new regime** except in 05. The age and status are scenario assumptions. No real taxpayer documents or filings were involved.

All amounts are in rupees. The liability column uses whole rupees as displayed. The last column shows the rounded balance after credits. ITR numbers are the app’s candidate forms. File names omit the .pdf suffix.

| Case | Input files | Choice or check | ITR | Liability | Final result |
|---|---|---|---|---:|---:|
| 01 | salary-5085 + credits-matched | Check marginal relief and all three credits | 2 | 12,48,000 | Refund 4,52,000 |
| 02 | salary-5085 + credits-short | Form 26AS is short by 2,00,000 | — | Blocked | No downloads |
| 03 | salary-nil | TDS equals liability | 2 | 12,48,000 | Nil |
| 04 | salary-review | Supply missing TDS of 14,15,000, override to new | 2 | 14,00,142 | Refund 14,860 |
| 05 | salary-5085 | Report a 4,00,000 non-cash donation, confirm D, override to old | 1 | 12,65,971 | Refund 1,49,030 |
| 06 | salary-5085 + equity-split | Check both transfer periods | 2 | 19,19,632 | Pay 5,04,630 |
| 07 | trader-limit | Accept 44AD | 4 | 2,48,560 | Pay 2,48,560 |
| 08 | trader-limit | Decline 44AD and declare actual profit | 3 | 30,87,760 | Pay 30,87,760 |
| 09 | trader-over | Verify no 44AD offer | 3 | 30,87,760 | Pay 30,87,760 |
| 10 | profession-limit | Accept 44ADA | 4 | 8,47,600 | Pay 8,47,600 |
| 11 | profession-limit | Decline 44ADA and use actual profit | 3 | 11,67,400 | Pay 11,67,400 |
| 12 | profession-limit + salary-5085 + credits-matched | Accept 44ADA alongside salary | 3 | 26,51,792 | Pay 9,51,790 |

## Why these figures are useful

- **Credits and relief.** In 01 the salary of 50,85,000 becomes 50,10,000 after the standard deduction. Tax before surcharge is 11,93,000. The initial surcharge of 1,19,300 falls to 7,000 after 1,12,300 of marginal relief. Cess adds 48,000. Salary TDS of 14,15,000 plus 2,50,000 advance tax and 35,000 self-assessment tax produces a 4,52,000 refund. In 04 the applicable relief leaves a liability of 14,00,141.60. [Department tax rates and relief](https://wm.incometaxindia.gov.in/w/tax-rates-and-computation)
- **Donation review.** In 05 the synthetic payment falls below the qualifying limit. The old comparison includes a 2,00,000 deduction alongside 1,50,000 under 80C. The new comparison excludes the donation. Explicitly choosing old checks that the selected comparison governs the downloads. [Section 80G](https://www.incometaxindia.gov.in/w/section-80g-53)
- **Dated gains.** In 06 the short-term gains of 8,00,000 and 12,00,000 give 1,20,000 and 2,40,000 tax. The long-term gain of 11,25,000 gives 1,25,000 tax. Total income is 81,35,000 including the entire gain. The 1,25,000 threshold affects the special-rate tax base. [Section 112A](https://wm.incometaxindia.gov.in/w/section-112a-60) and [CBDT capital gains FAQ](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2036604)
- **Cash boundary.** In 07 the trader has 2,85,00,000 digital and 15,00,000 cash receipts. Applying 6% and 8% respectively gives 18,30,000. In 09 a single rupee moves from digital to cash, keeping turnover and profit unchanged. The app offers no presumptive choice. In 10 and 12 the professional estimate is half of 75,00,000. [ITR-4 FAQ](https://www.incometax.gov.in/iec/foportal/help/e-filing-itr4-form-sugam-faq)

## Findings and tests

Chrome DevTools Protocol connected to the local browser on port 9222. Each case used an isolated browser context at 1440 × 1000, with a file upload, interview and on-screen decisions. Network and runtime events, interrupt data, results responses, screenshots and browser downloads were captured. This used the running app at localhost:5173 and the live backend on port 8000. No provider responses were stubbed for these cases.

- A reference to software in the footer initially sent the trader down the professional track. The classifier now checks the explicitly declared business activity first. Rerunning the identical trader PDF restored the 44AD decision.
- Model-generated warnings contradicted the tax arithmetic. The export validator now reconciles tax components, credits and the rounded balance directly. A genuine credit mismatch still blocks both files.
- The first gains run understated reported total income by 1,25,000. The corrected comparison, results, JSON and summary include the full gain. Tax stayed at 19,19,632 in this case.
- The generated explanation for cases 01 and 12 initially mentioned only TDS. A calculation-based paragraph and the payment table now account for advance and self-assessment payments. The PDF also names a zero balance explicitly.
- The shortfall initially appeared three times and predicted a payable outcome even for a smaller refund. The final warning gives the source amounts and shortfall once. Both download endpoints returned HTTP 409 on the blocked session.

For successful cases the checks compared the form, regime, overall tax, credits and balance with the expected values and matched each downloaded JSON to the results payload. The PDF summary was read back independently. The browser presented the expected balances. Uploads without 26AS can still show a legitimate warning about unverified TDS.

The verification covered 12 live outcomes, with 11 pairs of JSON and PDF downloads and one deliberately blocked case. The evidence archive includes screenshots captured at different stages of the run. Some earlier captures show duplicate missing-26AS warnings. The CSV uses negative numbers for refunds. The blocked figures come from the internal comparison. The two HTTP 409 statuses were checked directly after Chrome showed no download controls.

The backend suite passed 286 tests with 83% statement coverage across api, agents, demo, graph, ocr, storage and tax. Ruff F/E9, Pyrefly (one suppression), frontend lint, type checking and the production build passed. The separate desktop and mobile Chrome demo suite passed 12 checks. Live document extraction now reads the first complete JSON object from a streamed response when NuExtract emits plain JSON. Preambles still use the complete response. This avoids waiting for duplicate output.

## Scope

These are synthetic, selectable-text summaries with one taxpayer and one assessment year. This run does not establish accuracy for scanned documents, arbitrary layouts, multiple employers, all investment types or every provider failure. Model output and latency vary. The totals are application draft checks. Filing eligibility, additional interest and fees and official filing-utility validation remain outside this test. See the [supported rules](../tax/SUPPORTED_RULES.md).
