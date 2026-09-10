import pytest

from tax.deductions import compute_chapter_via_deductions
from tax.regimes import compute_old_regime


class TestStandardDeductionIsLimitedToSalary:
    """Section 16(ia) allows the LOWER of the cap and the salary. Deducting a
    flat 50,000 from a 30,000 salary invented a 20,000 loss that was then set
    against other income, and gave a business taxpayer with no salary at all a
    standard deduction against their profits."""

    def test_a_small_salary_gets_only_its_own_value(self):
        from tax.deductions import standard_deduction_allowed
        assert standard_deduction_allowed(30_000, 50_000) == pytest.approx(30_000)

    def test_a_normal_salary_gets_the_full_cap(self):
        from tax.deductions import standard_deduction_allowed
        assert standard_deduction_allowed(8_00_000, 50_000) == pytest.approx(50_000)

    def test_no_salary_gets_nothing(self):
        from tax.deductions import standard_deduction_allowed
        assert standard_deduction_allowed(0, 75_000) == 0.0


class TestEmployerNPS80CCD2:
    """The only Chapter VI-A deduction the new regime allows. Leaving it out
    over-taxed every employee whose employer contributes to their NPS."""

    def test_new_regime_allows_fourteen_percent_of_salary(self):
        from tax.deductions import compute_80ccd_2
        assert compute_80ccd_2(2_00_000, 10_00_000, "new") == pytest.approx(1_40_000)

    def test_old_regime_allows_ten_percent_for_a_private_employee(self):
        from tax.deductions import compute_80ccd_2
        assert compute_80ccd_2(2_00_000, 10_00_000, "old") == pytest.approx(1_00_000)

    def test_old_regime_allows_fourteen_percent_for_a_government_employee(self):
        from tax.deductions import compute_80ccd_2
        assert compute_80ccd_2(
            2_00_000, 10_00_000, "old", government_employee=True
        ) == pytest.approx(1_40_000)

    def test_a_contribution_below_the_ceiling_is_allowed_in_full(self):
        from tax.deductions import compute_80ccd_2
        assert compute_80ccd_2(50_000, 10_00_000, "new") == pytest.approx(50_000)


class TestInterestAndEducationLoanDeductions:
    def test_80tta_caps_savings_interest_at_ten_thousand(self):
        result = compute_chapter_via_deductions({"savings_interest": 18_000})
        assert result["interest_deduction"] == pytest.approx(10_000)
        assert result["interest_section"] == "80TTA"

    def test_a_senior_citizen_gets_80ttb_on_deposits_too(self):
        result = compute_chapter_via_deductions({
            "savings_interest": 12_000, "deposit_interest": 60_000,
            "self_senior_citizen": True,
        })
        assert result["interest_deduction"] == pytest.approx(50_000)
        assert result["interest_section"] == "80TTB"

    def test_education_loan_interest_is_deducted_in_full(self):
        """Section 80E has no monetary cap. It was being collected by the
        discovery conversation and then read by nothing at all."""
        result = compute_chapter_via_deductions({"education_loan_interest": 90_000})
        assert result["education_loan_interest"] == pytest.approx(90_000)
        assert result["total"] == pytest.approx(90_000)


class TestProfessionalTaxCap:
    def test_professional_tax_above_the_constitutional_cap_is_trimmed(self):
        """Article 276(2) bars a state from levying more than 2,500 a year, so
        a larger figure is a misread payslip rather than a claim."""
        result = compute_old_regime(
            gross_salary=10_00_000, basic_salary=5_00_000, hra_received=0,
            rent_paid_monthly=0, rent_city_type="non-metro",
            professional_tax=25_000, deductions={}, tds_paid=0,
        )
        assert result["professional_tax"] == pytest.approx(2_500)
