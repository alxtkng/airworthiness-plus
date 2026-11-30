"""The arithmetic of the Commercial section (REQ-620 to REQ-639).

Money is held as whole pence, never as a floating point number (prompts/
canvas-build.md, decision 7; Decisions.md, Phase 8). Every sum has a golden
case worked by hand from design-system/SampleData.md and a property test.

By hand, from the Quotes board: Q-2026-023 has four lines, £1,280.00,
£120.00, £310.00 and £150.00, which are 128,000 + 12,000 + 31,000 + 15,000
= 186,000 pence, £1,860.00, the total the board gives.

By hand, Value Added Tax at the organisation's rate of 20%: on £2,140.00
(INV-2026-0141) it is 214,000 x 2,000 / 10,000 = 42,800 pence, £428.00, and
the total is £2,568.00. On £185.00 (INV-2026-0137) it is £37.00 and the
total £222.00. HMRC allows the total tax on an invoice to be rounded down to
a whole penny (VAT Notice 700, paragraph 17.5): on £0.99 at 20% it is
19.8 pence, written 19 pence.

By hand, working days: an enquiry received on Tuesday 17 November 2026 is
answered within 2 working days, by Thursday 19 November, as the Enquiries
board gives. One received on Friday 13 November is answered by Tuesday
17 November. With Friday 25 and Monday 28 December 2026 recorded as bank
holidays, one received on Thursday 24 December is answered by Wednesday
30 December: Tuesday 29 is the first working day after it.
"""

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from airworthiness_rules import commercial, money

# Money


def test_amounts_are_read_as_whole_pence() -> None:
    """REQ-631. What a person types is read exactly, never through a float."""
    assert money.parse_pounds("1,280.00") == 128_000
    assert money.parse_pounds("1280") == 128_000
    assert money.parse_pounds("£315.5") == 31_550
    assert money.parse_pounds(" 0.01 ") == 1
    assert money.parse_pounds("0") == 0
    # 0.1 + 0.2 is not 0.3 in floating point; in pence it is.
    assert money.parse_pounds("0.10") + money.parse_pounds("0.20") == money.parse_pounds("0.30")
    for wrong in (
        "",
        "1.001",
        "-5.00",
        "1,28.00",
        "12,3456",
        "£",
        "1e3",
        "NaN",
        "1.2.3",
        "Infinity",
    ):
        with pytest.raises(money.NotAnAmountError):
            money.parse_pounds(wrong)
    with pytest.raises(money.NotAnAmountError):
        money.parse_pounds("10,000,000.01")
    assert money.parse_pounds("10,000,000.00") == money.MOST_PENCE


def test_amounts_are_written_in_pounds_with_pence() -> None:
    """REQ-631. Writing.md: money in pounds with pence."""
    assert money.pounds(186_000) == "£1,860.00"
    assert money.pounds(0) == "£0.00"
    assert money.pounds(5) == "£0.05"
    assert money.pounds(100_000_000) == "£1,000,000.00"
    assert money.pounds(-18_500) == "\N{MINUS SIGN}£185.00"


def test_the_lines_of_q_2026_023_make_its_total() -> None:
    """REQ-627. Golden, from the Quotes board."""
    lines = [128_000, 12_000, 31_000, 15_000]
    assert money.total(lines) == 186_000
    assert money.pounds(money.total(lines)) == "£1,860.00"
    assert money.total([]) == 0


def test_value_added_tax_at_the_organisations_rate() -> None:
    """REQ-632. Golden: VAT Notice 700, paragraph 17.5, the total tax rounded down."""
    assert money.value_added_tax(214_000, 2_000) == 42_800
    assert money.value_added_tax(18_500, 2_000) == 3_700
    assert money.value_added_tax(36_000, 2_000) == 7_200
    assert money.value_added_tax(99, 2_000) == 19
    assert money.value_added_tax(214_000, 0) == 0
    assert money.value_added_tax(214_000, 500) == 10_700
    assert money.value_added_tax(1, 10_000) == 1
    with pytest.raises(ValueError, match="rate"):
        money.value_added_tax(100, 10_001)
    with pytest.raises(ValueError, match="amount"):
        money.value_added_tax(-1, 2_000)


def test_the_rate_is_read_and_written_as_a_percentage() -> None:
    """REQ-620. 20% is held as 2,000 hundredths of a percent."""
    assert money.parse_rate("20") == 2_000
    assert money.parse_rate("17.5") == 1_750
    assert money.parse_rate("0") == 0
    assert money.rate(2_000) == "20%"
    assert money.rate(1_750) == "17.5%"
    assert money.rate(5) == "0.05%"
    for wrong in ("", "100.01", "-1", "20.001", "x"):
        with pytest.raises(money.NotAnAmountError):
            money.parse_rate(wrong)


PENCE = st.integers(min_value=0, max_value=money.MOST_PENCE)
RATES = st.integers(min_value=0, max_value=10_000)


@given(PENCE)
def test_writing_then_reading_an_amount_gives_it_back(pence: int) -> None:
    """REQ-631. Property: every amount survives being written and read."""
    assert money.parse_pounds(money.pounds(pence)) == pence
    assert money.parse_pounds(money.pounds(pence).replace(",", "")) == pence


@given(st.lists(PENCE, max_size=40))
def test_a_total_is_the_sum_of_its_lines_in_any_order(lines: list[int]) -> None:
    """REQ-627. Property: whole pence add exactly, in any order."""
    assert money.total(lines) == sum(lines)
    assert money.total(reversed(lines)) == money.total(lines)
    assert isinstance(money.total(lines), int)


@given(PENCE, RATES)
def test_the_tax_is_never_more_than_the_rate_and_less_by_under_a_penny(net: int, rate: int) -> None:
    """REQ-632. Property: the tax is the exact tax with only the fraction of a penny dropped."""
    tax = money.value_added_tax(net, rate)
    assert isinstance(tax, int)
    assert tax * 10_000 <= net * rate < (tax + 1) * 10_000


@given(PENCE, PENCE, RATES)
def test_the_tax_on_more_is_never_less(a: int, b: int, rate: int) -> None:
    """REQ-632. Property: the tax rises with the amount, and the tax of a sum is the tax of
    its parts or up to one penny more."""
    small, large = sorted((a, b))
    assert money.value_added_tax(small, rate) <= money.value_added_tax(large, rate)
    together = money.value_added_tax(a + b, rate)
    apart = money.value_added_tax(a, rate) + money.value_added_tax(b, rate)
    assert apart <= together <= apart + 1


# Working days and the dates that follow from the settings

HOLIDAY = {date(2026, 12, 25), date(2026, 12, 28)}


def test_an_enquiry_is_answered_within_2_working_days() -> None:
    """REQ-621. Golden, from the Enquiries board and the dates above."""
    assert commercial.add_working_days(date(2026, 11, 17), 2) == date(2026, 11, 19)
    assert commercial.add_working_days(date(2026, 11, 13), 2) == date(2026, 11, 17)
    assert commercial.add_working_days(date(2026, 11, 10), 2) == date(2026, 11, 12)
    # Received on a Saturday: Monday is the first working day after it.
    assert commercial.add_working_days(date(2026, 11, 14), 1) == date(2026, 11, 16)
    assert commercial.add_working_days(date(2026, 12, 24), 2, HOLIDAY) == date(2026, 12, 30)
    with pytest.raises(ValueError, match="at least 1"):
        commercial.add_working_days(date(2026, 11, 17), 0)


def test_a_quote_is_valid_and_an_invoice_is_due_from_the_settings() -> None:
    """REQ-627, REQ-632. Golden: Q-2026-023 sent 17 November and valid 30 days is valid to
    17 December 2026; INV-2026-0141 raised 5 November on 30 days is due 5 December."""
    assert commercial.add_days(date(2026, 11, 17), 30) == date(2026, 12, 17)
    assert commercial.add_days(date(2026, 11, 5), 30) == date(2026, 12, 5)
    assert commercial.add_days(date(2026, 10, 1), 30) == date(2026, 10, 31)


def test_what_an_invoice_says_of_itself() -> None:
    """REQ-635. Golden, on 18 November 2026: INV-2026-0141 is Unpaid with 17 days left;
    INV-2026-0137, due 14 November, is Overdue by 4 days; a paid one is Paid."""
    today = date(2026, 11, 18)
    assert commercial.invoice_state(256_800, 0, date(2026, 12, 5), today) == (
        "Unpaid",
        17,
    )
    assert commercial.invoice_state(22_200, 0, date(2026, 11, 14), today) == ("Overdue", -4)
    assert commercial.invoice_state(43_200, 43_200, date(2026, 10, 31), today) == ("Paid", None)
    assert commercial.invoice_state(22_200, 10_000, date(2026, 11, 18), today) == ("Unpaid", 0)
    assert commercial.invoice_state(22_200, 0, date(2026, 11, 18), today, void=True) == (
        "Void",
        None,
    )
    with pytest.raises(ValueError, match="more than"):
        commercial.invoice_state(100, 101, today, today)


DAYS = st.dates(min_value=date(2000, 1, 1), max_value=date(2100, 12, 31))


@given(DAYS, st.integers(1, 60), st.sets(DAYS, max_size=20))
def test_working_days_land_on_a_working_day_and_count_exactly(
    start: date, count: int, holidays: set[date]
) -> None:
    """REQ-621. Property: the day found is a working day after the start, and exactly
    ``count`` working days lie from the day after the start up to it."""
    found = commercial.add_working_days(start, count, holidays)
    assert found > start
    assert found.weekday() < 5 and found not in holidays
    between = [start + timedelta(days=offset) for offset in range(1, (found - start).days + 1)]
    assert sum(1 for day in between if day.weekday() < 5 and day not in holidays) == count


@given(PENCE, PENCE, DAYS, DAYS)
def test_an_invoice_is_paid_exactly_when_nothing_is_owed(
    total: int, paid: int, due: date, today: date
) -> None:
    """REQ-635. Property: Paid when the payments meet the total, Overdue only after the due
    day, and the days left are the exact days to the due day."""
    if paid > total:
        with pytest.raises(ValueError):
            commercial.invoice_state(total, paid, due, today)
        return
    state, left = commercial.invoice_state(total, paid, due, today)
    if paid == total:
        assert (state, left) == ("Paid", None)
    else:
        assert left == (due - today).days
        assert state == ("Overdue" if today > due else "Unpaid")
