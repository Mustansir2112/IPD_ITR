"""BUSINESS TRACK -- end-to-end scenarios, FY 2025-26 / AY 2026-27.

Each scenario states the taxpayer, the working, and the expected figures. Every
number below was computed by hand from the Act first and only then asserted.

The documents these mirror are in frontend/public/samples/ and are what the
"Try a business example" button uploads.

Run just this track:  pytest tests/scenarios/test_business.py -v
"""

from typing import cast

import pytest

from graph.nodes.business.nb04_compute_business_tax import compute_business_tax
from graph.state import ITRState, make_initial_state
from tax.business import (
    check_44ad_eligibility,
    check_44ada_eligibility,
    compute_presumptive_income_44ad,
    compute_presumptive_income_44ada,
)


def business_state(**overrides) -> ITRState:
    state = make_initial_state("scenario-business", [])
    state["taxpayer_type"] = "business"
    state["deduction_profile"] = {}
    state["form26as"] = {"total_tds_salary": 0}
    state.update(overrides)
    return cast(ITRState, state)


# =============================================================================
# SCENARIO 1 -- Sri Venkateshwara Traders, Section 44AD presumptive
# =============================================================================
# Documents:  Profit and loss account, bank statement
#
#   Turnover                                             72,00,000
#       through banking / digital channels               68,00,000
#       in cash                                           4,00,000
#   Actual net profit per the books                      18,00,000
#
#   44AD eligibility: cash is 4,00,000 of 72,00,000 = 5.56%, which is MORE
#   than 5%, so the raised 3 crore ceiling does not apply and the 2 crore one
#   binds. 72 lakh is inside it, so the scheme is available.
#
#   Presumptive income = 6% of digital + 8% of cash
#                      = 4,08,000 + 32,000               = 4,40,000
#
#   Declaring 4,40,000 presumptively instead of the actual 18,00,000 is both
#   lawful and much cheaper -- this is the choice the product puts to the user.
# =============================================================================


class TestScenario1PresumptiveTrader:
    def test_the_cash_proportion_decides_which_ceiling_applies(self):
        """Above 5% cash the limit is 2 crore, not 3 crore. Applying the
        higher ceiling unconditionally would admit businesses that do not
        qualify."""
        # 4,00,000 of 72,00,000 is 5.56% cash -- over the line, so the 2 crore
        # ceiling applies. 72 lakh is still well inside it.
        assert check_44ad_eligibility(72_00_000, "trader", 4_00_000)["eligible"] is True
        # 2.5 crore with 8% cash: the 2 crore ceiling binds and bars it.
        assert check_44ad_eligibility(2_50_00_000, "trader", 20_00_000)["eligible"] is False
        # The same 2.5 crore with only 1.6% cash keeps the 3 crore ceiling.
        assert check_44ad_eligibility(2_50_00_000, "trader", 4_00_000)["eligible"] is True

    def test_presumptive_income_splits_by_how_money_was_received(self):
        """6% rewards digital receipts, 8% applies to cash."""
        assert compute_presumptive_income_44ad(68_00_000, 4_00_000) == pytest.approx(4_40_000)

    def test_presumptive_income_is_what_gets_taxed(self):
        result = compute_business_tax(business_state(
            gross_receipts=72_00_000, digital_receipts=68_00_000,
            cash_receipts=4_00_000, presumptive_eligible=True,
            presumptive_income=4_40_000,
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(4_40_000)
        assert result["itr_form_type"] == "ITR-4"

    def test_the_presumptive_return_pays_no_tax_at_all(self):
        """4,40,000 is under both 87A thresholds, so the rebate removes the
        whole bill under either regime."""
        result = compute_business_tax(business_state(
            gross_receipts=72_00_000, digital_receipts=68_00_000,
            cash_receipts=4_00_000, presumptive_eligible=True,
            presumptive_income=4_40_000,
        ))
        assert result["old_regime"]["total_tax_liability"] == pytest.approx(0.0)
        assert result["new_regime"]["total_tax_liability"] == pytest.approx(0.0)

    def test_declaring_actual_profit_instead_costs_real_money(self):
        """The same business declaring its true 18,00,000 pays 1,66,400 under
        the new regime. That gap is what the opt-in question is asking about.

        The profit had to rise for this scenario to keep working: at the old
        9,50,000 the new regime's 12,00,000 rebate ceiling now covers it
        entirely, so opting out would have cost nothing and the question would
        have had no answer worth giving."""
        result = compute_business_tax(business_state(
            gross_receipts=72_00_000, presumptive_eligible=False, net_profit=18_00_000,
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(18_00_000)
        assert result["new_regime"]["total_tax_liability"] == pytest.approx(1_66_400)
        assert result["itr_form_type"] == "ITR-3"


# =============================================================================
# SCENARIO 2 -- Dr Anitha Rao, Section 44ADA professional
# =============================================================================
#   Gross receipts from the practice                     40,00,000
#   44ADA presumptive income = 50% of receipts           20,00,000
#
#   Getting the scheme wrong here is expensive in the other direction: a
#   professional pushed onto 44AD would declare 6-8% (2.4-3.2 lakh) instead of
#   50%, understating income roughly sixfold.
# =============================================================================


class TestScenario2PresumptiveProfessional:
    def test_a_specified_profession_uses_44ada_not_44ad(self):
        assert check_44ada_eligibility(40_00_000, "medical", 0)["eligible"] is True
        assert check_44ad_eligibility(40_00_000, "medical", 0)["eligible"] is False

    def test_the_rate_is_fifty_percent(self):
        assert compute_presumptive_income_44ada(40_00_000) == pytest.approx(20_00_000)

    def test_the_computed_liability(self):
        """20,00,000 taxable. Old regime: 12,500 + 1,00,000 + 30% of
        10,00,000 = 4,12,500, plus 4% cess = 4,29,000."""
        result = compute_business_tax(business_state(
            taxpayer_type="professional", business_type="medical",
            gross_receipts=40_00_000, presumptive_eligible=True,
            presumptive_income=20_00_000,
        ))
        assert result["old_regime"]["total_tax_liability"] == pytest.approx(4_29_000)


# =============================================================================
# SCENARIO 3 -- A business that lost money
# =============================================================================
# Turnover 40,00,000 against a declared loss of 5,00,000. The return is valid
# and filing it is how the loss gets carried forward against future profits.
# =============================================================================


class TestScenario3LossMakingBusiness:
    def test_a_loss_is_not_estimated_back_into_a_profit(self):
        """Falling through to the 8%-of-turnover estimate would tax a business
        that lost money on 3,20,000 of invented income."""
        result = compute_business_tax(business_state(
            gross_receipts=40_00_000, presumptive_eligible=False, net_profit=-5_00_000,
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(0.0)
        assert result["old_regime"]["total_tax_liability"] == pytest.approx(0.0)

    def test_the_return_is_filable(self):
        """A declared loss is complete information. Blocking it would stop the
        taxpayer carrying the loss forward."""
        result = compute_business_tax(business_state(
            gross_receipts=40_00_000, presumptive_eligible=False, net_profit=-5_00_000,
        ))
        assert not [f for f in result["validation_flags"] if f["severity"] == "error"]

    def test_the_nil_income_is_explained_to_the_taxpayer(self):
        result = compute_business_tax(business_state(
            gross_receipts=40_00_000, presumptive_eligible=False, net_profit=-5_00_000,
        ))
        assert any("loss" in f["issue"].lower() for f in result["validation_flags"])


# =============================================================================
# SCENARIO 4 -- Mixed: a consultant with salary and a side practice
# =============================================================================
#   Salary (Form 16)                                      8,00,000
#   Professional receipts                                12,00,000
#   44ADA presumptive income (50%)                        6,00,000
#
#   New regime: 6,00,000 + (8,00,000 - 75,000 standard deduction) = 13,25,000
# =============================================================================


class TestScenario4MixedTaxpayer:
    def test_salary_and_business_income_are_both_counted(self):
        result = compute_business_tax(business_state(
            taxpayer_type="mixed", business_type="technical_consultancy",
            gross_receipts=12_00_000, presumptive_eligible=True,
            presumptive_income=6_00_000,
            form16_partb={"gross_salary": 8_00_000},
        ))
        assert result["new_regime"]["gross_total_income"] == pytest.approx(13_25_000)

    def test_the_standard_deduction_applies_only_to_the_salary_half(self):
        """Section 16(ia) is a salary deduction. Letting it reduce business
        profit too would under-declare income."""
        result = compute_business_tax(business_state(
            taxpayer_type="mixed", presumptive_eligible=True,
            presumptive_income=6_00_000,
            form16_partb={"gross_salary": 8_00_000},
        ))
        assert result["new_regime"]["standard_deduction"] == pytest.approx(75_000)

    def test_a_bank_estimate_is_not_double_counted_as_salary(self):
        """On this track a bank statement's estimated annual gross IS the
        turnover. Using it as a salary fallback counted the same money twice."""
        result = compute_business_tax(business_state(
            presumptive_eligible=False, net_profit=12_00_000,
            bank_analysis={"estimated_annual_gross": 45_00_000},
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(12_00_000)


# =============================================================================
# SCENARIO 5 -- Turnover above the ITR-4 ceiling
# =============================================================================
# ITR-4 (Sugam) is only available while total income stays within 50 lakh.
# Beyond that the same taxpayer files ITR-3, and surcharge starts to bite.
# =============================================================================


class TestScenario5HighIncomeBusiness:
    def test_income_above_fifty_lakh_moves_to_itr_3(self):
        result = compute_business_tax(business_state(
            gross_receipts=1_80_00_000, presumptive_eligible=False,
            net_profit=60_00_000,
        ))
        assert result["itr_form_type"] == "ITR-3"

    def test_surcharge_applies_above_fifty_lakh(self):
        """10% surcharge on 16,12,500 of tax, then 4% cess on the total."""
        result = compute_business_tax(business_state(
            gross_receipts=1_80_00_000, presumptive_eligible=False,
            net_profit=60_00_000,
        ))
        old = result["old_regime"]
        assert old["surcharge_rate"] == pytest.approx(0.10)
        assert old["surcharge"] == pytest.approx(1_61_250)
        assert old["total_tax_liability"] == pytest.approx(18_44_700)
