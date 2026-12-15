"""Runs the judge-facing scenarios and prints a verdict table.

    python -m scripts.demo_scenarios              # both tracks
    python -m scripts.demo_scenarios salaried     # one track

Pure computation -- no network, no Ollama, no API keys -- so it runs in under a
second in front of a panel and cannot fail for reasons that have nothing to do
with the tax engine. The live document pipeline is what the web UI demonstrates.

Every EXPECTED figure here is the hand computation from tests/scenarios/. This
script and those tests assert the same numbers, so neither can drift alone.
"""

import sys
from typing import cast

from graph.nodes.business.nb04_compute_business_tax import compute_business_tax
from graph.nodes.n09_compute_taxes import compute_taxes
from graph.state import ITRState, make_initial_state

GREEN, RED, DIM, BOLD, OFF = "\033[32m", "\033[31m", "\033[2m", "\033[1m", "\033[0m"


def rupees(amount: float) -> str:
    return f"{amount:,.0f}"


def salaried(**overrides) -> ITRState:
    state = make_initial_state("demo", [], "FY2024-25")
    state["form26as"] = {"total_tds_salary": 0}
    state["deduction_profile"] = {}
    state.update(overrides)
    return cast(ITRState, state)


def business(**overrides) -> ITRState:
    state = salaried(taxpayer_type="business")
    state.update(overrides)
    return cast(ITRState, state)


# (title, what it proves, state, which regime to report, expected figures)
SALARIED = [
    (
        "Priya Sharma -- metro renter, old regime wins",
        "HRA exemption, both regimes computed, cheaper one identified",
        salaried(
            form16_partb={"gross_salary": 15_00_000, "basic_salary": 7_50_000,
                          "hra_received": 3_00_000, "professional_tax": 2_400},
            form26as={"total_tds_salary": 1_10_000},
            deduction_profile={"total_80c": 1_50_000, "health_insurance_self": 25_000,
                               "nps_additional": 50_000, "home_loan_interest": 2_00_000,
                               "rent_paid_monthly": 30_000, "rent_city_type": "metro"},
        ),
        "old",
        {"HRA exempt": 2_85_000, "Taxable (old)": 7_37_600,
         "Tax (old)": 62_421, "Tax (new)": 1_30_000, "Refund": 47_580},
    ),
    (
        "Arun Menon -- over-deducted, owed a refund",
        "Section 87A rebate cancels the bill; TDS comes back",
        salaried(
            form16_partb={"gross_salary": 9_00_000, "basic_salary": 4_50_000,
                          "hra_received": 1_80_000, "professional_tax": 2_400},
            form26as={"total_tds_salary": 62_000},
            deduction_profile={"total_80c": 1_50_000, "health_insurance_self": 25_000,
                               "rent_paid_monthly": 20_000, "rent_city_type": "metro"},
        ),
        "old",
        {"Taxable (old)": 4_92_600, "Tax (old)": 0, "Refund": 62_000},
    ),
    (
        "High earner -- surcharge territory",
        "10% surcharge above 50 lakh, then 4% cess on the total",
        salaried(
            form16_partb={"gross_salary": 85_00_000},
            form26as={"total_tds_salary": 0},
        ),
        "new",
        # 85,00,000 less the 75,000 standard deduction = 84,25,000 taxable.
        # FY 2024-25 bands give 22,17,500; surcharge at 10% is 2,21,750;
        # 4% cess on 24,39,250 is 97,570.
        {"Surcharge": 2_21_750, "Tax (new)": 25_36_820},
    ),
]

BUSINESS = [
    (
        "Sri Venkateshwara Traders -- Section 44AD",
        "6% on digital receipts, 8% on cash; ITR-4; nil tax after 87A",
        business(gross_receipts=72_00_000, digital_receipts=68_00_000,
                 cash_receipts=4_00_000, presumptive_eligible=True, presumptive_opt_in=True,
                 presumptive_income=4_40_000),
        "new",
        {"Presumptive income": 4_40_000, "Tax": 0},
    ),
    (
        "Same trader declaring actual profit instead",
        "What opting out of the presumptive scheme costs",
        business(gross_receipts=72_00_000, presumptive_eligible=False,
                 net_profit=18_00_000),
        "new",
        {"Business income": 18_00_000, "Tax": 2_39_200},
    ),
    (
        "Dr Anitha Rao -- Section 44ADA professional",
        "50% of receipts, not the 6-8% a trader would declare",
        business(taxpayer_type="professional", business_type="medical",
                 gross_receipts=40_00_000, presumptive_eligible=True, presumptive_opt_in=True,
                 presumptive_income=20_00_000),
        "old",
        {"Presumptive income": 20_00_000, "Tax": 4_29_000},
    ),
    (
        "Loss-making business",
        "Nil income, no invented profit, and loss carry-forward requires separate review",
        business(gross_receipts=40_00_000, presumptive_eligible=False,
                 net_profit=-5_00_000),
        "old",
        {"Business income": 0, "Tax": 0},
    ),
    (
        "Consultant with salary and a practice",
        "Both incomes counted; standard deduction only on the salary half",
        business(taxpayer_type="mixed", business_type="technical_consultancy",
                 gross_receipts=12_00_000, presumptive_eligible=True, presumptive_opt_in=True,
                 presumptive_income=6_00_000,
                 form16_partb={"gross_salary": 8_00_000}),
        "new",
        {"Total income": 13_25_000},
    ),
]


def actual_figures(state: ITRState, is_business: bool, regime: str) -> dict:
    result = compute_business_tax(state) if is_business else compute_taxes(state)
    old, new = result["old_regime"], result["new_regime"]
    chosen = new if regime == "new" else old
    blocking = [f for f in result["validation_flags"] if f["severity"] == "error"]
    return {
        "HRA exempt": old.get("hra_exemption", 0),
        "Taxable (old)": old["taxable_income"],
        "Tax (old)": round(old["total_tax_liability"]),
        "Tax (new)": round(new["total_tax_liability"]),
        "Tax": round(chosen["total_tax_liability"]),
        "Payable": round(max(0.0, chosen["net_payable_or_refund"])),
        "Refund": round(abs(min(0.0, chosen["net_payable_or_refund"]))),
        "Surcharge": round(chosen["surcharge"]),
        "Presumptive income": chosen["gross_total_income"],
        "Business income": chosen["gross_total_income"],
        "Total income": chosen["gross_total_income"],
        "_form": result.get("itr_form_type") or "-",
        "_blocked": bool(blocking),
    }


def run(title: str, cases: list, is_business: bool) -> tuple[int, int]:
    print(f"\n{BOLD}{title}{OFF}")
    print("=" * 78)
    passed = failed = 0

    for name, proves, state, regime, expected in cases:
        actual = actual_figures(state, is_business, regime)
        print(f"\n  {BOLD}{name}{OFF}")
        print(f"  {DIM}{proves}{OFF}")
        if actual["_form"] != "-":
            print(f"  {DIM}form: {actual['_form']}   "
                  f"validation passed: {'no' if actual['_blocked'] else 'yes'}{OFF}")

        for label, want in expected.items():
            got = actual[label]
            # Rounded to the rupee: the engine carries paise, the hand
            # computation in the test file does not.
            ok = abs(got - want) <= 1
            mark = f"{GREEN}PASS{OFF}" if ok else f"{RED}FAIL{OFF}"
            print(f"      {mark}  {label:<22} expected {rupees(want):>12}"
                  f"   got {rupees(got):>12}")
            passed, failed = (passed + 1, failed) if ok else (passed, failed + 1)

    return passed, failed


def main() -> int:
    which = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    total_pass = total_fail = 0

    print(f"\n{BOLD}ITR Agent -- scenario verification, FY 2024-25 / AY 2025-26{OFF}")
    print(f"{DIM}Expected figures are documented in tests/scenarios.{OFF}")

    if which in ("all", "salaried"):
        p, f = run("SALARIED TRACK", SALARIED, is_business=False)
        total_pass, total_fail = total_pass + p, total_fail + f
    if which in ("all", "business"):
        p, f = run("BUSINESS TRACK", BUSINESS, is_business=True)
        total_pass, total_fail = total_pass + p, total_fail + f

    print("\n" + "=" * 78)
    colour = GREEN if total_fail == 0 else RED
    print(f"{colour}{BOLD}{total_pass} checks passed, {total_fail} failed{OFF}\n")
    return 1 if total_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
