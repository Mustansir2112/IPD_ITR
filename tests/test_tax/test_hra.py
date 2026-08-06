import pytest

from tax.hra import calculate_hra_exemption, is_metro


class TestIsMetro:
    def test_metro_cities(self):
        for city in ["Mumbai", "Delhi", "Kolkata", "Chennai", "  chennai  "]:
            assert is_metro(city) is True

    def test_non_metro_cities(self):
        for city in ["Bangalore", "Pune", "Hyderabad", "Ahmedabad", "Jaipur", ""]:
            assert is_metro(city) is False

    def test_none_city(self):
        assert is_metro(None) is False


class TestHraExemption:
    def test_metro_scenario(self):
        result = calculate_hra_exemption(
            basic_annual=4_00_000,
            hra_received_annual=1_20_000,
            rent_paid_annual=2_40_000,
            city_type="metro",
        )
        assert result == pytest.approx(1_20_000)

    def test_non_metro_scenario(self):
        result = calculate_hra_exemption(
            basic_annual=4_00_000,
            hra_received_annual=80_000,
            rent_paid_annual=1_80_000,
            city_type="non-metro",
        )
        assert result == pytest.approx(80_000)

    def test_zero_rent_paid(self):
        result = calculate_hra_exemption(
            basic_annual=4_00_000,
            hra_received_annual=1_00_000,
            rent_paid_annual=0,
            city_type="metro",
        )
        assert result == 0.0

    def test_zero_hra_received(self):
        result = calculate_hra_exemption(
            basic_annual=4_00_000,
            hra_received_annual=0,
            rent_paid_annual=2_00_000,
            city_type="metro",
        )
        assert result == 0.0

    def test_rent_below_ten_percent_of_basic_gives_zero_condition_two(self):
        # rent_paid - 10% of basic goes negative -> condition_2 floors at 0
        result = calculate_hra_exemption(
            basic_annual=4_00_000,
            hra_received_annual=1_00_000,
            rent_paid_annual=30_000,
            city_type="metro",
        )
        assert result == 0.0
