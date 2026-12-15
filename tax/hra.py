from tax.policies import LEGACY, Policy

METRO_CITIES = set(LEGACY.cities)
METRO_RATE = 0.50
NON_METRO_RATE = 0.40


def is_metro(city_name: str | None, policy: Policy = LEGACY) -> bool:
    city = (city_name or "").strip().title()
    return ("Bengaluru" if city == "Bangalore" else city) in policy.cities


def calculate_hra_exemption(
    basic_annual: float,
    hra_received_annual: float,
    rent_paid_annual: float,
    city_type: str,
) -> float:
    if not hra_received_annual or not rent_paid_annual:
        return 0.0

    condition_1 = hra_received_annual
    condition_2 = max(0.0, rent_paid_annual - 0.10 * basic_annual)
    rate = METRO_RATE if city_type == "metro" else NON_METRO_RATE
    condition_3 = rate * basic_annual

    return min(condition_1, condition_2, condition_3)
