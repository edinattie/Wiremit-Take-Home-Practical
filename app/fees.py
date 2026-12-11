"""Fee calculation for transfers.

Rule: fee is 3% of the amount, with a minimum of USD 2.00, rounded half up
to the nearest cent

Bugs fixed:
  1. The rate was 0.3 (30%) instead of 0.03 (3%)
  2. `fee == 2` compared instead of assigning, so the minimum was never applied
  3. `round(fee)` rounded to whole dollars instead of cents
  4. Binary floats were used for money; Decimal is exact
  5. There was no input validation
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

FEE_RATE = Decimal("0.03")
MIN_FEE = Decimal("2.00")
CENT = Decimal("0.01")


def to_money(value) -> Decimal:
    """Convert int, str, float or Decimal to a positive finite Decimal"""
    if isinstance(value, bool) or value is None:
        raise ValueError("amount must be a number")
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except InvalidOperation:
        raise ValueError("amount must be a number") from None
    if not amount.is_finite():
        raise ValueError("amount must be a finite number")
    if amount <= 0:
        raise ValueError("amount must be greater than zero")
    return amount


def calculate_fee(amount) -> Decimal:
    """Return the fee in USD as a Decimal with 2 decimal places"""
    fee = (to_money(amount) * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MIN_FEE)


def calculate_total(amount) -> Decimal:
    """Return amount + fee which is the figure the customer pays"""
    value = to_money(amount).quantize(CENT, rounding=ROUND_HALF_UP)
    return value + calculate_fee(value)
