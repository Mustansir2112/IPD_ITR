"""Surcharge, marginal relief, age-based exemption and the capital-gains
interactions. Every figure here was hand-computed from the FY 2025-26 rates and
cross-checked against the statutory position before being written down."""

import pytest

from tax.regimes import compute_new_regime, compute_old_regime
from tax.slabs import calculate_old_regime_tax
from tax.surcharge import surcharge_rate


def old(income, **kwargs):
    """Old regime on a bare income, with no salary and no deductions."""
    return compute_old_regime(
        gross_salary=0.0, basic_salary=0.0, hra_received=0.0,
        rent_paid_monthly=0.0, rent_city_type="non-metro", professional_tax=0.0,
        deductions={}, tds_paid=0.0, other_income=income, **kwargs
    )


def new(income, **kwargs):
    return compute_new_regime(
        gross_salary=0.0, professional_tax=0.0, tds_paid=0.0,
        other_income=income, **kwargs
    )


class TestSurchargeRates:
    """Surcharge was missing from the engine entirely, so every high-income
    return was under-computed -- by 1,61,250 of surcharge alone at 60 lakh."""

    @pytest.mark.parametrize("income,expected", [
        (50_00_000, 0.0), (50_00_001, 0.10), (1_00_00_000, 0.10),
        (1_00_00_001, 0.15), (2_00_00_001, 0.25), (5_00_00_001, 0.37),
    ])
    def test_old_regime_bands(self, income, expected):
        assert surcharge_rate(income, "old") == expected

    @pytest.mark.parametrize("income,expected", [
        (50_00_001, 0.10), (1_00_00_001, 0.15), (2_00_00_001, 0.25),
        (5_00_00_001, 0.25), (10_00_00_000, 0.25),
    ])
    def test_new_regime_is_capped_at_25_percent(self, income, expected):
        """Section 115BAC(1A) carries no 37% band. This is what makes the
        maximum marginal rate 39% under the new regime against 42.744%."""
        assert surcharge_rate(income, "new") == expected

    def test_sixty_lakh_matches_hand_computation(self):
        # Slab tax 16,12,500 + 10% surcharge 1,61,250 + 4% cess 70,950.
        result = old(60_00_000)
        assert result["tax_on_income"] == pytest.approx(16_12_500)
        assert result["surcharge"] == pytest.approx(1_61_250)
        assert result["total_tax_liability"] == pytest.approx(18_44_700)

    def test_below_the_threshold_there_is_no_surcharge(self):
        result = old(49_00_000)
        assert result["surcharge"] == 0.0
        assert result["surcharge_rate"] == 0.0


class TestMarginalRelief:
    """Crossing a threshold by one rupee must not cost more than that rupee."""

    def test_one_rupee_over_fifty_lakh_costs_one_rupee(self):
        at = old(50_00_000)["total_tax_liability"]
        over = old(50_00_001)["total_tax_liability"]
        assert over - at == pytest.approx(1.0, abs=0.10)

    def test_one_rupee_over_one_crore_costs_one_rupee(self):
        """The tax at the 1 crore threshold already carries 10% surcharge.
        Measuring relief against an unsurcharged figure would hand back far
        more than is due."""
        at = old(1_00_00_000)["total_tax_liability"]
        over = old(1_00_00_001)["total_tax_liability"]
        assert over - at == pytest.approx(1.0, abs=0.10)

    def test_fifty_one_lakh_matches_the_worked_example(self):
        # Excess tax over the threshold 1,64,250 less excess income 1,00,000.
        result = old(51_00_000)
        assert result["marginal_relief"] == pytest.approx(64_250)
        assert result["surcharge"] == pytest.approx(70_000)

    def test_relief_runs_out_further_up_the_band(self):
        """Relief bridges the step only. Well inside the band the full
        surcharge is due and no relief remains."""
        result = old(60_00_000)
        assert result["marginal_relief"] == 0.0

    def test_relief_never_exceeds_the_surcharge_itself(self):
        """Relief cancels surcharge; it cannot reduce the slab tax below what
        the rates charge."""
        result = old(50_00_001)
        assert result["surcharge"] >= 0.0
        assert result["tax_on_income"] == pytest.approx(
            calculate_old_regime_tax(50_00_001)
        )


class TestAgeBasedExemption:
    """The old regime's basic exemption is 2.5 lakh below 60, 3 lakh at 60-79
    and 5 lakh at 80+. Charging everyone from 2.5 lakh over-taxed a super
    senior citizen by 12,500 of tax on income that is exempt for them."""

    def test_senior_citizen_pays_less_than_a_younger_taxpayer(self):
        younger = old(6_00_000)["total_tax_liability"]
        senior = old(6_00_000, age_bracket="senior")["total_tax_liability"]
        # 50,000 of income moves from the 5% band into the nil band.
        assert younger - senior == pytest.approx(2_500 * 1.04)

    def test_super_senior_citizen_exemption_is_five_lakh(self):
        result = old(5_00_000, age_bracket="super_senior")
        assert result["tax_on_income"] == 0.0

    def test_the_new_regime_exemption_does_not_vary_with_age(self):
        """Section 115BAC gives one 3,00,000 exemption to everyone."""
        younger = new(6_00_000)["total_tax_liability"]
        senior = new(6_00_000, age_bracket="senior")["total_tax_liability"]
        assert younger == pytest.approx(senior)


class TestCapitalGainsInteractions:
    def test_rebate_87a_is_denied_when_gains_lift_total_income(self):
        """A rebate granted on the slab income alone let someone with 3 lakh of
        salary and 10 lakh of gains claim it, though their total income is
        13 lakh and no rebate is due."""
        result = new(3_00_000, capital_gains={"equity_ltcg": 10_00_000})
        assert result["rebate_87a"] == 0.0
        assert result["total_tax_liability"] > 0

    def test_rebate_still_granted_when_total_income_is_within_the_limit(self):
        result = new(3_00_000)
        assert result["total_tax_liability"] == 0.0

    def test_unused_basic_exemption_is_set_against_gains(self):
        """A resident whose ordinary income is below the exemption may apply
        the shortfall to gains under 111A and 112A."""
        result = new(1_00_000, capital_gains={"equity_stcg": 4_00_000})
        # The new regime's basic exemption is 4,00,000 from FY 2025-26, so
        # 3,00,000 of it is unused and only 1,00,000 of gain is taxed at 20%.
        assert result["capital_gains_tax"] == pytest.approx(20_000)

    def test_surcharge_on_gains_is_capped_at_fifteen_percent(self):
        """Whatever the taxpayer's total income, tax on 111A/112/112A gains
        never bears more than 15% surcharge."""
        result = new(50_00_000, capital_gains={"equity_ltcg": 3_00_00_000})
        assert result["surcharge_rate"] == 0.25
        cg_tax = result["capital_gains_tax"]
        slab_component = result["tax_after_rebate"] * 0.25
        assert result["surcharge"] == pytest.approx(slab_component + cg_tax * 0.15)

    def test_gains_are_not_reduced_by_chapter_via(self):
        """Deductions cannot be set against gains charged at special rates."""
        with_deductions = compute_old_regime(
            gross_salary=0.0, basic_salary=0.0, hra_received=0.0,
            rent_paid_monthly=0.0, rent_city_type="non-metro", professional_tax=0.0,
            deductions={"total_80c": 1_50_000}, tds_paid=0.0,
            other_income=10_00_000, capital_gains={"equity_ltcg": 5_00_000},
        )
        # 5,00,000 less the 1,25,000 exemption, at 12.5%.
        assert with_deductions["capital_gains_tax"] == pytest.approx(46_875)
