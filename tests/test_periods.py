"""Independent tax and document oracles, all amounts in rupees."""
from copy import deepcopy
from types import SimpleNamespace
from typing import cast

import pymupdf
import pytest

from api.routes import _build_event
from graph.nodes._computation import compute_comparison
from graph.nodes.n12_generate_json import generate_json
from graph.nodes.n13_validate import validate_output
from graph.nodes.n14_generate_outputs import _build_pdf, _facts
from graph.state import ITRState, make_initial_state
from ocr.documents import combine_employers, document_type, labelled_fields, verify_period
from tax.hra import is_metro
from tax.money import round_to_ten
from tax.policies import FY24, FY25, TY26, LATEST, INTERIM, LEGACY, for_state, get_policy
from tax.regimes import compute_new_regime, compute_old_regime
from tax.rules import retrieve
from tax.slabs import calculate_new_regime_tax


def new(salary=0, policy=LATEST, **kwargs):
    return compute_new_regime(salary, 0, kwargs.pop("tds", 0), policy=policy, **kwargs)


@pytest.mark.parametrize("period,tax,cess,liability,net", [
    (FY24, 125000, 5000, 130000, 20000),
    (FY25, 93750, 3750, 97500, -12500),
    (TY26, 93750, 3750, 97500, -12500),
])
def test_salary_artifacts(period, tax, cess, liability, net, tmp_path):
    state = make_initial_state("period", [], period)
    state.update(user_pan="ABCPS1234F", form16_partb={"gross_salary": 1500000},
                 form26as={"total_tds_salary": 110000}, user_chosen_regime="new")
    s = cast(ITRState, state)
    old, current = compute_comparison(s)
    assert current["standard_deduction"] == 75000
    assert current["taxable_income"] == 1425000
    assert current["tax_on_income"] == tax
    assert current["cess"] == cess
    assert current["total_tax_liability"] == liability
    assert current["net_payable_or_refund"] == net
    assert old["tax_on_income"] == 247500
    state.update(old_regime=old, new_regime=current, final_tax_breakdown=current)
    state.update(generate_json(s))
    assert not validate_output(s)["validation_flags"]
    payload = state["itr_json_payload"]
    assert payload["SchemaVersion"] == 2 and not payload["OfficialFilingSchema"]
    assert payload["Comparison"]["new_regime"] == current
    assert payload["RefundOrPayable"]["RefundDue"] == max(0, -net)
    assert payload["TaxComputation"]["TotalTaxLiability"] == liability
    path = tmp_path / "report.pdf"
    _build_pdf(path, s, _facts(s))
    with pymupdf.open(path) as doc:
        text = " ".join(" ".join(str(page.get_text()).split()) for page in doc)
        assert current["period_label"] in text and current["legislation"] in text
        assert ("Rs 1,30,000" if net > 0 else "Rs 97,500") in text
        assert ("Pay Rs 20,000" if net > 0 else "Refund Rs 12,500") in text
        if period == TY26:
            assert "87A" not in text and "Section 156" in text and "AY None" not in text


@pytest.mark.parametrize("salary,tax,rebate,relief,cess,liability", [
    (0, 0, 0, 0, 0, 0), (35000, 0, 0, 0, 0, 0),
    (1275000, 60000, 60000, 0, 0, 0),
    (1285000, 61500, 0, 51500, 400, 10400),
    (2475000, 300000, 0, 0, 12000, 312000),
])
def test_rebate_and_relief(salary, tax, rebate, relief, cess, liability):
    result = new(salary)
    assert result["standard_deduction"] == min(salary, 75000)
    assert result["tax_on_income"] == tax
    assert result["rebate"] == rebate
    assert result["rebate_relief"] == relief
    assert result["surcharge_relief"] == 0
    assert result["tax_after_rebate"] == tax - rebate - relief
    assert result["cess"] == cess
    assert result["total_tax_liability"] == liability


@pytest.mark.parametrize("policy", [INTERIM, LATEST])
@pytest.mark.parametrize("edge,expected,left,right", [
    (400000, 0, 0, .05), (800000, 20000, .05, .10), (1200000, 60000, .10, .15),
    (1600000, 120000, .15, .20), (2000000, 200000, .20, .25), (2400000, 300000, .25, .30),
])
def test_each_band(policy, edge, expected, left, right):
    for amount, tax in ((edge - 1, expected - left), (edge, expected), (edge + 1, expected + right)):
        assert calculate_new_regime_tax(amount, policy) == pytest.approx(tax)


@pytest.mark.parametrize("bad", [True, "bad", -1, float("inf"), float("nan")])
def test_reject_invalid(bad):
    with pytest.raises(ValueError):
        new(bad)


@pytest.mark.parametrize("age,resident,expected", [
    ("senior", True, 30000), ("super_senior", True, 20000),
    ("super_senior", False, 32500), ("below_60", True, 32500),
])
def test_old_age(age, resident, expected):
    old = compute_old_regime(650000, 0, 0, 0, "metro", 0, {}, 0,
                             policy=LATEST, resident=resident, age_bracket=age)
    assert old["tax_on_income"] == expected
    assert new(1275000, resident=resident)["rebate"] == (60000 if resident else 0)


def test_equity_and_credits():
    gains = {"equity_stcg": 100000, "equity_ltcg": 225000}
    result = new(800000, capital_gains=gains)
    assert result["rebate"] == 16250 and result["capital_gains_tax"] == 32500
    assert result["total_tax_liability"] == 33800
    assert new(0, capital_gains={"equity_stcg": 500000})["capital_gains_tax"] == 20000
    assert new(0, capital_gains={"equity_stcg": 500000}, resident=False)["capital_gains_tax"] == 100000
    result = new(1500000, advance_tax=20000, self_assessment=10000, tcs=1000, tds=73000)
    assert result["net_payable_or_refund"] == -6500 and result["total_paid"] == 104000


@pytest.mark.parametrize("threshold,rate", [(5000000, .1), (10000000, .15), (20000000, .25)])
def test_surcharge_relief(threshold, rate):
    before = new(other_income=threshold)
    after = new(other_income=threshold + 10)
    assert after["surcharge_rate"] == rate and after["surcharge_relief"] > 0
    assert after["total_tax_liability"] - before["total_tax_liability"] == pytest.approx(10.4)


@pytest.mark.parametrize("values", [
    {"equity_stcg": -200}, {"debt_ltcg": 2000}, {"capital_loss": 10000},
    {"equity_ltcg_before_23jul": 2000}, {"property_ltcg": 200000},
])
def test_unsupported_gains(values):
    with pytest.raises(ValueError):
        new(1500000, capital_gains=values)


def test_nps_and_caps():
    s = make_initial_state("nps", [])
    s.update(form16_partb={"gross_salary": 1500000, "basic_salary": 700000, "qualifying_da": 50000,
                           "deduction_80ccd1": 100000, "annuity": 15000},
             deduction_profile={"total_80c": 75000, "nps_additional": 60000,
                                "employer_nps_contribution": 200000, "health_insurance_self": 50000})
    old, current = compute_comparison(cast(ITRState, s))
    assert old["employer_nps"] == 75000 and current["total_deductions"] == 105000
    assert old["chapter_via"]["employee_nps"] == 60000
    assert old["chapter_via"]["total_80c"] == 150000
    assert old["total_deductions"] == 300000
    s["government_employer"] = True
    assert compute_comparison(cast(ITRState, s))[0]["employer_nps"] == 105000
    assert is_metro("Pune", LATEST) and not is_metro("Pune", INTERIM)


def test_employers_only_one_standard_deduction():
    first = {"employee_pan": "ABCPS1234F", "employer_tan": "AAAA12345A", "gross_salary": 600000}
    with pytest.raises(ValueError):
        combine_employers(first, first)
    both = combine_employers(first, dict(first, employer_tan="BBBB12345B", gross_salary=900000))
    assert new(both["gross_salary"])["taxable_income"] == 1425000


@pytest.mark.parametrize("form,kind", [("16A", "non_salary_tds"), ("131", "non_salary_tds"),
    ("168", "form26as"), ("26AS", "form26as"), ("130", "form16_partb"), ("16", "form16_partb")])
def test_forms(form, kind):
    text = f"Form No. {form}\nGross salary: 15,00,000\nTaxable salary: 14,25,000"
    assert document_type(text) == kind
    values, labels = labelled_fields(text, ("gross_salary", "net_taxable_salary"))
    assert values == {"gross_salary": 1500000, "net_taxable_salary": 1425000}
    assert labels["gross_salary"] == ("Gross salary", 1)


def test_period_conflict_and_legacy_record():
    assert make_initial_state("s", [])["tax_period"] == TY26
    verify_period("Financial Year 2025-26, AY 2026-27", INTERIM)
    for text in ("FY 2025-26", "AY 2026-27", "Form 16", "TY 2026-27 FY 2024-25"):
        with pytest.raises(ValueError):
            verify_period(text, LATEST)
    with pytest.raises(ValueError):
        get_policy("AY2029-30")
    original = {"financial_year": "2024-25", "assessment_year": "2025-26", "final_outputs_ready": True,
                "session_id": "old", "final_tax_breakdown": {"total_tax_liability": 130000}}
    saved = deepcopy(original)
    event = _build_event(SimpleNamespace(values=saved, tasks=[]))
    assert event["policy"]["tax_period"] == FY24 and event["status"] == "complete"
    assert saved == original and for_state(saved) is LEGACY
    with pytest.raises(ValueError):
        for_state({**saved, "tax_period": TY26})


@pytest.mark.parametrize("policy", [LEGACY, INTERIM, LATEST])
def test_corpus_separation(policy):
    rows = retrieve(policy, "rebate 87A 156 employer pension")
    assert rows and all(row["tax_period"] == policy.key and row["version"] and row["source_url"] for row in rows)
    assert any(row["section"] == policy.sections["rebate"] for row in rows)
    assert not retrieve(policy, "unverified-topic-xxyyzz")
    assert [round_to_ten(n) for n in (14.99, 15., -15., -14.99)] == [10, 20, -20, -10]


def test_printed_period_beats_transposed_provider_year():
    fields = {"assessment_year": "2025-26"}
    verify_period("FY 2025-26 | AY 2026-27", INTERIM, fields)
    assert fields == {"financial_year": "2025-26", "assessment_year": "2026-27"}
    with pytest.raises(ValueError):
        verify_period("FY 2025-26 | AY 2025-26", INTERIM, fields)


def test_holding_dates_and_transition():
    from tax.capital_gains import verify_holding_dates
    raw = {"equity_acquisition_date": "2025-06-16", "equity_sale_date": "2026-06-16", "equity_stcg": 300000}
    verify_holding_dates(raw, LATEST)
    with pytest.raises(ValueError):
        verify_holding_dates({**raw, "equity_sale_date": "2026-06-17"}, LATEST)
    with pytest.raises(ValueError):
        verify_holding_dates({**raw, "equity_sale_date": "2025-06-17"}, LATEST)
    gains = {"property_ltcg": 2000000, "property_acquired_before_23jul": True,
             "property_ltcg_from_23jul_indexed": 1000000}
    result = new(1500000, capital_gains=gains)
    assert result["indexation_option_used"] and result["capital_gains_tax"] == 200000
    assert new(1500000, capital_gains=gains, resident=False)["capital_gains_tax"] == 250000


def test_special_gains_do_not_trigger_enhanced_surcharge():
    assert new(other_income=5000000, capital_gains={"equity_ltcg": 30000000})["surcharge_rate"] == .15
    result = new(other_income=30000000, capital_gains={"equity_stcg": 1000000})
    assert result["surcharge_rate"] == .25
    assert result["surcharge"] == pytest.approx(8580000 * .25 + 200000 * .15)


def test_new_professional_floor_and_nonresident(monkeypatch):
    from graph.nodes.business import nb03_check_presumptive as node
    pending = {}

    def accept(question):
        pending.update(question)
        return {"opt_in": True}

    monkeypatch.setattr(node, "interrupt", accept)
    s = make_initial_state("practice", [])
    s.update(business_type="medical", gross_receipts=4000000, net_profit=2400000,
             digital_receipts=4000000, cash_receipts=0)
    result = node.check_presumptive(cast(ITRState, s))
    assert result["presumptive_income"] == 2400000
    assert pending["scheme"] == "58(2) row 3"
    s["resident"] = False
    assert not node.check_presumptive(cast(ITRState, s))["presumptive_eligible"]


def test_interview_claims_require_confirmation(monkeypatch):
    from graph.nodes import review_claims as node
    s = make_initial_state("review", [])
    s.update(form16_partb={"gross_salary": 1600000},
             deduction_profile={"home_loan_interest": 230000, "savings_interest": 8000})
    with pytest.raises(ValueError):
        node.validate_claims({"housing": True}, {"action": "confirm"})
    monkeypatch.setattr(node, "interrupt", lambda _: {"action": "confirm", "housing_category": "other"})
    s.update(node.review_claims(cast(ITRState, s)))
    old, current = compute_comparison(cast(ITRState, s))
    assert old["total_deductions"] == 38000 and current["total_deductions"] == 0
    monkeypatch.setattr(node, "interrupt", lambda _: {"action": "exclude"})
    profile = node.review_claims(cast(ITRState, s))["deduction_profile"]
    assert not profile["home_loan_interest"] and profile["savings_interest"] == 8000


def test_nonsalary_certificate_reconciles_once(monkeypatch):
    from graph.nodes import n03_parse as node
    values = {
        "non_salary_tds": {"pan": "ABCPS1234F", "total_tds_non_salary": 5500, "amount_paid": 55000,
                           "income_nature": "interest"},
        "form168": {"pan": "ABCPS1234F", "interest_income_reported": 55000,
                    "total_tds_non_salary": 5500, "total_tds_salary": 0},
    }
    monkeypatch.setattr(node, "extract_with_nuextract", lambda _, file: values[file.stem])
    state = make_initial_state("nonsalary", [])
    state.update(raw_documents=[{"filename": label, "raw_text": "TY 2026-27", "classified_as": label}
                                for label in ("non_salary_tds", "form26as")])
    state.update(node.parse_documents(cast(ITRState, state)))
    state["deduction_profile"] = {"deposit_interest": 55000}
    assert compute_comparison(cast(ITRState, state))[1]["total_paid"] == 5500
    values["form168"]["total_tds_non_salary"] = 5400
    assert node.parse_documents(cast(ITRState, state))["current_phase"] == "validation_blocked"
