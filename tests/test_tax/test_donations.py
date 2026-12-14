import pytest

from api.answers import validate_answer
from tax.donations import donation_deduction


@pytest.mark.parametrize("category, expected", [
    ("A", 150000), ("B", 75000), ("C", 100000), ("D", 50000),
])
def test_qualifying_limit_precedes_rate(category, expected):
    review = {"action": "claim", "category": category, "amount": "1,50,000",
              "payment_mode": "non_cash", "confirmed": True}
    assert donation_deduction(review, 1000000) == expected
    assert donation_deduction(review, 0) == 0


@pytest.mark.parametrize("change", [
    {"category": "unknown"}, {"amount": "NaN"}, {"amount": -1}, {"amount": 2000.01},
    {"confirmed": "yes"}, {"payment_mode": "in_kind"}, {"action": "exclude"},
])
def test_invalid_donation_cannot_be_resumed(change):
    review = {"action": "claim", "category": "A", "amount": 2000,
              "payment_mode": "cash", "confirmed": True}
    assert donation_deduction(review, 1000000) == 2000
    with pytest.raises(ValueError):
        validate_answer({"type": "donation_review"}, {**review, **change})
