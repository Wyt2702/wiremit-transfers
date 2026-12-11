"""Transfer fee: 3% of the amount, rounded half up to the cent, minimum USD 2.00.

Fixes to the original function:
- the rate was 0.3 (30%) instead of 0.03 (3%);
- `fee == 2` compared instead of assigning, so the minimum never applied;
- round(fee) rounded to whole dollars, and with banker's rounding;
- floats can't hold cents exactly, so this uses Decimal throughout.
"""

from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")
MINIMUM_FEE = Decimal("2.00")
CENT = Decimal("0.01")


def calculate_fee(amount: Decimal | int | float | str) -> Decimal:
    """Return the fee for sending `amount`, always with exactly 2 decimal places."""
    # str() first: Decimal(0.1) keeps the float's binary error
    # (0.1000000000000000055...), while Decimal("0.1") is exactly what was meant.
    value = Decimal(str(amount))
    percentage_fee = (value * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(percentage_fee, MINIMUM_FEE)
