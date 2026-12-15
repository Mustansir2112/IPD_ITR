"""Read rupee amounts at input boundaries. Keep absence distinct from zero."""
from decimal import Decimal, InvalidOperation
import re

_AMOUNT = re.compile(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?$")


def optional_amount(value) -> float | None:
    if value is None or value == "":
        return None
    raw = str(value).strip().removeprefix("₹").strip()
    if not _AMOUNT.fullmatch(raw):
        raise ValueError("Enter a rupee amount with up to two decimal places.")
    try:
        amount = Decimal(raw.replace(",", ""))
    except InvalidOperation:
        raise ValueError("Invalid amount.") from None
    if abs(amount) > 10**14:
        raise ValueError("Amount exceeds the supported range.")
    return float(amount)


def round_to_ten(amount: float | Decimal) -> int:
    """Sections 288A/B or section 516. Ignore paise and round the magnitude, preserving refund sign."""
    whole_rupees = int(abs(Decimal(str(amount))))
    rounded = ((whole_rupees + 5) // 10) * 10
    return -rounded if amount < 0 else rounded


def percent_of(amount: float, rate: float) -> float:
    """Use decimal rate products before converting to JSON numbers."""
    return float(Decimal(str(amount)) * Decimal(str(rate)))
