import pytest

from tax.regimes import compute_new_regime, compute_old_regime


class TestScenarioASalariedWithDeductions:
    """gross=8,00,000 | basic=4,00,000 | HRA=1,00,000 | rent=20,000/mo metro
    80C=1,20,000 | 80D=15,000 | 26AS TDS=5,000."""

    deductions = {
        "total_80c": 1_20_000,
        "nps_additional": 0,
        "health_insurance_self": 15_000,
        "health_insurance_parents": 0,
        "parents_senior_citizen": False,
        "home_loan_interest": 0,
        "donations_80g": 0,
    }

    def test_old_regime_just_misses_the_87a_rebate_ceiling(self):
        result = compute_old_regime(
            gross_salary=8_00_000,
            basic_salary=4_00_000,
            hra_received=1_00_000,
            rent_paid_monthly=20_000,
            rent_city_type="metro",
            professional_tax=0,
            deductions=self.deductions,
            tds_paid=5_000,
        )
        # 8,00,000 - 1,00,000 HRA exemption - 50,000 standard deduction
        #   = 6,50,000, less 1,20,000 (80C) + 15,000 (80D) = 5,15,000 taxable.
        # 15,000 over the 5,00,000 rebate ceiling, so 87A does not apply --
        # a further 15,000 of 80C would have made this taxpayer's bill zero.
        assert result["taxable_income"] == pytest.approx(5_15_000)
        assert result["total_tax_liability"] == pytest.approx(16_120)
        assert result["net_payable_or_refund"] == pytest.approx(11_120)

    def test_new_regime_has_no_rebate_and_owes_tax(self):
        result = compute_new_regime(
            gross_salary=8_00_000,
            professional_tax=0,
            tds_paid=5_000,
        )
        assert result["taxable_income"] == pytest.approx(7_25_000)
        assert result["total_tax_liability"] == pytest.approx(23_400)
        assert result["net_payable_or_refund"] == pytest.approx(18_400)

    def test_old_regime_beats_new_regime_here(self):
        old = compute_old_regime(
            gross_salary=8_00_000, basic_salary=4_00_000, hra_received=1_00_000,
            rent_paid_monthly=20_000, rent_city_type="metro", professional_tax=0,
            deductions=self.deductions, tds_paid=5_000,
        )
        new = compute_new_regime(gross_salary=8_00_000, professional_tax=0, tds_paid=5_000)
        assert old["total_tax_liability"] < new["total_tax_liability"]


class TestScenarioBHighEarnerNoDeductions:
    """gross=15,00,000 | no deductions | TDS=2,00,000."""

    def test_old_regime_no_rebate(self):
        result = compute_old_regime(
            gross_salary=15_00_000,
            basic_salary=0,
            hra_received=0,
            rent_paid_monthly=0,
            rent_city_type="non-metro",
            professional_tax=0,
            deductions={},
            tds_paid=2_00_000,
        )
        # gross_total_income = 15,00,000 - 50,000 old-regime std ded = 14,50,000
        assert result["taxable_income"] == pytest.approx(14_50_000)
        assert result["total_tax_liability"] == pytest.approx(2_57_400)
        assert result["net_payable_or_refund"] == pytest.approx(57_400)

    def test_new_regime_is_better_here(self):
        old = compute_old_regime(
            gross_salary=15_00_000, basic_salary=0, hra_received=0, rent_paid_monthly=0,
            rent_city_type="non-metro", professional_tax=0, deductions={}, tds_paid=2_00_000,
        )
        new = compute_new_regime(gross_salary=15_00_000, professional_tax=0, tds_paid=2_00_000)
        assert new["total_tax_liability"] == pytest.approx(1_30_000)
        assert new["net_payable_or_refund"] == pytest.approx(-70_000)
        assert new["total_tax_liability"] < old["total_tax_liability"]


class TestDeductionCapping:
    def test_80c_capped_at_max(self):
        result = compute_old_regime(
            gross_salary=20_00_000, basic_salary=0, hra_received=0, rent_paid_monthly=0,
            rent_city_type="non-metro", professional_tax=0,
            deductions={"total_80c": 5_00_000}, tds_paid=0,
        )
        expected_gross_total_income = 20_00_000 - 50_000  # old-regime std ded
        assert result["total_deductions"] == pytest.approx(1_50_000)
        assert result["taxable_income"] == pytest.approx(expected_gross_total_income - 1_50_000)

    def test_senior_citizen_80d_cap_applied(self):
        result_senior = compute_old_regime(
            gross_salary=10_00_000, basic_salary=0, hra_received=0, rent_paid_monthly=0,
            rent_city_type="non-metro", professional_tax=0,
            deductions={"health_insurance_parents": 60_000, "parents_senior_citizen": True},
            tds_paid=0,
        )
        result_non_senior = compute_old_regime(
            gross_salary=10_00_000, basic_salary=0, hra_received=0, rent_paid_monthly=0,
            rent_city_type="non-metro", professional_tax=0,
            deductions={"health_insurance_parents": 60_000, "parents_senior_citizen": False},
            tds_paid=0,
        )
        assert result_senior["total_deductions"] == pytest.approx(50_000)
        assert result_non_senior["total_deductions"] == pytest.approx(25_000)


class TestStandardDeduction:
    """Finance (No. 2) Act 2024 raised the standard deduction to 75,000 for
    the NEW regime only. The old regime stays at 50,000. Guarding the two
    values separately because using 75,000 for both silently under-taxes
    every old-regime return."""

    def test_old_regime_uses_50000(self):
        result = compute_old_regime(
            gross_salary=10_00_000, basic_salary=0, hra_received=0, rent_paid_monthly=0,
            rent_city_type="non-metro", professional_tax=0, deductions={}, tds_paid=0,
        )
        assert result["gross_total_income"] == pytest.approx(9_50_000)

    def test_new_regime_uses_75000(self):
        result = compute_new_regime(gross_salary=10_00_000, professional_tax=0, tds_paid=0)
        assert result["gross_total_income"] == pytest.approx(9_25_000)
        # The standard deduction is a section 16 deduction from salary, so it
        # is already inside gross_total_income and is reported on its own line.
        # total_deductions now means Chapter VI-A alone, in both regimes, so
        # that taxable_income == gross_total_income - total_deductions holds
        # either way. It used to mean one thing under old and another under new.
        assert result["standard_deduction"] == pytest.approx(75_000)
        assert result["total_deductions"] == pytest.approx(0)
        assert result["taxable_income"] == pytest.approx(9_25_000)

    def test_the_two_regimes_do_not_share_one_value(self):
        old = compute_old_regime(
            gross_salary=10_00_000, basic_salary=0, hra_received=0, rent_paid_monthly=0,
            rent_city_type="non-metro", professional_tax=0, deductions={}, tds_paid=0,
        )
        new = compute_new_regime(gross_salary=10_00_000, professional_tax=0, tds_paid=0)
        assert old["gross_total_income"] - new["gross_total_income"] == pytest.approx(25_000)


class TestZeroIncomeEdgeCase:
    def test_negative_taxable_income_floors_at_zero(self):
        result = compute_old_regime(
            gross_salary=50_000, basic_salary=0, hra_received=0, rent_paid_monthly=0,
            rent_city_type="non-metro", professional_tax=0, deductions={}, tds_paid=0,
        )
        assert result["taxable_income"] == 0.0
        assert result["total_tax_liability"] == 0.0
        assert result["net_payable_or_refund"] == 0.0
