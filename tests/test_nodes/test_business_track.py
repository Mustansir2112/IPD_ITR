from typing import cast

import pytest

from graph.nodes.business.nb04_compute_business_tax import compute_business_tax
from graph.state import ITRState, make_initial_state
from ocr.fallback_classify import classify_by_keywords, looks_like_business_document

PL_TEXT = """PROFIT AND LOSS ACCOUNT for the year ended 31 March 2025
Revenue from operations (turnover)      45,00,000
Gross profit                            28,00,000
Total expenses                           7,00,000
Net profit for the year                 21,00,000"""

FORM16_TEXT = """FORM NO. 16 PART B
1. Gross Salary  Salary as per section 17(1)   14,89,086
2. Less: Allowances exempt under section 10
4. Less: Deductions under section 16  Standard deduction  50,000
Deductions under Chapter VI-A"""

NEWSLETTER_TEXT = """Community gardening newsletter. We planted forty saplings
this month and the compost workshop was well attended. The seed swap is on
the second Sunday."""


def business_state(**overrides) -> ITRState:
    state = make_initial_state("test", [], "FY2024-25")
    state["taxpayer_type"] = "business"
    state["deduction_profile"] = {}
    state["form26as"] = {"total_tds_salary": 0}
    state.update(overrides)
    return cast(ITRState, state)


class TestPresumptiveComputation:
    def test_presumptive_income_is_taxed(self):
        """44AD: ₹50 lakh turnover declared at 8% gives ₹4 lakh of income."""
        result = compute_business_tax(business_state(
            gross_receipts=50_00_000,
            presumptive_eligible=True, presumptive_opt_in=True,
            presumptive_income=4_00_000,
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(4_00_000)
        assert result["new_regime"]["gross_total_income"] == pytest.approx(4_00_000)
        assert result["itr_form_type"] == "ITR-4"

    def test_actual_profit_used_when_not_presumptive(self):
        result = compute_business_tax(business_state(
            gross_receipts=50_00_000,
            presumptive_eligible=False,
            net_profit=12_00_000,
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(12_00_000)
        assert result["itr_form_type"] == "ITR-3"


class TestIncomeIsNeverSilentlyZero:
    """The reported failure was a business return showing nil income with no
    explanation. Income must either be found, estimated with a warning, or
    flagged as an error -- never quietly zero."""

    def test_receipts_without_profit_block_the_draft(self):
        result = compute_business_tax(business_state(
            gross_receipts=30_00_000,
            presumptive_eligible=False,
            net_profit=None,
        ))
        assert result["old_regime"]["business_income"] == 0
        assert any(f["field"] == "business_income" and f["severity"] == "error"
                   for f in result["validation_flags"])

    def test_no_income_at_all_raises_a_blocking_error(self):
        result = compute_business_tax(business_state(
            gross_receipts=None, presumptive_income=None, net_profit=None,
        ))
        blocking = [f for f in result["validation_flags"] if f["severity"] == "error"]
        assert blocking, "a nil business return must be flagged as unfilable"

    def test_a_real_computation_carries_no_blocking_error(self):
        result = compute_business_tax(business_state(
            gross_receipts=45_00_000,
            presumptive_eligible=True, presumptive_opt_in=True,
            presumptive_income=22_50_000,
        ))
        blocking = [f for f in result["validation_flags"] if f["severity"] == "error"]
        assert not blocking


class TestLossMakingBusiness:
    """A declared loss is information, not its absence. Falling through to the
    8%-of-receipts estimate taxed a business that lost money: 45 lakh of
    turnover with a 2 lakh loss was taxed on 3,60,000."""

    def test_a_loss_produces_nil_business_income(self):
        result = compute_business_tax(business_state(
            gross_receipts=45_00_000,
            presumptive_eligible=False,
            net_profit=-2_00_000,
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(0.0)
        assert result["new_regime"]["gross_total_income"] == pytest.approx(0.0)

    def test_a_loss_is_not_estimated_from_receipts(self):
        result = compute_business_tax(business_state(
            gross_receipts=45_00_000,
            presumptive_eligible=False,
            net_profit=-2_00_000,
        ))
        assert result["old_regime"]["total_tax_liability"] == pytest.approx(0.0)

    def test_zero_profit_is_also_treated_as_known(self):
        result = compute_business_tax(business_state(
            gross_receipts=45_00_000, presumptive_eligible=False, net_profit=0,
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(0.0)


class TestBankEstimateIsNotSalary:
    """On the business track a bank statement's estimated annual gross IS the
    turnover. Letting it act as a salary fallback counted the same money twice:
    12 lakh of profit plus a 45 lakh bank estimate produced 56.5 lakh."""

    def test_bank_estimate_is_not_added_as_salary(self):
        result = compute_business_tax(business_state(
            presumptive_eligible=False,
            net_profit=12_00_000,
            bank_analysis={"estimated_annual_gross": 45_00_000},
        ))
        assert result["old_regime"]["gross_total_income"] == pytest.approx(12_00_000)

    def test_a_real_form16_salary_is_still_added(self):
        result = compute_business_tax(business_state(
            taxpayer_type="mixed",
            presumptive_eligible=False,
            net_profit=12_00_000,
            form16_partb={"gross_salary": 8_00_000},
            bank_analysis={"estimated_annual_gross": 45_00_000},
        ))
        # 12,00,000 + (8,00,000 - 75,000 new-regime standard deduction)
        assert result["new_regime"]["gross_total_income"] == pytest.approx(19_25_000)


class TestMixedTaxpayer:
    def test_salary_is_added_to_business_income(self):
        result = compute_business_tax(business_state(
            taxpayer_type="mixed",
            presumptive_eligible=True, presumptive_opt_in=True,
            presumptive_income=22_50_000,
            form16_partb={"gross_salary": 8_00_000, "professional_tax": 2_400},
        ))
        # 22,50,000 + (8,00,000 - 75,000 new-regime standard deduction)
        assert result["new_regime"]["gross_total_income"] == pytest.approx(29_75_000)


class TestKeywordFallbackClassifier:
    """Used when the local classifier model is unreachable. Before this, an
    Ollama outage labelled every document 'unknown', which routed a business
    taxpayer down the salaried track and produced a nil return."""

    def test_identifies_a_profit_and_loss_statement(self):
        assert classify_by_keywords(PL_TEXT) == "pl_statement"

    def test_identifies_form16_part_b(self):
        assert classify_by_keywords(FORM16_TEXT) == "form16_partb"

    def test_declines_to_guess_on_unrelated_text(self):
        """Returning None is correct -- a confident wrong label misroutes the
        taxpayer, which is worse than admitting ignorance."""
        assert classify_by_keywords(NEWSLETTER_TEXT) is None

    def test_declines_to_guess_on_empty_text(self):
        assert classify_by_keywords("") is None

    def test_business_document_detection(self):
        assert looks_like_business_document(PL_TEXT) is True
        assert looks_like_business_document(NEWSLETTER_TEXT) is False
        assert looks_like_business_document(FORM16_TEXT) is False


TURNOVER_REPORT_TEXT = """BUSINESS TURNOVER REPORT
Entity: Verdant Traders
GSTIN: 27AAAAA0000A1Z5
Month (FY 2024-25) Revenue Expenses
Apr 779,000 457,382
Mar 392,000 259,393
TOTAL 6,842,000 4,739,299"""

AUDITOR_REPORT_TEXT = """INDEPENDENT AUDITOR'S REPORT
To the Members of Palefox Traders
Auditor Sample Associates LLP
Firm Reg. No. FRN-123456W
UDIN 21123456AAAABB1234
Opinion Type Unqualified (Clean) Opinion
Total Assets 1,100,000
Total Liabilities 2,300,000"""

SALARY_CERTIFICATE_TEXT = """INCOME PROOF / SALARY CERTIFICATE
Employee Name Priya Bose
Employer Solmere Traders
Designation Sample Designation
Gross Monthly Income INR 30,000
Net Monthly Income INR 24,600"""


class TestDocumentsThatAreNotFormalStatements:
    """Small businesses hand over a turnover register, an auditor's report and
    an employer's income-proof letter far more often than a signed P&L. None of
    the three was recognised, so every figure in them was dropped and the
    taxpayer was routed down the salaried track with nil income."""

    def test_a_turnover_report_is_a_pl_statement(self):
        assert classify_by_keywords(TURNOVER_REPORT_TEXT) == "pl_statement"

    def test_a_turnover_report_reaches_the_business_track(self):
        assert looks_like_business_document(TURNOVER_REPORT_TEXT) is True

    def test_a_statutory_audit_report_is_recognised(self):
        assert classify_by_keywords(AUDITOR_REPORT_TEXT) == "tax_audit_report"

    def test_a_salary_certificate_is_a_salary_slip(self):
        assert classify_by_keywords(SALARY_CERTIFICATE_TEXT) == "salary_slip"

    def test_a_salary_certificate_is_not_business_income(self):
        assert looks_like_business_document(SALARY_CERTIFICATE_TEXT) is False


class TestBusinessTypeFromAuditReport:
    """An audited trader uploads an audit report, and the word 'audit' appears
    in its text and its filename. Matching on it labelled them an accountancy
    PROFESSION, which taxes them under 44ADA at 50% of receipts rather than
    44AD at 6% -- on 68 lakh of turnover, 34.2 lakh of income instead of 4.1."""

    def test_an_audit_report_does_not_make_the_taxpayer_an_accountant(self):
        from graph.nodes.business.nb01_classify_business import _keyword_business_type
        assert _keyword_business_type(AUDITOR_REPORT_TEXT, "audit_0006.pdf") != "accountancy"

    def test_a_real_accountancy_practice_is_still_matched(self):
        from graph.nodes.business.nb01_classify_business import _keyword_business_type
        assert _keyword_business_type("Bookkeeping and taxation service") == "accountancy"


class TestSalaryCertificateIsAnnualised:
    """A certificate states a MONTHLY figure. Reading it as annual understates
    the salary twelvefold."""

    def test_monthly_income_is_multiplied_by_twelve(self):
        from graph.nodes._income import derive_gross_salary
        gross, source = derive_gross_salary(cast(ITRState, {
            "salary_certificate": {"gross_monthly_income": 30_000},
        }))
        assert gross == pytest.approx(3_60_000)
        assert "certificate" in source

    def test_a_stated_annual_figure_wins_over_the_monthly_one(self):
        from graph.nodes._income import derive_gross_salary
        gross, _ = derive_gross_salary(cast(ITRState, {
            "salary_certificate": {
                "gross_monthly_income": 30_000, "gross_annual_income": 4_00_000,
            },
        }))
        assert gross == pytest.approx(4_00_000)

    def test_a_part_year_certificate_uses_its_own_month_count(self):
        """A mid-year joiner's certificate covers only the months worked."""
        from graph.nodes._income import derive_gross_salary
        gross, _ = derive_gross_salary(cast(ITRState, {
            "salary_certificate": {"gross_monthly_income": 30_000, "months_covered": 7},
        }))
        assert gross == pytest.approx(2_10_000)

    def test_a_form16_still_outranks_a_certificate(self):
        from graph.nodes._income import derive_gross_salary
        gross, source = derive_gross_salary(cast(ITRState, {
            "form16_partb": {"gross_salary": 8_00_000},
            "salary_certificate": {"gross_monthly_income": 30_000},
        }))
        assert gross == pytest.approx(8_00_000)
        assert source == "Form 16 Part B"


class TestNetProfitDerivedFromReceiptsAndExpenses:
    """A turnover register states receipts and expenses but never names a "net
    profit" line, so the figure came back as None. total_expenses was extracted
    and then read by nothing at all, and the taxpayer's actual profit -- the
    number they need in order to judge whether presumptive taxation suits them
    -- was silently lost."""

    def _parsed(self, monkeypatch, extracted):
        import graph.nodes.business.nb02_parse_financials as nb02
        monkeypatch.setattr(nb02, "extract_with_nuextract", lambda *_: dict(extracted))
        state = business_state(raw_documents=[{
            "filename": "turnover.pdf",
            "classified_as": "pl_statement",
            "raw_text": TURNOVER_REPORT_TEXT,
        }])
        return nb02.parse_financials(state)

    def test_profit_is_receipts_less_expenses(self, monkeypatch):
        result = self._parsed(monkeypatch, {
            "gross_receipts": 68_42_000, "total_expenses": 47_39_299,
        })
        assert result["net_profit"] == pytest.approx(21_02_701)

    def test_a_stated_net_profit_is_not_overwritten(self, monkeypatch):
        result = self._parsed(monkeypatch, {
            "gross_receipts": 68_42_000, "total_expenses": 47_39_299,
            "net_profit": 20_00_000,
        })
        assert result["net_profit"] == pytest.approx(20_00_000)

    def test_expenses_alone_derive_nothing(self, monkeypatch):
        """Without receipts there is no subtraction to do, and inventing one
        would be worse than reporting the profit as unknown."""
        result = self._parsed(monkeypatch, {"total_expenses": 47_39_299})
        assert result["net_profit"] is None

    def test_a_loss_making_year_is_derived_as_negative(self, monkeypatch):
        """nb04 treats a declared loss as nil income rather than estimating
        8% of turnover, so the sign has to survive."""
        result = self._parsed(monkeypatch, {
            "gross_receipts": 40_00_000, "total_expenses": 45_00_000,
        })
        assert result["net_profit"] == pytest.approx(-5_00_000)


class TestALossMakingReturnIsFilable:
    """A declared loss is complete information, not missing information. It
    lands on business_income == 0 exactly like a document we could not read,
    so testing the figure rather than its provenance told a loss-making
    business their return could not be filed -- when filing is precisely how
    the loss gets carried forward."""

    def test_a_loss_is_not_a_blocking_error(self):
        result = compute_business_tax(business_state(
            gross_receipts=40_00_000, presumptive_eligible=False, net_profit=-5_00_000,
        ))
        blocking = [f for f in result["validation_flags"] if f["severity"] == "error"]
        assert not blocking

    def test_a_loss_is_explained_rather_than_left_silent(self):
        """Nil tax on nil income looks identical to a failed extraction."""
        result = compute_business_tax(business_state(
            gross_receipts=40_00_000, presumptive_eligible=False, net_profit=-5_00_000,
        ))
        issues = " ".join(f["issue"] for f in result["validation_flags"])
        assert "loss" in issues.lower()
        assert "carry" in issues.lower()

    def test_genuinely_missing_data_is_still_blocking(self):
        """The fix must not weaken the case it was guarding."""
        result = compute_business_tax(business_state())
        blocking = [f for f in result["validation_flags"] if f["severity"] == "error"]
        assert blocking

    def test_a_loss_alongside_salary_is_not_flagged_at_all(self):
        result = compute_business_tax(business_state(
            taxpayer_type="mixed", gross_receipts=40_00_000,
            presumptive_eligible=False, net_profit=-5_00_000,
            form16_partb={"gross_salary": 8_00_000},
        ))
        blocking = [f for f in result["validation_flags"] if f["severity"] == "error"]
        assert not blocking
