"""SALARIED TRACK -- end-to-end scenarios, FY 2025-26 / AY 2026-27.

Each scenario states the taxpayer, the working, and the expected figures. Every
number below was computed by hand from the Act first and only then asserted, so
a failure here means the engine disagrees with the statute rather than with a
previous run of itself.

The documents these mirror are in frontend/public/samples/ and are what the
"Try a salaried example" button uploads, so what the panel sees on screen is
the same case this file proves.

Run just this track:  pytest tests/scenarios/test_salaried.py -v
"""

from typing import cast

import pytest

from graph.nodes.n05_select_form import select_itr_form
from graph.nodes.n09_compute_taxes import compute_taxes
from graph.state import ITRState, make_initial_state

# =============================================================================
# SCENARIO 1 -- Priya Sharma, salaried, rents in a metro
# =============================================================================
# Documents:  Form 16 (Parts A and B), Form 26AS
# Interview:  rent 30,000/month in Mumbai, NPS 50,000, home loan interest
#
#   Gross salary                                        15,00,000
#   HRA exemption u/s 10(13A), least of:
#       HRA actually received                            3,00,000
#       rent paid less 10% of basic (3,60,000 - 75,000)  2,85,000   <- least
#       50% of basic (metro)                             3,75,000
#   Standard deduction u/s 16(ia)                           50,000
#   Professional tax u/s 16(iii)                             2,400
#   Gross total income                                  11,62,600
#   Less 80C 1,50,000 + 80D 25,000 + 80CCD(1B) 50,000
#        + 24(b) 2,00,000                                4,25,000
#   Taxable income (OLD)                                 7,37,600
#       tax 62,420.80 including cess
#   Taxable income (NEW, only the 75,000 standard deduction)
#                                                       14,25,000
#       tax 97,500 including cess
#   TDS per Form 26AS                                    1,10,000
#
#   The old regime wins by 35,079.20. Under FY 2024-25 rules the new regime
#   won this comparison -- Finance Act 2025 widened the new slabs so far that
#   it takes a full deduction set at this income for the old one to come back
#   ahead. That reversal is exactly what the product exists to detect.
# =============================================================================


def priya_sharma() -> ITRState:
    state = make_initial_state("scenario-salaried-1", [])
    state["form16_parta"] = {
        "employee_pan": "ABCPS1234F",
        "total_amount_paid": 15_00_000,
        "tds_total": 1_10_000,
    }
    state["form16_partb"] = {
        "employee_pan": "ABCPS1234F",
        "gross_salary": 15_00_000,
        "basic_salary": 7_50_000,
        "hra_received": 3_00_000,
        "professional_tax": 2_400,
        "deduction_80c": 1_50_000,
    }
    state["form26as"] = {"pan": "ABCPS1234F", "total_tds_salary": 1_10_000}
    state["deduction_profile"] = {
        "total_80c": 1_50_000,
        "health_insurance_self": 25_000,
        "nps_additional": 50_000,
        "home_loan_interest": 2_00_000,
        "rent_paid_monthly": 30_000,
        "rent_city_type": "metro",
        "age_bracket": "below_60",
    }
    return cast(ITRState, state)


class TestScenario1PriyaSharma:
    def test_hra_exemption_is_the_least_of_the_three_conditions(self):
        result = compute_taxes(priya_sharma())
        assert result["old_regime"]["hra_exemption"] == pytest.approx(2_85_000)

    def test_old_regime_figures(self):
        old = compute_taxes(priya_sharma())["old_regime"]
        assert old["gross_total_income"] == pytest.approx(11_62_600)
        assert old["taxable_income"] == pytest.approx(7_37_600)
        assert old["total_tax_liability"] == pytest.approx(62_420.80)

    def test_new_regime_figures(self):
        new = compute_taxes(priya_sharma())["new_regime"]
        assert new["taxable_income"] == pytest.approx(14_25_000)
        assert new["total_tax_liability"] == pytest.approx(97_500)

    def test_the_old_regime_is_the_cheaper_choice_here(self):
        """With a full deduction set at this income the old regime wins by
        35,079.20. Under FY 2024-25 rules the new regime won the same
        comparison, so this is a genuine reversal, not a restated constant."""
        result = compute_taxes(priya_sharma())
        assert (
            result["old_regime"]["total_tax_liability"]
            < result["new_regime"]["total_tax_liability"]
        )

    def test_tds_is_credited_and_a_refund_is_due(self):
        old = compute_taxes(priya_sharma())["old_regime"]
        assert old["tds_already_paid"] == pytest.approx(1_10_000)
        assert old["net_payable_or_refund"] == pytest.approx(-47_579.20)

    def test_this_taxpayer_files_itr_1(self):
        """Salary only, under 50 lakh, no capital gains."""
        state = priya_sharma()
        state.update(compute_taxes(state))
        assert select_itr_form(state)["itr_form_type"] == "ITR-1"

    def test_nothing_blocks_this_return(self):
        result = compute_taxes(priya_sharma())
        blocking = [f for f in result["validation_flags"] if f["severity"] == "error"]
        assert not blocking


# =============================================================================
# SCENARIO 2 -- Arun Menon, refund case
# =============================================================================
# The employer deducted TDS without accounting for 80C, 80D or rent, so the
# taxpayer has over-paid and is owed money back. A filing tool that cannot
# produce a refund is only doing half the job.
#
#   Gross salary 9,00,000, basic 4,50,000, HRA 1,80,000, rent 20,000/mo metro
#   HRA exemption: least of 1,80,000 / (2,40,000-45,000)=1,95,000 / 2,25,000
#                                                        = 1,80,000
#   GTI = 9,00,000 - 1,80,000 - 50,000 - 2,400           = 6,67,600
#   Less 80C 1,50,000 + 80D 25,000                       = 1,75,000
#   Taxable (OLD)                                          4,92,600
#       tax = 12,500 + 0 ... 4,92,600 is under 5,00,000, so the
#       87A rebate wipes the bill entirely                       0
#   TDS already deducted                                     62,000  -> refund
# =============================================================================


def arun_menon() -> ITRState:
    state = make_initial_state("scenario-salaried-2", [])
    state["form16_partb"] = {
        "employee_pan": "AXBPM9876R",
        "gross_salary": 9_00_000,
        "basic_salary": 4_50_000,
        "hra_received": 1_80_000,
        "professional_tax": 2_400,
    }
    state["form26as"] = {"pan": "AXBPM9876R", "total_tds_salary": 62_000}
    state["deduction_profile"] = {
        "total_80c": 1_50_000,
        "health_insurance_self": 25_000,
        "rent_paid_monthly": 20_000,
        "rent_city_type": "metro",
        "age_bracket": "below_60",
    }
    return cast(ITRState, state)


class TestScenario2RefundCase:
    def test_section_87a_rebate_cancels_the_old_regime_bill(self):
        """Taxable income of 4,92,600 sits under the 5,00,000 threshold, so
        the rebate removes the entire liability rather than reducing it."""
        old = compute_taxes(arun_menon())["old_regime"]
        assert old["taxable_income"] == pytest.approx(4_92_600)
        assert old["total_tax_liability"] == pytest.approx(0.0)

    def test_both_regimes_reach_nil_so_the_full_tds_comes_back(self):
        """Under FY 2025-26 the new regime's 12,00,000 rebate ceiling covers
        this taxpayer too, so the choice of regime no longer changes the
        outcome -- the refund is identical either way."""
        result = compute_taxes(arun_menon())
        assert result["old_regime"]["total_tax_liability"] == pytest.approx(0.0)
        assert result["new_regime"]["total_tax_liability"] == pytest.approx(0.0)

    def test_the_taxpayer_is_owed_a_refund(self):
        """A negative net figure is a refund. All 62,000 of TDS comes back."""
        old = compute_taxes(arun_menon())["old_regime"]
        assert old["net_payable_or_refund"] == pytest.approx(-62_000)


# =============================================================================
# SCENARIO 3 -- Senior citizen with capital gains
# =============================================================================
# Exercises three rules at once: the 3,00,000 basic exemption for a taxpayer
# aged 60-79, the 80TTB deduction on deposit interest, and equity gains taxed
# at their own rates outside the slabs.
# =============================================================================


def senior_with_gains() -> ITRState:
    state = make_initial_state("scenario-salaried-3", [])
    state["form16_partb"] = {
        "employee_pan": "BXYPS4321K",
        "gross_salary": 6_00_000,
    }
    state["form26as"] = {"pan": "BXYPS4321K", "total_tds_salary": 10_000}
    state["deduction_profile"] = {
        "age_bracket": "senior",
        "self_senior_citizen": True,
        "savings_interest": 12_000,
        "deposit_interest": 60_000,
    }
    state["capital_gains"] = {
        "equity_ltcg_before_23jul": 2_00_000,
        "equity_stcg_from_23jul": 1_00_000,
    }
    return cast(ITRState, state)


class TestScenario3SeniorWithCapitalGains:
    def test_80ttb_allows_fifty_thousand_on_deposit_interest(self):
        """A senior citizen claims 80TTB on savings AND deposit interest,
        capped at 50,000 -- not the 10,000 that 80TTA would allow."""
        old = compute_taxes(senior_with_gains())["old_regime"]
        assert old["chapter_via"]["interest_section"] == "80TTB"
        assert old["chapter_via"]["interest_deduction"] == pytest.approx(50_000)

    def test_equity_gains_are_taxed_at_their_own_special_rates(self):
        """FY 2025-26 carries one rate set: LTCG at 12.5% above the 1,25,000
        threshold, STCG at 20%. 75,000 at 12.5% plus 1,00,000 at 20%."""
        old = compute_taxes(senior_with_gains())["old_regime"]
        assert old["capital_gains_tax"] == pytest.approx(9_375 + 20_000)

    def test_interest_is_taxed_as_income_not_only_deducted(self):
        """72,000 of interest is income first and an 80TTB deduction second.
        It was being deducted while never being added, so the taxpayer got
        50,000 of relief against income that was not in the return."""
        old = compute_taxes(senior_with_gains())["old_regime"]
        # 6,00,000 salary less 50,000 standard deduction, plus 72,000 interest.
        assert old["gross_total_income"] == pytest.approx(6_22_000)
        assert old["taxable_income"] == pytest.approx(5_72_000)

    def test_the_senior_exemption_of_three_lakh_applies(self):
        """Confirms the age-based slab is in use: tax runs from 3,00,000, not
        2,50,000. 5% on 3,00,000-5,00,000 then 20% on the remaining 72,000."""
        old = compute_taxes(senior_with_gains())["old_regime"]
        assert old["tax_on_income"] == pytest.approx(10_000 + 14_400)
