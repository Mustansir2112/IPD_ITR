# Interview guide

Use the [execution walkthrough](../../ARCHITECTURE_AND_WORKFLOW.md) alongside these questions. Start answers with a concrete input or failure and point to the code or test that establishes the behavior.

### Product and architecture

1. **What problem does the project solve?** A taxpayer can compare the old and new regimes using facts spread across salary, credit and business documents. The output identifies a balance after credits and gives the user a draft to review.
2. **What is agentic here?** Discovery chooses follow-up questions from prior answers. Classification and extraction interpret documents. The graph constrains which stages can run, how long discovery can continue and where a human must act.
3. **Walk me from upload to result.** FastAPI stages PDFs and creates a checkpoint. LangGraph ingests, classifies and extracts them, obtains corrections, builds the income and deduction profile, reconciles credits, computes both regimes, asks for a choice, validates and renders artifacts.
4. **Which component owns each decision?** The graph owns legal workflow transitions, the Python engine computes liability and the user elects the business basis and regime. The browser displays the server state and submits answers.
5. **Why one service?** Checkpoint, scheduler and local file access stay simple enough for a student laptop. A multi-user system would need durable ownership and resource limits before more workers could be added safely.
6. **What does offline mode actually exercise?** The upload route, native PDF ingestion, LangGraph, interrupts, Python tax engine and report writers all run. Known synthetic inputs supply extraction and interview fixtures. Arbitrary uploads cannot opt into fixture answers.

### Documents and models

7. **How do scanned PDFs differ from native PDFs?** Native PDFs can expose a text layer. The live fallback rasterizes pages and invokes EasyOCR. Partial text layers in mixed documents still need page-by-page quality evaluation.
8. **How are labels routed to parsers?** The document routing table maps known labels to templates and state channels. Combined Form 16 can populate Parts A and B. An unknown document or duplicate destination can block the result.
9. **Why use structured output?** A template ties a field such as gross_salary to a source record. Parsing a dictionary lets later stages address it by field and type. Valid JSON alone cannot establish that the extracted value is true.
10. **What is the confidence signal?** The extraction path checks field completeness and flags uncertain fields. The score indicates a need for review. It is not a calibrated probability of factual correctness.
11. **Why use both local and cloud inference?** Local extraction and classification can work close to documents. Configured cloud models handle language tasks such as discovery. Live prompts may include financial context, so deployment and user disclosure matter.
12. **How are transient model failures handled?** agents/models.py applies bounded retries to rate limits and honors a capped provider delay. Other errors reach the calling stage directly. Optional explanatory text and required extraction have different failure consequences.
13. **How could a document influence a prompt?** Its text enters classification or extraction as data. Bounded templates and deterministic validation constrain the result. A fabricated but plausible value can survive those checks, so source confirmation and provider-side minimization remain important.
14. **Can a model change the final amount?** An accepted extraction can change a numeric input. Python computes the result from those inputs. Python also checks the exported tax components, credits and final balance before making files available.

### State, transport and concurrency

15. **Why LangGraph?** Business and salary paths branch, discovery repeats and several steps pause for a human. Checkpointed nodes make those transitions inspectable and resumable.
16. **What crosses a checkpoint?** Source paths, parsed records, deductions, business elections, the current question, computed regimes and validation metadata. Their sensitivity persists after the upload ends.
17. **What happens after a browser refresh?** The route still contains the session ID. A new EventSource receives the current checkpoint snapshot and pending interrupt ID. Development sessions survive browser refresh while the backend remains up.
18. **Which collection accumulates automatically?** Messages uses a reducer. Audit entries are carried as replacement lists. Assuming every list merges would create incorrect replay behavior.
19. **Why use SSE?** Updates flow from server to browser. Each decision already has an ordinary HTTP POST with a status code. A bidirectional socket would add another command protocol and reconnect behavior.
20. **What prevents a double-click from counting twice?** A session lock covers the current-interrupt check and scheduling. An active task rejects a second claimant. The graph receives a command keyed by interrupt ID. The regression sends two requests concurrently.
21. **Can two API workers share that lock?** Each worker has its own memory. A production design needs persistent compare-and-set claims and a durable worker queue before it can support multiple workers.
22. **Where does async Python help?** HTTP handlers can return while graph work proceeds and SSE can wait between snapshots. Scheduling a task in the process provides concurrency but loses the running task when the process exits.
23. **How does restart affect persistence?** Memory sessions disappear. The SQLite saver can reopen a saved checkpoint. Automatic rescheduling of every interrupted background run is a separate recovery requirement.
24. **How do users distinguish a failed session?** Failed execution yields a terminal error snapshot. A validation block yields a list of issues and withholds downloads. An unknown session returns 404 and the UI offers a new session.

### Financial decisions

25. **How would you verify the salary demo on paper?** ₹15 lakh less ₹75,000 gives ₹14.25 lakh under the new regime. Tax across the applicable slabs totals ₹1,25,000. Cess adds ₹5,000. With ₹1,10,000 TDS the balance is ₹20,000.
26. **Why fix the assessment year?** Slabs, rebates, capital-gain rates and forms change. The source tree had advanced to a different year while the requested use case remained FY 2024–25. The restoration covers rules, samples and test expectations.
27. **Why compare liability before credits?** Credits settle tax already paid. Applying the same credits to both sides lets the taxpayer see the separately disclosed payable or refund after selecting a regime.
28. **Why distinguish absent TDS from zero?** An explicit zero on Form 26AS is a known source value. A missing field may require using a Form 16 value with reduced confidence. Replacing both with zero can distort the balance.
29. **What changes on 23 July 2024?** Covered 111A and 112A equity gains span different rates in the financial year. The engine takes period-specific amounts. Assumed transfer periods trigger a blocking check in the draft workflow.
30. **What changed about business income?** An eligible business has a scheme and an explicit election. Declining uses supported actual profit. Missing actual profit blocks the draft even if a salary document is present.
31. **Why collect the method before comparing regimes?** The method determines business income. The demo trader’s figures yield ₹4.40 lakh under 44AD and ₹18 lakh from books. A regime comparison using the wrong basis is misleading.
32. **Why calculate after discovery?** New deduction and credit facts can change both the amount and the recommendation. Both branches now pass through profile construction and reconciliation before the shared computation.
33. **How do corrections avoid stale tax?** The graph pauses on source fields before deriving taxpayer identity or computing either regime. Resuming replaces the source value and downstream nodes consume it. A later edit of an already completed return would need a new session.
34. **Where does monetary rounding occur?** Parsing preserves rupee fractions for intermediate amounts. The engine applies the statutory tens boundaries to total income and the final balance. This does not eliminate all binary floating-point precision concerns.
35. **Can the app decide a person is legally eligible for ITR-4?** It can suggest a candidate using supported income, business basis and capital-gain facts. Complete residency, excluded holdings, losses and election-history checks require more information.
36. **Can I upload the JSON to the filing portal?** The file uses an application-defined computation envelope. Official schemas require form-specific metadata, schedules and verification. The app labels its files as drafts.

### Design and frontend

37. **Show an example of single responsibility.** api/uploads.py validates and stages files. api/answers.py checks an answer against the pending question. The route can coordinate work without duplicating either policy.
38. **Where does open/closed design help?** A known classifier label can be connected to a template through the extraction registry. A new kind of taxable income still requires a domain change and an independently checked test.
39. **How do you judge provider substitutability?** Compare input/output contracts and error semantics. The fixture extractor returns the expected source fields for an allowlisted sample. It cannot establish recognition accuracy for novel documents.
40. **How does the domain stay independent?** The computation functions take amounts and eligibility facts. A test can call them without PDF parsing, FastAPI, a graph runtime or provider credentials.
41. **Which design pattern earns its place?** The checkpointed state machine makes pauses and conditional edges explicit. Provider construction and PDF readers act as adapters where a third-party contract needs translation.
42. **What is Zustand responsible for?** It shares the current session view across React routes. The checkpoint remains authoritative for whether an interrupt is pending. The client does currency formatting and renders server-calculated amounts.
43. **How does the UI prevent accidental regime choice?** The decision opens with neither option selected. The user selects an option and then confirms. The server validates the chosen value against the pending interrupt.

### Verification, privacy and next steps

44. **How did a green baseline still contain a tax defect?** Many expected values had moved with the implementation to the next financial year. Rechecking the required year against department tables exposed a specification error that those tests could never detect.
45. **What is the strongest integration check?** A real PDF batch travels through HTTP, a checkpointed graph and human answers. The test compares the selected result with independently specified liability, the downloaded JSON and text extracted from the generated PDF.
46. **What would coverage miss?** A branch can execute with an unrealistic fixture. Coverage cannot establish OCR accuracy, lawful eligibility or agreement with an official filing utility. Those require evidence beyond execution.
47. **What is the security boundary?** The server is intended for a single local user. Random session IDs give access to sensitive results. Shared hosting needs authenticated ownership, encrypted storage, retention and request limits.
48. **What would you improve next and how would you test it?** Add independent, anonymized reference cases for unsupported income heads and elections. Compare with the official utility, then run the same case through live extraction, correction, both regimes and exports. Keep unsupported cases visibly blocked until the comparison passes.
