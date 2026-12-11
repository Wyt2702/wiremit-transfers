from decimal import Decimal

import pytest

from app.fees import calculate_fee


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        # The five cases from the brief
        ("10.00", "2.00"),     # 0.30 -> minimum applies
        ("50.00", "2.00"),     # 1.50 -> minimum applies
        ("66.67", "2.00"),     # 2.0001 -> rounds to 2.00
        ("100.00", "3.00"),
        ("1000.00", "30.00"),  # upper limit
        # Extra cases
        ("70.00", "2.10"),     # 3% is above the minimum
        ("75.50", "2.27"),     # 2.265 -> half up gives 2.27 (banker's rounding gives 2.26)
    ],
)
def test_fee(amount, expected):
    assert calculate_fee(Decimal(amount)) == Decimal(expected)


def test_fee_always_has_two_decimal_places():
    # Decimal("3") == Decimal("3.00") is True, so check the exponent directly.
    for amount in ["10", "66.67", "100", "333.33", "1000"]:
        assert calculate_fee(amount).as_tuple().exponent == -2


def test_float_input_gives_same_result_as_string():
    assert calculate_fee(75.5) == calculate_fee("75.50") == Decimal("2.27")
