from decimal import Decimal

import pytest

from app.fees import calculate_fee, calculate_total


@pytest.mark.parametrize(
    "amount, expected",
    [
        ("10.00", "2.00"),
        ("50.00", "2.00"),
        ("66.67", "2.00"),
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
    ],
)
def test_cases_from_the_brief(amount, expected):
    assert calculate_fee(Decimal(amount)) == Decimal(expected)


def test_minimum_fee_applies_just_below_the_threshold():
    assert calculate_fee("66.66") == Decimal("2.00")  # 3% = 1.9998


def test_fee_above_minimum_is_rounded_to_cents_half_up():
    assert calculate_fee("83.50") == Decimal("2.51")   # 3% = 2.505
    assert calculate_fee("75.25") == Decimal("2.26")   # 3% = 2.2575


def test_accepts_float_and_int_input():
    assert calculate_fee(66.67) == Decimal("2.00")
    assert calculate_fee(100) == Decimal("3.00")


def test_result_is_a_decimal_with_two_places():
    fee = calculate_fee("100")
    assert isinstance(fee, Decimal)
    assert fee.as_tuple().exponent == -2


def test_total_is_amount_plus_fee():
    assert calculate_total("100.00") == Decimal("103.00")
    assert calculate_total("10.00") == Decimal("12.00")
    assert calculate_total("1000.00") == Decimal("1030.00")


@pytest.mark.parametrize("bad", [0, -5, "abc", None, True, "NaN", "Infinity"])
def test_invalid_amounts_raise_value_error(bad):
    with pytest.raises(ValueError):
        calculate_fee(bad)
