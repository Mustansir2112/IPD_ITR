from typing import cast

import pytest

from api.answers import validate_answer
from graph.nodes._income import derive_tds
from graph.nodes.business.nb04_compute_business_tax import compute_business_tax
from graph.nodes.n09_compute_taxes import compute_taxes
from graph.nodes.n12_generate_json import generate_json
from graph.nodes.n13_validate import _python_rules
from graph.state import ITRState, make_initial_state
from tax.money import optional_amount


def taxpayer(**fields) -> ITRState:
    state = make_initial_state("synthetic", [], "FY2024-25")
    state.update(fields)
    return cast(ITRState, state)


def test_ay_2025_26_salary_comparison_and_pdf(tmp_path):
    import pymupdf
    from graph.nodes.n14_generate_outputs import _build_pdf, _facts

    state = taxpayer(
        form16_partb={"gross_salary": 1500000, "basic_salary": 750000,
                      "hra_received": 300000, "professional_tax": 2400},
        deduction_profile={"total_80c": 150000, "education_loan_interest": 20000,
                           "rent_paid_monthly": 10000},
        form26as={"total_tds_salary": 110000}, user_chosen_regime="new",
    )
    state.update(compute_taxes(state))
    old, new = state["old_regime"], state["new_regime"]
    assert old and new
    assert old["total_tax_liability"] == pytest.approx(189571.20)
    assert new["standard_deduction"] == 75000
    assert new["total_deductions"] == 0
    assert new["taxable_income"] == 1425000
    assert [row["tax"] for row in new["slab_breakdown"]] == [0, 20000, 30000, 30000, 45000]
    assert new["tax_on_income"] == 125000
    assert new["cess"] == 5000
    assert new["total_tax_liability"] == 130000
    assert new["net_payable_or_refund"] == 20000
    state["final_tax_breakdown"] = new
    path = tmp_path / "comparison.pdf"
    _build_pdf(path, state, _facts(state))
    with pymupdf.open(path) as doc:
        comparison = " ".join(str(doc[2].get_text()).split())
        assert "FY 2024-25 | AY 2025-26" in comparison
        assert "Less standard deduction (16(ia)) Rs 50,000 Rs 75,000" in comparison
        assert "Less further deductions Rs 1,70,000 Rs 0" in comparison
        assert "Rs 2,25,000 20% Rs 45,000" in comparison
        assert "Pay Rs 79,570 Pay Rs 20,000" in comparison


@pytest.mark.parametrize("reported,conflict", [(0, False), (90000, False), (70000, True)])
def test_employer_nps_is_distinct_from_employee_nps(monkeypatch, reported, conflict):
    from types import SimpleNamespace
    from graph.nodes import n07_build_deduction_profile as node

    monkeypatch.setattr(node, "invoke_with_retry", lambda *_: SimpleNamespace(
        content='{"employer_nps_contribution": %d}' % reported))
    state = taxpayer(form16_partb={"gross_salary": 1500000, "basic_salary": 750000,
                                    "deduction_80ccd1": 50000, "employer_nps_contribution": 90000})
    state.update(node.build_deduction_profile(state))
    assert any(f["field"] == "employer_nps_contribution" for f in state["validation_flags"]) == conflict
    new = compute_taxes(state)["new_regime"]
    assert new["employer_nps"] == 90000
    assert new["taxable_income"] == 1335000


@pytest.mark.parametrize("value", [True, "NaN", "inf", "9foo", "1,2,3", -float("inf")])
def test_invalid_money_is_never_zero(value):
    with pytest.raises(ValueError):
        optional_amount(value)


def test_zero_credit_and_absent_credit_differ():
    state = taxpayer(form16_partb={"tds_as_per_form16": 14000}, form26as={"total_tds_salary": 0})
    assert derive_tds(state) == (0, "Form 26AS", True)
    state["form26as"] = {}
    assert derive_tds(state)[0] == 14000
    assert optional_amount(None) is None
    assert optional_amount("₹1,25,000.50") == 125000.5


def test_eligibility_cannot_select_presumptive_income():
    result = compute_business_tax(taxpayer(presumptive_eligible=True, presumptive_income=100000,
                                           net_profit=500000))
    assert result["old_regime"]["business_income"] == 500000
    assert result["itr_form_type"] == "ITR-3"


def test_mixed_salary_does_not_mask_missing_profit():
    result = compute_business_tax(taxpayer(presumptive_opt_in=False,
                                           form16_partb={"gross_salary": 900000}))
    assert any(f["severity"] == "error" for f in result["validation_flags"])


@pytest.mark.parametrize("value", [None, "false", {}, {"opt_in": "false"}])
def test_invalid_opt_in_rejected(value):
    with pytest.raises(ValueError):
        validate_answer({"type": "presumptive_opt_in"}, value)


def test_new_regime_nps_and_tax_credits_in_export():
    state = taxpayer(form16_partb={"gross_salary": 1100000, "basic_salary": 500000},
                 deduction_profile={"employer_nps_contribution": 100000},
                 form26as={"total_tds_salary": 20000, "total_tds_non_salary": 500,
                           "advance_tax_paid": 300, "self_assessment_tax_paid": 200},
                 user_pan="ABCDE1234F", user_chosen_regime="new")
    result = compute_taxes(state)["new_regime"]
    assert result["employer_nps"] == pytest.approx(70000)
    state["final_tax_breakdown"] = result
    state.update(generate_json(state))
    payload = state["itr_json_payload"]
    assert payload is not None
    assert payload["DeductionsVI_A"]["Section80CCD2"] == pytest.approx(70000)
    assert payload["TaxesPaid"] == {"TDSOnSalary": 20000, "TDSOther": 500, "AdvanceTax": 300,
                                    "SelfAssessmentTax": 200, "TotalTaxesPaid": 21000}
    assert not _python_rules(state)


@pytest.mark.parametrize("amount,expected", [(2.99, 0), (104.99, 100), (105, 110),
                                             (-105.01, -110), (-104.99, -100)])
def test_statutory_rounding(amount, expected):
    from tax.money import round_to_ten
    assert round_to_ten(amount) == expected


@pytest.mark.parametrize("total,gains,business,election,form", [
    (5000000, {"equity_ltcg_from_23jul": 125000}, False, False, "ITR-1"),
    (5000000, {"equity_ltcg_from_23jul": 125001}, False, False, "ITR-2"),
    (5000010, {}, False, False, "ITR-2"),
    (1500000, {"equity_stcg": 100}, True, True, "ITR-3"),
    (1500000, {"equity_ltcg": 100000}, True, True, "ITR-4"),
    (1500000, {}, True, False, "ITR-3"),
])
def test_candidate_form(total, gains, business, election, form):
    from tax.forms import candidate_form
    assert candidate_form(total, gains, business=business, presumptive=election) == form


def test_reported_donation_does_not_block_new_regime_or_inflate_old_deduction():
    state = taxpayer(form16_partb={"gross_salary": 1500000},
                     deduction_profile={"donations_80g": 100000})
    comparison = compute_taxes(state)
    assert comparison["old_regime"]["total_deductions"] == 0
    for regime in ("new", "old"):
        state.update(user_chosen_regime=regime, final_tax_breakdown=comparison[regime + "_regime"])
        state.update(generate_json(state))
        flags = [flag for flag in _python_rules(state) if flag["field"] == "80G"]
        assert bool(flags) == (regime == "old")


def test_80g_limit_uses_ordinary_income_less_other_deductions():
    state = taxpayer(form16_partb={"gross_salary": 1500000},
                     capital_gains={"equity_stcg_from_23jul": 100000, "debt_stcg": 50000},
                     deduction_profile={"total_80c": 150000, "donations_80g": 200000,
                                        "donation_review": {"action": "claim", "category": "D",
                                                            "amount": 200000, "confirmed": True,
                                                            "payment_mode": "non_cash"}})
    old = compute_taxes(state)["old_regime"]
    # (15L salary - 50k standard + 50k ordinary gain - 1.5L 80C) × 10% × 50%.
    assert old["chapter_via"]["donations_80g"] == 67500
    state.update(user_chosen_regime="old", final_tax_breakdown=old)
    state.update(generate_json(state))
    assert not any(f["field"] == "80G" for f in _python_rules(state))


@pytest.mark.parametrize("label,activity,expected", [
    ("Nature of business", "Wholesale trading", "trader"),
    ("Nature of profession:", "Medical practice", "medical"),
    ("Business activity |", "Software development", "it_professional"),
])
def test_stated_activity_takes_priority_over_incidental_keywords(label, activity, expected):
    from graph.nodes.business.nb01_classify_business import _keyword_business_type
    text = f"Profit and loss account\n{label} {activity}\nExpenses\nMedical insurance and software fees"
    assert _keyword_business_type(text, "accountancy.pdf") == expected


@pytest.mark.parametrize("section,field", [
    ("TaxComputation", "Surcharge"),
    ("TaxesPaid", "AdvanceTax"),
    ("RefundOrPayable", "RefundDue"),
])
def test_validate_refund_after_relief_and_credits(section, field):
    state = taxpayer(form16_partb={"gross_salary": 5085000, "tds_as_per_form16": 1415000},
                     form26as={"total_tds_salary": 1415000, "advance_tax_paid": 250000,
                               "self_assessment_tax_paid": 35000},
                     user_pan="ZZZPV4827Y", user_chosen_regime="new")
    state["final_tax_breakdown"] = compute_taxes(state)["new_regime"]
    state.update(generate_json(state))
    payload = state["itr_json_payload"]
    assert payload is not None
    assert payload["RefundOrPayable"]["RefundDue"] == 452000
    assert not _python_rules(state)
    payload[section][field] += 1
    assert any(flag["severity"] == "error" for flag in _python_rules(state))


def test_stream_extraction_stops_after_complete_outer_object():
    import json
    from ocr.nuextract_client import _read_extraction

    def stream():
        for piece in ['{"nested": {"amount": 1}', ', "cash": 25', '}']:
            yield json.dumps({"response": piece})
        pytest.fail("Read beyond the first complete object")

    assert _read_extraction(stream(), float("inf")) == {"nested": {"amount": 1}, "cash": 25}


def test_stream_does_not_accept_reasoning_or_partial_values():
    import json
    from ocr.nuextract_client import _read_extraction

    lines = [json.dumps({"response": '<think>{"amount":1}'}),
             json.dumps({"response": '</think>{"amount":2}', "done": True})]
    assert _read_extraction(lines, float("inf")) == {"amount": 2}
    assert _read_extraction(lines[:1], float("inf")) == {}
    assert _read_extraction(lines, 0) == {}


def test_equity_threshold_affects_rate_base_only():
    state = taxpayer(form16_partb={"gross_salary": 5085000},
                     capital_gains={"equity_stcg_before_23jul": 800000,
                                    "equity_stcg_from_23jul": 1200000,
                                    "equity_ltcg_from_23jul": 1125000},
                     user_pan="ZZZPV4827Y", user_chosen_regime="new")
    state["final_tax_breakdown"] = compute_taxes(state)["new_regime"]
    payload = generate_json(state)["itr_json_payload"]
    assert payload["IncomeDetails"]["GrossTotalIncome"] == 8135000
    assert payload["TaxComputation"]["TotalIncome"] == 8135000
    assert payload["TaxComputation"]["CapitalGainsTax"] == 485000
    assert payload["TaxComputation"]["TotalTaxLiability"] == pytest.approx(1919632)


def test_payment_explanation_includes_all_credits():
    from graph.nodes.n14_generate_outputs import _payment_summary
    summary = _payment_summary({"total_tax_liability": 1248000, "tds_already_paid": 1415000,
                                "advance_tax_paid": 285000, "net_payable_or_refund": -452000})
    assert all(amount in summary for amount in ("12,48,000", "14,15,000", "2,85,000", "4,52,000"))


def test_salary_credit_shortfall_has_one_blocker_and_no_assumed_balance():
    from graph.nodes.n08_reconcile_tds import reconcile_tds
    from graph.nodes.n13_validate import validate_output

    state = taxpayer(form16_partb={"gross_salary": 5085000, "tds_as_per_form16": 1415000},
                     form26as={"total_tds_salary": 1215000},
                     user_pan="ZZZPV4827Y", user_chosen_regime="new")
    state.update(reconcile_tds(state))
    state.update(compute_taxes(state))
    state["final_tax_breakdown"] = state["new_regime"]
    state.update(generate_json(state))
    flags = validate_output(state)["validation_flags"]
    assert len(flags) == 1
    assert flags[0]["field"] == "tds_credit"
    assert flags[0]["severity"] == "error"
    assert "higher tax payable" not in flags[0]["issue"]
