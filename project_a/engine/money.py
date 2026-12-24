"""Money helpers. Tax law rounds in whole rupees, then to the nearest ten."""

from decimal import Decimal, ROUND_HALF_UP


TWOPLACES = Decimal("0.01")
TEN = Decimal("10")


def D(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def money(value) -> Decimal:
    return D(value).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def as_rupees(value: Decimal) -> int:
    """Drop paise, as sections 288A and 288B require, then return whole rupees."""
    return int(D(value))


def round_nearest_ten(value) -> int:
    """Sections 288A and 288B: ignore paise, then round to the nearest Rs 10."""
    whole = as_rupees(D(value))
    remainder = whole % 10
    if remainder >= 5:
        return whole - remainder + 10
    return whole - remainder


def rupee_int(value: Decimal) -> int:
    return int(money(value))
