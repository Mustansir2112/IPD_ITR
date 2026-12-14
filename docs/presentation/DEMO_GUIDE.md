# Presenting ITR Agent

## Before the audience arrives

1. Complete the installation while online. Open two terminals in the repository root. In the first, set `$env:APP_MODE = "demo"` and start `.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000`. In the second, run `npm.cmd --prefix frontend run dev`.
2. Open localhost:5173. Check the **Offline demonstration** indicator. Keep the browser at ordinary zoom. Use bundled synthetic PDFs. Live mode sends selected input to configured providers.
3. Open the salary PDF locally so the audience can see the input. Open the workflow diagram and the test report in separate tabs. Rehearse each case in a new session.
4. For the short presentation choose the salaried example. For the extended version add the business decision and extraction review. [Installation, modes and diagnostics](../SETUP.md)

## 60-second introduction

“An employee can have a Form 16, a separate tax-credit statement and deductions their employer never saw. This project turns those sources into a reviewable comparison for FY 2024–25. I’ll upload synthetic documents, answer a deduction question and choose a regime. LangGraph checkpoints the interview so I can refresh while a question is pending. In this demonstration the document extraction and interview responses are controlled locally. The same graph, Python tax rules, human decisions and report writers execute. I’ll check one number by hand, then download the calculation. A filer still needs to confirm eligibility and use the official utility.”

## Three-minute interview

| Time | Action and point to make |
|---|---|
| 0:00–0:35 | Select **Salaried example**, then **Start preparing return**. Show ₹15 lakh gross on the sample. |
| 0:35–1:15 | At discovery, refresh. The same question reappears from the checkpoint. Enter 10000 for annual qualifying education-loan interest. That input affects the old regime. |
| 1:15–2:05 | Read both liabilities. Choose the new regime and confirm it. At ₹14.25 lakh taxable income, the slab tax is ₹1,25,000. Cess adds ₹5,000. |
| 2:05–3:00 | Compare ₹1,30,000 liability with ₹1,10,000 TDS. Show ₹20,000 payable and download the computation draft. Open the PDF and locate the same liability. |

## Eight-minute college presentation

| Time | Action |
|---|---|
| 0:00–1:00 | Give the introduction and show a source PDF. |
| 1:00–3:00 | Complete the salaried case. Point out the explicit choice and the difference between liability and the balance after credits. |
| 3:00–4:45 | Start **Business example**. Opt into 44AD. The ₹68 lakh qualifying digital and ₹4 lakh cash components produce ₹4.40 lakh presumed income. Confirm the new regime and show nil tax. If asked about declining, the same books contain ₹18 lakh actual net profit and the new-regime liability becomes ₹2,39,200. |
| 4:45–6:15 | Start **Extraction review**. Show the uncertain salary field and its source. Read ₹15 lakh from the synthetic reference, enter 1500000, answer discovery and confirm the new regime. Explain why moving this pause before calculation keeps the regime choice current. |
| 6:15–7:15 | Open the graph diagram. Trace both branches to reconciliation and computation. Point to the test that submits the same interrupt twice. |
| 7:15–8:00 | Open a draft. Explain the official schema comparison, the local security boundary, and why the pure computation engine can be tested offline. |

## Technical demonstration

Use `tests/test_session_workflow.py::test_demo_outputs` to show the HTTP start, wait, resume, results and downloads sequence in code. Trace the checkpoint through `review_extraction`, `n08_reconcile_tds`, `compute_comparison`, `n11_human_decision`, `n13_validate` and `n14_generate_outputs`. The integration test submits a stale ID and then two simultaneous valid answers. One valid request succeeds. The other receives 409. The selected liability is checked against the JSON and the text inside the generated PDF. [Code walkthrough and sequence diagram](../../ARCHITECTURE_AND_WORKFLOW.md)

For an explicit what-if, enter 1000000 in the extraction review and disclose that you are testing an alternative to the printed ₹15 lakh. New-regime taxable income becomes ₹9.25 lakh, slab tax ₹42,500 and liability ₹44,200. The ₹1,10,000 TDS produces a ₹65,800 refund. Use separate sessions to compare the two answers.

For the professional path, upload professional_profit_loss.pdf from frontend/public/samples and elect 44ADA. The new-regime liability on ₹20 lakh presumptive income is ₹3,01,600. Adding salaried_form16.pdf gives a compatible mixed case with ₹7,46,200 liability. Combining the salaried sample with business_profit_loss.pdf deliberately mixes two synthetic identities and blocks downloads.

## Recovery and fallback

| Symptom | Presenter action |
|---|---|
| Offline indicator missing | Check the backend terminal's APP_MODE and restart the API. Reload the landing page. |
| Browser cannot reach the API | Open localhost:8000/health. Check the Vite proxy target and the ports of both processes. |
| Existing URL reports an expired session | Development checkpoints live in memory. Start a fresh sample after a backend restart. |
| Stale interrupt | Reload the session to see the pending server question. Submit the current answer once. |
| Live OCR/model unavailable | Switch to explicit demo mode and use the built-in samples. |
| Browser unavailable | Run `python -m scripts.demo_scenarios` in the activated environment. Present it as a calculation walkthrough. Show a previously generated synthetic draft and identify it as a prior run. |

Use a loopback server with one worker. The demo demonstrates selected resident-individual computations. Formal filing, identity authentication and full eligibility checks remain outside the verified workflow.
