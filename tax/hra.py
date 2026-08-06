from typing import Optional

# Metro cities for HRA purposes per Indian income tax rules: Delhi, Mumbai,
# Kolkata, Chennai qualify for the 50%-of-basic condition; every other city
# (Bangalore, Hyderabad, Pune, Ahmedabad included) is non-metro at 40%.
METRO_CITIES = {"Mumbai", "Delhi", "Kolkata", "Chennai"}

METRO_RATE = 0.50
NON_METRO_RATE = 0.40


# city_name is Optional because document extraction returns None for a missing
# city -- callers should not have to guard before asking.
def is_metro(city_name: Optional[str]) -> bool:
    if not city_name:
        return False
    return city_name.strip().title() in METRO_CITIES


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
