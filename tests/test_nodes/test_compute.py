from typing import cast

import pytest

from graph.nodes.n09_compute_taxes import compute_taxes
from graph.state import ITRState, make_initial_state

BREAKDOWN_KEYS = {
    "gross_total_income", "total_deductions", "taxable_income", "tax_on_income",
    "rebate_87a", "tax_after_rebate", "cess", "total_tax_liability",
    "tds_already_paid", "advance_tax_paid", "net_payable_or_refund",
}


def build_state(**overrides) -> ITRState:
    """The scenario from the execution plan: gross 8,00,000 with a full set of
    deductions and 5,000 of TDS showing in Form 26AS.

    make_initial_state returns a plain dict because LangGraph populates the
    typed state at runtime, so the cast just tells the checker what the factory
    already guarantees.
    """
    state = make_initial_state("test", [])
    state["form16_partb"] = {
        "gross_salary": 8_00_000,
        "basic_salary": 4_00_000,
        "hra_received": 1_00_000,
        "professional_tax": 2_400,
    }
    state["deduction_profile"] = {
        "total_80c": 1_20_000,
        "nps_additional": 0,
        "rent_paid_monthly": 20_000,
        "rent_city_type": "metro",
        "health_insurance_self": 15_000,
        "health_insurance_parents": 0,
        "parents_senior_citizen": False,
        "home_loan_interest": 0,
        "donations_80g": 0,
    }
    state["form26as"] = {"total_tds_salary": 5_000}
    state.update(overrides)
    return cast(ITRState, state)


class TestComputeTaxesContract:
    def test_writes_both_regimes(self):
        result = compute_taxes(build_state())
        assert set(result) == {"old_regime", "new_regime", "audit_trail", "current_phase"}
        assert result["current_phase"] == "computation_done"

    def test_both_regimes_share_the_same_breakdown_shape(self):
        """n11 compares the two dicts without knowing which produced them, so
        their keys must match exactly."""
        result = compute_taxes(build_state())
        assert BREAKDOWN_KEYS <= set(result["old_regime"])
        assert BREAKDOWN_KEYS <= set(result["new_regime"])
        assert set(result["old_regime"]) == set(result["new_regime"])

    def test_appends_to_audit_trail_without_discarding_earlier_entries(self):
        state = build_state(audit_trail=["earlier entry"])
        result = compute_taxes(state)
        assert result["audit_trail"][0] == "earlier entry"
        assert len(result["audit_trail"]) > 1


class TestScenarioNumbers:
    def test_old_regime_matches_hand_computation(self):
        # 8,00,000 - 1,00,000 HRA - 50,000 std ded - 2,400 prof tax = 6,47,600
        # less 1,20,000 (80C) + 15,000 (80D) = 5,12,600 taxable.
        result = compute_taxes(build_state())["old_regime"]
        assert result["gross_total_income"] == pytest.approx(6_47_600)
        assert result["taxable_income"] == pytest.approx(5_12_600)
        assert result["tds_already_paid"] == pytest.approx(5_000)

    def test_new_regime_uses_the_larger_standard_deduction(self):
        result = compute_taxes(build_state())["new_regime"]
        assert result["taxable_income"] == pytest.approx(7_25_000)
        assert result["total_deductions"] == pytest.approx(75_000)

    def test_old_regime_wins_for_this_taxpayer(self):
        result = compute_taxes(build_state())
        assert (
            result["old_regime"]["total_tax_liability"]
            < result["new_regime"]["total_tax_liability"]
        )


class TestTdsSourceIsForm26AS:
    """Form 26AS is the department's record of tax actually deposited. Form 16
    can claim more than was deposited, and the taxpayer may only claim what
    26AS shows, so n09 must never read TDS from Form 16."""

    def test_form16_tds_is_ignored_entirely(self):
        state = build_state(
            form16_parta={"tds_total": 99_999},
            form16_partb={
                "gross_salary": 8_00_000, "basic_salary": 4_00_000,
                "hra_received": 1_00_000, "professional_tax": 2_400,
                "tds_as_per_form16": 99_999,
            },
        )
        result = compute_taxes(state)
        assert result["old_regime"]["tds_already_paid"] == pytest.approx(5_000)
        assert result["new_regime"]["tds_already_paid"] == pytest.approx(5_000)

    def test_missing_form26as_means_no_tds_claimed(self):
        state = build_state(form26as=None)
        result = compute_taxes(state)
        assert result["old_regime"]["tds_already_paid"] == 0.0

    def test_advance_and_self_assessment_tax_are_credited(self):
        state = build_state()
        state["form26as"] = {
            "total_tds_salary": 5_000,
            "advance_tax_paid": 10_000,
            "self_assessment_tax_paid": 2_000,
        }
        result = compute_taxes(state)
        assert result["old_regime"]["advance_tax_paid"] == pytest.approx(12_000)


class TestCapitalGains:
    def test_capital_gains_tax_added_to_both_regimes(self):
        state = build_state(capital_gains={"equity_stcg": 2_00_000})
        result = compute_taxes(state)
        # 20% of 2,00,000 = 40,000, plus 4% cess on it.
        for regime in ("old_regime", "new_regime"):
            assert result[regime]["capital_gains_tax"] == pytest.approx(40_000)

    def test_scorer_metadata_is_not_treated_as_a_gain(self):
        """n03 annotates every extraction with confidence bookkeeping keys;
        feeding those into the tax maths would invent income."""
        state = build_state(capital_gains={
            "equity_stcg": 1_00_000,
            "extraction_confidence": 0.9,
            "field_flags": {"equity_stcg": "ok"},
            "plausibility_issues": [],
        })
        result = compute_taxes(state)
        assert result["old_regime"]["capital_gains_tax"] == pytest.approx(20_000)

    def test_no_capital_gains_leaves_zero(self):
        result = compute_taxes(build_state())
        assert result["old_regime"]["capital_gains_tax"] == 0.0


class TestMissingDataIsSurvivable:
    def test_business_taxpayer_with_no_form16_does_not_crash(self):
        state = cast(ITRState, make_initial_state("test", []))
        result = compute_taxes(state)
        assert result["old_regime"]["taxable_income"] == 0.0
        assert result["new_regime"]["taxable_income"] == 0.0

    def test_falls_back_to_bank_estimate_when_form16_absent(self):
        state = build_state(
            form16_partb=None,
            bank_analysis={"estimated_annual_gross": 6_00_000},
        )
        result = compute_taxes(state)
        assert result["new_regime"]["gross_total_income"] == pytest.approx(5_25_000)

    def test_string_amounts_from_extraction_are_coerced(self):
        """NuExtract3 sometimes returns numbers as formatted strings."""
        state = build_state(form16_partb={"gross_salary": "8,00,000"})
        result = compute_taxes(state)
        assert result["new_regime"]["gross_total_income"] == pytest.approx(7_25_000)
