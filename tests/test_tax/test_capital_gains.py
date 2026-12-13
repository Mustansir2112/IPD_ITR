"""FY 2025-26 capital gains, which the Finance (No. 2) Act 2024 split in two on
23 July 2024. Every expected figure here is hand-computed from the statutory
rates for the relevant side of that date."""

import pytest

from tax.capital_gains import (
    compute_total_capital_gains_tax,
    date_is_before_change,
    normalise_capital_gains,
)


def tax_on(gains, **kwargs):
    return compute_total_capital_gains_tax(gains, **kwargs)["total_capital_gains_tax"]


class TestTheDateBoundary:
    def test_22_july_is_the_old_regime(self):
        assert date_is_before_change("2024-07-22") is True

    def test_23_july_itself_is_the_new_regime(self):
        """The amended rates apply ON 23 July, not from the day after."""
        assert date_is_before_change("2024-07-23") is False

    def test_a_missing_or_unreadable_date_is_treated_as_the_new_regime(self):
        assert date_is_before_change(None) is False
        assert date_is_before_change("not a date") is False


class TestEquityShortTermRates:
    """Section 111A is a flat 20% across the whole of FY 2025-26."""

    def test_the_rate_is_twenty_percent(self):
        assert tax_on({"equity_stcg_from_23jul": 4_00_000}) == pytest.approx(80_000)

    def test_a_split_statement_gives_the_same_answer_as_an_unsplit_one(self):
        """A broker may still print the FY 2024-25 split columns. Within
        FY 2025-26 both sides carry 20%, so the layout cannot change the tax."""
        split = tax_on({"equity_stcg_before_23jul": 2_00_000,
                        "equity_stcg_from_23jul": 2_00_000})
        unsplit = tax_on({"equity_stcg": 4_00_000})
        assert split == unsplit == pytest.approx(80_000)

    def test_an_unsplit_figure_falls_back_to_the_higher_rate(self):
        """An unknown date must over-state rather than under-state the tax,
        and the taxpayer is warned that the assumption was made."""
        computed = compute_total_capital_gains_tax({"equity_stcg": 4_00_000})
        assert computed["total_capital_gains_tax"] == pytest.approx(80_000)
        assert computed["dates_assumed"] is True

    def test_a_split_figure_raises_no_assumption_warning(self):
        computed = compute_total_capital_gains_tax(
            {"equity_stcg_before_23jul": 4_00_000}
        )
        assert computed["dates_assumed"] is False


class TestEquityLongTermExemptionIsAnnual:
    """Section 112A allows ONE threshold of 1,25,000 for the whole year.
    Computing the two halves independently would grant it twice."""

    def test_the_rate_is_twelve_and_a_half_percent(self):
        assert tax_on({"equity_ltcg_from_23jul": 5_00_000}) == pytest.approx(46_875)

    def test_the_threshold_is_not_given_twice_when_gains_straddle_the_date(self):
        computed = compute_total_capital_gains_tax({
            "equity_ltcg_before_23jul": 3_00_000,
            "equity_ltcg_from_23jul": 3_00_000,
        })
        assert computed["section_112a_exemption_used"] == pytest.approx(1_25_000)

    def test_the_threshold_is_applied_once_across_a_split_statement(self):
        """6,00,000 of gains less one 1,25,000 threshold, all at 12.5%."""
        computed = compute_total_capital_gains_tax({
            "equity_ltcg_before_23jul": 3_00_000,
            "equity_ltcg_from_23jul": 3_00_000,
        })
        assert computed["total_capital_gains_tax"] == pytest.approx(4_75_000 * 0.125)

    def test_gains_below_the_threshold_are_not_taxed(self):
        assert tax_on({"equity_ltcg_from_23jul": 1_00_000}) == 0.0


class TestPropertyIndexationOption:
    """Land or buildings acquired before 23 July 2024 and sold on or after it
    keep the option of 20% with indexation where that is cheaper. It is open
    only to a resident individual or HUF."""

    def test_the_cheaper_of_the_two_computations_is_charged(self):
        computed = compute_total_capital_gains_tax({
            "property_ltcg_from_23jul": 20_00_000,          # 12.5% -> 2,50,000
            "property_ltcg_from_23jul_indexed": 8_00_000,   # 20%   -> 1,60,000
            "property_acquired_before_23jul": True,
        })
        assert computed["total_capital_gains_tax"] == pytest.approx(1_60_000)
        assert computed["indexation_option_used"] is True

    def test_the_option_is_ignored_when_it_is_dearer(self):
        computed = compute_total_capital_gains_tax({
            "property_ltcg_from_23jul": 20_00_000,           # 12.5% -> 2,50,000
            "property_ltcg_from_23jul_indexed": 18_00_000,   # 20%   -> 3,60,000
            "property_acquired_before_23jul": True,
        })
        assert computed["total_capital_gains_tax"] == pytest.approx(2_50_000)
        assert computed["indexation_option_used"] is False

    def test_property_acquired_after_the_change_gets_no_option(self):
        computed = compute_total_capital_gains_tax({
            "property_ltcg_from_23jul": 20_00_000,
            "property_ltcg_from_23jul_indexed": 8_00_000,
            "property_acquired_before_23jul": False,
        })
        assert computed["total_capital_gains_tax"] == pytest.approx(2_50_000)

    def test_a_non_resident_gets_no_option(self):
        computed = compute_total_capital_gains_tax(
            {
                "property_ltcg_from_23jul": 20_00_000,
                "property_ltcg_from_23jul_indexed": 8_00_000,
                "property_acquired_before_23jul": True,
            },
            resident_individual=False,
        )
        assert computed["total_capital_gains_tax"] == pytest.approx(2_50_000)

    def test_property_without_the_indexed_figure_is_twelve_and_a_half_percent(self):
        """With no indexed computation supplied there is nothing to compare,
        so the post-amendment rate stands."""
        assert tax_on({"property_ltcg_from_23jul": 10_00_000}) == pytest.approx(1_25_000)


class TestNormalisation:
    def test_an_acquisition_date_decides_the_indexation_option(self):
        cleaned = normalise_capital_gains({
            "property_acquisition_date": "2015-03-10",
            "property_ltcg_from_23jul": 20_00_000,
        })
        assert cleaned["property_acquired_before_23jul"] is True

    def test_a_recent_acquisition_closes_the_option(self):
        cleaned = normalise_capital_gains({
            "property_acquisition_date": "2025-01-05",
            "property_ltcg_from_23jul": 20_00_000,
        })
        assert cleaned["property_acquired_before_23jul"] is False

    def test_scorer_bookkeeping_is_not_treated_as_a_gain(self):
        cleaned = normalise_capital_gains({
            "equity_stcg_from_23jul": 1_00_000,
            "extraction_confidence": 0.9,
            "field_flags": {"equity_stcg_from_23jul": "ok"},
            "plausibility_issues": [],
        })
        assert "extraction_confidence" not in cleaned
        assert cleaned["equity_stcg_from_23jul"] == pytest.approx(1_00_000)

    def test_dates_do_not_become_zero_amounts(self):
        """Coercing every field with a numeric helper turned a date into 0.0."""
        cleaned = normalise_capital_gains({"property_sale_date": "2024-09-01"})
        assert "property_sale_date" not in cleaned

    def test_string_amounts_are_coerced(self):
        cleaned = normalise_capital_gains({"equity_stcg_from_23jul": "4,00,000"})
        assert cleaned["equity_stcg_from_23jul"] == pytest.approx(4_00_000)


class TestBasicExemptionAgainstGains:
    def test_unused_exemption_is_spent_on_the_dearest_gain(self):
        """A 20% short-term gain is relieved before a 12.5% long-term one."""
        computed = compute_total_capital_gains_tax(
            {"equity_stcg_from_23jul": 2_00_000, "property_ltcg_from_23jul": 2_00_000},
            basic_exemption_available=1_00_000,
        )
        # 1,00,000 at 20% plus 2,00,000 at 12.5%.
        assert computed["total_capital_gains_tax"] == pytest.approx(20_000 + 25_000)
        assert computed["basic_exemption_used"] == pytest.approx(1_00_000)

    def test_total_gains_reflect_what_remains_taxable(self):
        """The surcharge base is the gains left after both reliefs."""
        computed = compute_total_capital_gains_tax(
            {"equity_ltcg_from_23jul": 5_00_000}, basic_exemption_available=50_000
        )
        assert computed["total_gains"] == pytest.approx(5_00_000 - 1_25_000 - 50_000)


class TestGainsTaxedAtSlabRates:
    """Short-term gains outside section 111A, and gains on a specified mutual
    fund under section 50AA, are ordinary income. All three fields were being
    extracted and then read by nothing at all, so five lakh of property gain
    produced no tax whatsoever."""

    def test_property_short_term_gain_joins_total_income(self):
        from tax.capital_gains import slab_taxed_gains
        assert slab_taxed_gains({"property_stcg": 5_00_000}) == pytest.approx(5_00_000)

    def test_debt_fund_short_term_gain_joins_total_income(self):
        from tax.capital_gains import slab_taxed_gains
        assert slab_taxed_gains({"debt_stcg": 5_00_000}) == pytest.approx(5_00_000)

    def test_equity_gains_are_not_slab_taxed(self):
        """Those carry their own rates and must not be counted twice."""
        from tax.capital_gains import slab_taxed_gains
        assert slab_taxed_gains({
            "equity_stcg_from_23jul": 5_00_000, "equity_ltcg_from_23jul": 5_00_000,
        }) == 0.0

    def test_slab_gains_reach_gross_total_income(self):
        from tax.regimes import compute_new_regime
        result = compute_new_regime(
            gross_salary=0.0, professional_tax=0.0, tds_paid=0.0,
            other_income=12_00_000, capital_gains={"property_stcg": 5_00_000},
        )
        # 17,00,000 taxable: 20,000 + 40,000 + 60,000 + 20% of 1,00,000,
        # which is 1,40,000, plus 4% cess. Chosen above the 12,00,000 rebate
        # ceiling so the gain actually changes the bill.
        assert result["gross_total_income"] == pytest.approx(17_00_000)
        assert result["total_tax_liability"] == pytest.approx(1_45_600)

    def test_slab_gains_are_reduced_by_chapter_via(self):
        """Unlike 111A and 112A gains, these DO attract Chapter VI-A."""
        from tax.regimes import compute_old_regime
        result = compute_old_regime(
            gross_salary=0.0, basic_salary=0.0, hra_received=0.0,
            rent_paid_monthly=0.0, rent_city_type="non-metro", professional_tax=0.0,
            deductions={"total_80c": 1_50_000}, tds_paid=0.0,
            other_income=6_00_000, capital_gains={"debt_stcg": 5_00_000},
        )
        assert result["taxable_income"] == pytest.approx(9_50_000)


class TestDebtLongTermGains:
    """Section 112, 12.5% without indexation across FY 2025-26."""

    def test_the_rate_is_twelve_and_a_half_percent(self):
        assert tax_on({"debt_ltcg_from_23jul": 5_00_000}) == pytest.approx(62_500)

    def test_an_unsplit_debt_gain_warns_like_the_others(self):
        computed = compute_total_capital_gains_tax({"debt_ltcg": 5_00_000})
        assert computed["total_capital_gains_tax"] == pytest.approx(62_500)
        assert computed["dates_assumed"] is True

    def test_debt_gains_do_not_consume_the_112a_threshold(self):
        """The 1,25,000 allowance belongs to listed equity under 112A alone."""
        computed = compute_total_capital_gains_tax({"debt_ltcg_from_23jul": 1_00_000})
        assert computed["section_112a_exemption_used"] == 0.0
        assert computed["total_capital_gains_tax"] == pytest.approx(12_500)
