"""Section 80G for a confirmed donation under one Schedule 80G category."""
from decimal import Decimal

from tax.money import optional_amount


# Schedule 80G tables A and B are unrestricted. C and D share the 10% ceiling.
RATES = {"A": 100, "B": 50, "C": 100, "D": 50}
MAX_CASH_DONATION = 2000


def validate_donation(answer: dict) -> dict:
    if answer == {"action": "exclude"}:
        return answer
    if not isinstance(answer, dict) or answer.get("action") != "claim":
        raise ValueError("Choose whether to include the donation.")
    amount = optional_amount(answer.get("amount"))
    if amount is None or amount <= 0:
        raise ValueError("Enter the amount paid.")
    category = answer.get("category")
    if not isinstance(category, str) or category not in RATES:
        raise ValueError("Select a Section 80G category.")
    mode = answer.get("payment_mode")
    if mode not in ("cash", "non_cash"):
        raise ValueError("Select the payment method.")
    if mode == "cash" and amount > MAX_CASH_DONATION:
        raise ValueError("A cash donation above ₹2,000 is ineligible. Continue without claiming it.")
    if answer.get("confirmed") is not True:
        raise ValueError("Confirm that the donation qualifies for the selected category.")
    return {"action": "claim", "amount": amount, "category": category,
            "payment_mode": mode, "confirmed": True}


def donation_deduction(review: dict | None, adjusted_income: float) -> float:
    if not review or review.get("action") == "exclude":
        return 0.0
    claim = validate_donation(review)
    category = claim["category"]
    income = max(Decimal(0), Decimal(str(adjusted_income)))
    ceiling = income / 10 if category in ("C", "D") else income
    eligible = min(Decimal(str(claim["amount"])), ceiling)
    return float(min(income, eligible * RATES[category] / 100).quantize(Decimal("0.01")))
