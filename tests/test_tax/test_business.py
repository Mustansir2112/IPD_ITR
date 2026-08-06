import pytest

from tax.business import (
    check_44ad_eligibility,
    check_44ada_eligibility,
    compute_business_tax_new_regime,
    compute_business_tax_old_regime,
    compute_presumptive_income_44ad,
    compute_presumptive_income_44ada,
)


class Test44ADEligibility:
    def test_eligible_trader_within_turnover(self):
        result = check_44ad_eligibility(50_00_000, "trader")
        assert result["eligible"] is True

    def test_ineligible_professional(self):
        result = check_44ad_eligibility(10_00_000, "professional")
        assert result["eligible"] is False

    def test_ineligible_over_turnover_limit(self):
        result = check_44ad_eligibility(3_50_00_000, "trader")
        assert result["eligible"] is False

    def test_eligible_at_exact_turnover_limit_when_mostly_digital(self):
        # 3 crore is allowed only when cash is 5% or less of receipts.
        result = check_44ad_eligibility(3_00_00_000, "trader", cash_receipts=0)
        assert result["eligible"] is True

    def test_two_crore_limit_applies_when_cash_heavy(self):
        """The 3 crore ceiling is conditional on cash receipts being at most
        5%. A cash-heavy business is held to 2 crore instead."""
        cash_heavy = check_44ad_eligibility(2_50_00_000, "trader", cash_receipts=50_00_000)
        assert cash_heavy["eligible"] is False
        mostly_digital = check_44ad_eligibility(2_50_00_000, "trader", cash_receipts=5_00_000)
        assert mostly_digital["eligible"] is True

    def test_unknown_cash_split_uses_the_lower_limit(self):
        """The higher ceiling is a concession that must be demonstrated, so an
        unknown split must not silently grant it."""
        assert check_44ad_eligibility(2_50_00_000, "trader")["eligible"] is False

    def test_specified_professions_are_excluded(self):
        """Section 44AD(6) bars every profession listed in 44AA(1), not just a
        generic "professional" label. Without this a doctor billing above the
        44ADA ceiling of 75 lakh would fall through to 44AD and be taxed on
        6 percent of turnover instead of maintaining books."""
        for profession in ("medical", "legal", "accountancy", "architecture",
                           "engineering", "it_professional", "technical_consultancy"):
            assert check_44ad_eligibility(20_00_000, profession)["eligible"] is False, profession

    def test_transporter_excluded_covered_by_44ae(self):
        assert check_44ad_eligibility(20_00_000, "transporter")["eligible"] is False

    def test_doctor_above_44ada_ceiling_gets_neither_scheme(self):
        """Receipts of 80 lakh exceed 44ADA's 75 lakh limit, and 44AD is barred
        for professions, so this taxpayer must maintain regular books."""
        assert check_44ada_eligibility(80_00_000, "medical")["eligible"] is False
        assert check_44ad_eligibility(80_00_000, "medical")["eligible"] is False


class Test44ADAEligibility:
    def test_eligible_specified_profession(self):
        result = check_44ada_eligibility(20_00_000, "legal")
        assert result["eligible"] is True

    def test_ineligible_unspecified_profession(self):
        result = check_44ada_eligibility(20_00_000, "trader")
        assert result["eligible"] is False

    def test_ineligible_over_receipts_limit(self):
        result = check_44ada_eligibility(80_00_000, "medical", cash_receipts=0)
        assert result["eligible"] is False

    def test_50_lakh_limit_applies_when_cash_heavy(self):
        """44ADA's 75 lakh ceiling also requires cash receipts of 5% or less;
        otherwise the limit is 50 lakh."""
        cash_heavy = check_44ada_eligibility(60_00_000, "medical", cash_receipts=10_00_000)
        assert cash_heavy["eligible"] is False
        mostly_digital = check_44ada_eligibility(60_00_000, "medical", cash_receipts=1_00_000)
        assert mostly_digital["eligible"] is True


class TestPresumptiveIncomeComputation:
    def test_44ad_digital_and_cash_mix(self):
        income = compute_presumptive_income_44ad(digital_receipts=40_00_000, cash_receipts=10_00_000)
        assert income == pytest.approx(40_00_000 * 0.06 + 10_00_000 * 0.08)

    def test_44ada_flat_fifty_percent(self):
        income = compute_presumptive_income_44ada(gross_receipts=20_00_000)
        assert income == pytest.approx(10_00_000)


class TestBusinessTaxComputation:
    def test_old_regime_applies_chapter_via_deductions(self):
        result = compute_business_tax_old_regime(
            business_income=6_00_000,
            deductions={"total_80c": 1_50_000},
            tds_paid=0,
        )
        assert result["total_deductions"] == pytest.approx(1_50_000)
        assert result["taxable_income"] == pytest.approx(4_50_000)
        assert result["total_tax_liability"] == pytest.approx(0.0)  # rebate wipes it out

    def test_new_regime_no_chapter_via_deductions(self):
        result = compute_business_tax_new_regime(business_income=6_00_000, tds_paid=0)
        assert result["total_deductions"] == 0.0
        assert result["taxable_income"] == pytest.approx(6_00_000)
        assert result["total_tax_liability"] == pytest.approx(0.0)  # within new regime rebate limit

    def test_net_payable_accounts_for_advance_tax(self):
        result = compute_business_tax_old_regime(
            business_income=10_00_000,
            deductions={},
            tds_paid=0,
            advance_tax=20_000,
        )
        assert result["net_payable_or_refund"] == pytest.approx(result["total_tax_liability"] - 20_000)
