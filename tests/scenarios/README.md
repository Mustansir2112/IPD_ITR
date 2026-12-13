# Test Scenarios — ITR Agent

FY 2025-26 / AY 2026-27. Every expected figure below was computed by hand from
the Income-tax Act before being asserted, so a failure means the engine
disagrees with the statute — not with a previous run of itself.

## Running them

```bash
pytest tests/scenarios/ -v              # both tracks, with names
pytest tests/scenarios/test_salaried.py -v
pytest tests/scenarios/test_business.py -v

python scripts/demo_scenarios.py        # verdict table, ~1 second, no network
python scripts/demo_scenarios.py business
```

`demo_scenarios.py` is pure computation — no Ollama, no API keys — so it cannot
fail in front of a panel for reasons unrelated to the tax engine. The live
document pipeline is what the web UI demonstrates.

## What Finance Act 2025 changed

The new regime was rebuilt for FY 2025-26, and it is now generous enough to
flip several comparisons that the old rules decided the other way:

| | FY 2024-25 | FY 2025-26 |
|---|---|---|
| New regime bands | 6 | **7** (a 25% band was inserted) |
| Basic exemption (new) | 3,00,000 | **4,00,000** |
| 87A rebate (new) | 25,000 up to 7,00,000 | **60,000 up to 12,00,000** |
| Marginal relief band | 7,00,000 – ~7,27,800 | **12,00,000 – ~12,70,600** |

Unchanged: old regime slabs and its 12,500/5,00,000 rebate, both standard
deductions (50,000 / 75,000), all surcharge rates, 44AD/44ADA, capital gains
rates and the 1,25,000 threshold.

Because FY 2025-26 lies wholly after the 23 July 2024 changeover, capital
gains carry **one** rate set all year: 20% on 111A short-term, 12.5% on 112A
long-term above the threshold, 12.5% on other long-term gains.

---

## Salaried track

### 1. Priya Sharma — metro renter, old regime wins
*Form 16 (Parts A & B) + Form 26AS. Rent ₹30,000/month in Mumbai, NPS, home loan.*

| | |
|---|---|
| Gross salary | 15,00,000 |
| HRA exempt u/s 10(13A) — least of 3,00,000 / **2,85,000** / 3,75,000 | 2,85,000 |
| Standard deduction u/s 16(ia) | 50,000 |
| Professional tax u/s 16(iii) | 2,400 |
| Gross total income | 11,62,600 |
| Less 80C 1,50,000 + 80D 25,000 + 80CCD(1B) 50,000 + 24(b) 2,00,000 | 4,25,000 |
| **Taxable (old)** | **7,37,600** |
| Tax (old) incl. cess | 62,420.80 |
| **Taxable (new)** — only the 75,000 standard deduction | **14,25,000** |
| Tax (new) incl. cess | 97,500 |
| TDS per Form 26AS | 1,10,000 |
| **Recommendation** | **Old regime — saves ₹35,079.20** |
| Refund due | 47,579.20 |
| Form | ITR-1 |

**Proves:** the three-condition HRA rule, both regimes computed in full, the
cheaper one identified. Under FY 2024-25 rules the *new* regime won this
comparison — it now takes a full deduction set at this income for the old one
to come back ahead, which is exactly the reversal the product exists to catch.

### 2. Arun Menon — over-deducted, owed a refund
*Employer ignored 80C, 80D and rent when deducting TDS.*

| | |
|---|---|
| Gross total income after HRA, standard deduction, professional tax | 6,67,600 |
| Less 80C 1,50,000 + 80D 25,000 | 1,75,000 |
| **Taxable (old)** | **4,92,600** → 87A wipes it |
| **Taxable (new)** | **8,25,000** → under the 12L ceiling, also nil |
| TDS already deducted | 62,000 |
| **Refund due** | **62,000** |

**Proves:** 87A is a cliff, not a taper, and a refund is produced rather than
only a liability. Note the regime choice no longer changes this outcome — the
widened new-regime rebate now covers this taxpayer too.

### 3. Senior citizen with capital gains

| | |
|---|---|
| Salary 6,00,000 less 50,000 standard deduction | 5,50,000 |
| Plus savings 12,000 + deposit interest 60,000 | 6,22,000 |
| Less 80TTB (senior — covers deposits too, cap 50,000) | 50,000 |
| **Taxable (old)** | **5,72,000** |
| Slab tax — basic exemption is 3,00,000 at age 60-79 | 24,400 |
| Equity LTCG 2,00,000 → 12.5% above the 1,25,000 threshold | 9,375 |
| Equity STCG 1,00,000 → 20% | 20,000 |
| Total (old) incl. cess | 55,926 |

**Proves:** age-based exemption, 80TTB vs 80TTA, interest taxed as income *and*
deducted, and capital gains charged outside the slabs at their own rates.

---

## Business track

### 1. Sri Venkateshwara Traders — Section 44AD
*Profit and loss account + bank statement.*

| | |
|---|---|
| Turnover | 72,00,000 |
| — through banking / digital | 68,00,000 |
| — in cash | 4,00,000 |
| Actual net profit per the books | 18,00,000 |
| Cash is 5.56% of turnover → **over 5%**, so the 2 crore ceiling applies (not 3 crore) | eligible |
| Presumptive income = 6% of digital + 8% of cash | **4,40,000** |
| Tax — under the 12,00,000 rebate ceiling | **0** |
| Form | ITR-4 |

**Same trader declaring actual profit instead:** income 18,00,000, tax
**₹1,66,400** under the new regime. That gap is what the opt-in question asks
about.

**Proves:** the cash-proportion rule selects the ceiling, the split 6%/8% rate,
and that presumptive taxation is a genuine choice with a quantified cost.

### 2. Dr Anitha Rao — Section 44ADA professional

| | |
|---|---|
| Gross receipts | 40,00,000 |
| Presumptive income — 50%, not the 6-8% a trader declares | 20,00,000 |
| Tax (old) = 12,500 + 1,00,000 + 30% of 10,00,000, + cess | 4,29,000 |

**Proves:** a specified profession routes to 44ADA. Getting this wrong
understates income roughly sixfold.

### 3. Loss-making business

| | |
|---|---|
| Turnover | 40,00,000 |
| Declared loss | (5,00,000) |
| Business income | 0 |
| Tax | 0 |
| **Return is filable** | **yes** — that is how the loss carries forward |

**Proves:** a loss is not re-estimated into 8% of turnover (which would tax
₹3,20,000 of invented income), and a nil return is explained rather than
blocked.

### 4. Consultant with salary and a practice

| | |
|---|---|
| 44ADA presumptive income | 6,00,000 |
| Salary 8,00,000 less 75,000 standard deduction | 7,25,000 |
| **Total income (new)** | **13,25,000** |

**Proves:** both incomes counted once each; the standard deduction touches only
the salary half; a bank estimate is not double-counted as salary.

### 5. Turnover above the ITR-4 ceiling

| | |
|---|---|
| Net profit | 60,00,000 |
| Form — ITR-4 is capped at 50,00,000 of total income | ITR-3 |
| Surcharge at 10% on 16,12,500 of tax | 1,61,250 |
| Total liability (old) | 18,44,700 |

**Proves:** form selection responds to income, and surcharge applies above
₹50 lakh.

---

## Sample documents

`scripts/make_sample_documents.py` writes four PDFs into
`frontend/public/samples/`. These are what the **Try an example** buttons on the
landing page upload, so what the panel sees on screen is the same case this
directory proves. They are real text PDFs, so extraction does not depend on OCR
being warm.
