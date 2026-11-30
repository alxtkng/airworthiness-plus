"""Money, held as whole pence (REQ-627, REQ-631, REQ-632).

prompts/canvas-build.md, decision 7: invoices and payments are recorded
only, and Value Added Tax is a rate the organisation sets. Every amount is
a whole number of pence and every rate a whole number of hundredths of a
percent, so no sum is ever worked in floating point. What a person types is
read character by character into pence.

The tax on an invoice is its net amount times the rate, with any fraction
of a penny dropped: HMRC lets the total VAT payable on all goods and
services shown on a VAT invoice be rounded down to a whole penny (VAT Notice
700, paragraph 17.5, read on gov.uk on 29 November 2026). The rate itself
is the organisation's.
"""

import re
from collections.abc import Iterable

MOST_PENCE = 1_000_000_000
"""Ours: £10,000,000.00, the most one amount may be. A sum of amounts may be more."""

MOST_RATE = 10_000
"""A rate of 100%, in hundredths of a percent."""

_AMOUNT = re.compile(r"£?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?")
_RATE = re.compile(r"(\d{1,3})(?:\.(\d{1,2}))?%?")


class NotAnAmountError(ValueError):
    """What was typed is not an amount of money, or not a rate."""


def parse_pounds(text: str) -> int:
    """Return the pence in ``1,280.00``, ``1280`` or ``£315.5``.

    Commas are taken only between groups of three figures. At most two
    figures after the point. No sign: an amount here is never negative.
    """
    found = _AMOUNT.fullmatch(text.strip())
    if found is None:
        raise NotAnAmountError("Write an Amount in Pounds, Such as 1,280.00")
    whole, fraction = found.group(1).replace(",", ""), found.group(2) or ""
    pence = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if pence > MOST_PENCE:
        raise NotAnAmountError("An Amount Is at Most £10,000,000.00")
    return pence


def pounds(pence: int) -> str:
    """Write pence as £1,860.00; a negative amount takes a true minus sign."""
    sign = "\N{MINUS SIGN}" if pence < 0 else ""
    whole, part = divmod(abs(pence), 100)
    return f"{sign}£{whole:,}.{part:02d}"


def total(amounts: Iterable[int]) -> int:
    """Return the sum of whole amounts of pence."""
    found = 0
    for amount in amounts:
        found += amount
    return found


def value_added_tax(net: int, rate: int) -> int:
    """Return the tax on ``net`` pence at ``rate`` hundredths of a percent, rounded down.

    VAT Notice 700, paragraph 17.5: the total tax on an invoice may be
    rounded down to a whole penny.
    """
    if not 0 <= rate <= MOST_RATE:
        raise ValueError("A rate is from 0% to 100%")
    if net < 0:
        raise ValueError("The amount taxed is not negative")
    return net * rate // MOST_RATE


def parse_rate(text: str) -> int:
    """Return the hundredths of a percent in ``20``, ``17.5`` or ``20%``."""
    found = _RATE.fullmatch(text.strip())
    if found is None:
        raise NotAnAmountError("Write a Rate as a Percentage, Such as 20")
    whole, fraction = found.group(1), found.group(2) or ""
    value = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if value > MOST_RATE:
        raise NotAnAmountError("A Rate Is at Most 100%")
    return value


def rate(hundredths: int) -> str:
    """Write a rate as 20%, 17.5% or 0.05%."""
    whole, part = divmod(hundredths, 100)
    if not part:
        return f"{whole}%"
    return f"{whole}.{part:02d}".rstrip("0") + "%"
