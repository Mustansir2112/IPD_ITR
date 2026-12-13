import pytest

from tax.slabs import (
    apply_cess,
    apply_rebate_87a,
    calculate_new_regime_tax,
    calculate_old_regime_tax,
    get_marginal_rate_old,
)


class TestOldRegimeSlabs:
    def test_within_nil_slab(self):
        assert calculate_old_regime_tax(250_000) == 0.0

    def test_below_nil_slab(self):
        assert calculate_old_regime_tax(0) == 0.0
        assert calculate_old_regime_tax(100_000) == 0.0

    def test_five_percent_slab_boundary(self):
        assert calculate_old_regime_tax(500_000) == pytest.approx(12_500)

    def test_mid_twenty_percent_slab(self):
        assert calculate_old_regime_tax(800_000) == pytest.approx(72_500)

    def test_ten_lakh_boundary(self):
        assert calculate_old_regime_tax(10_00_000) == pytest.approx(1_12_500)

    def test_thirty_percent_slab(self):
        assert calculate_old_regime_tax(15_00_000) == pytest.approx(2_62_500)


class TestNewRegimeSlabs:
    """Finance Act 2025 boundaries. Each figure is the cumulative tax at the
    top of that band, added up by hand from the bands below it."""

    def test_within_nil_slab(self):
        assert calculate_new_regime_tax(4_00_000) == 0.0

    def test_five_percent_boundary(self):
        # 5% of 4,00,000
        assert calculate_new_regime_tax(8_00_000) == pytest.approx(20_000)

    def test_ten_percent_boundary(self):
        # 20,000 + 10% of 4,00,000
        assert calculate_new_regime_tax(12_00_000) == pytest.approx(60_000)

    def test_fifteen_percent_boundary(self):
        # 60,000 + 15% of 4,00,000
        assert calculate_new_regime_tax(16_00_000) == pytest.approx(1_20_000)

    def test_twenty_percent_boundary(self):
        # 1,20,000 + 20% of 4,00,000
        assert calculate_new_regime_tax(20_00_000) == pytest.approx(2_00_000)

    def test_twenty_five_percent_band_exists(self):
        """A band that did not exist before FY 2025-26: the rate used to jump
        straight from 20% to 30% at 15,00,000."""
        # 2,00,000 + 25% of 4,00,000
        assert calculate_new_regime_tax(24_00_000) == pytest.approx(3_00_000)

    def test_thirty_percent_slab(self):
        # 3,00,000 + 30% of 1,00,000
        assert calculate_new_regime_tax(25_00_000) == pytest.approx(3_30_000)


class TestRebate87A:
    def test_old_regime_full_rebate(self):
        tax = calculate_old_regime_tax(5_00_000)
        assert apply_rebate_87a(tax, 5_00_000, "old") == 0.0

    def test_old_regime_no_rebate_above_limit(self):
        tax = calculate_old_regime_tax(5_00_001)
        assert apply_rebate_87a(tax, 5_00_001, "old") == pytest.approx(tax)

    def test_new_regime_full_rebate(self):
        tax = calculate_new_regime_tax(12_00_000)
        assert apply_rebate_87a(tax, 12_00_000, "new") == 0.0

    def test_new_regime_marginal_relief_just_above_the_limit(self):
        """One rupee over 12,00,000 must not cost 60,000 in tax. Marginal relief
        caps the liability at the amount by which income exceeds the threshold,
        so a rupee of extra income costs a rupee of tax."""
        tax = calculate_new_regime_tax(12_00_001)
        assert apply_rebate_87a(tax, 12_00_001, "new") == pytest.approx(1)

    def test_new_regime_marginal_relief_runs_out(self):
        """Relief only bridges the step. By about 12,70,600 ordinary tax is
        the smaller figure and is charged in full."""
        tax = calculate_new_regime_tax(13_00_000)
        assert apply_rebate_87a(tax, 13_00_000, "new") == pytest.approx(tax)

    def test_old_regime_has_no_marginal_relief(self):
        """The old regime's 5,00,000 rebate is a genuine cliff -- which is why
        n10_optimize advises taxpayers sitting just above it."""
        tax = calculate_old_regime_tax(5_00_001)
        assert apply_rebate_87a(tax, 5_00_001, "old") == pytest.approx(tax)

    def test_unknown_regime_raises(self):
        with pytest.raises(ValueError):
            apply_rebate_87a(1000, 500_000, "flat")


class TestCess:
    def test_four_percent_cess(self):
        assert apply_cess(1_00_000) == pytest.approx(1_04_000)

    def test_zero_tax_zero_cess(self):
        assert apply_cess(0) == 0.0


class TestMarginalRateOld:
    def test_nil_slab(self):
        assert get_marginal_rate_old(1_00_000) == 0.0

    def test_five_percent_slab(self):
        assert get_marginal_rate_old(3_00_000) == 0.05

    def test_twenty_percent_slab(self):
        assert get_marginal_rate_old(7_00_000) == 0.20

    def test_thirty_percent_slab(self):
        assert get_marginal_rate_old(15_00_000) == 0.30
