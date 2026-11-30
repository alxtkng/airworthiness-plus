"""Golden cases for documents, revisions and required reading (REQ-544, REQ-548, REQ-556).

Worked by hand from design-system/SampleData.md and the UK text. Today in
the sample is 18 November 2026.

- CAO.A.105(b): the description of a change, and the exposition amendment,
  go to the Civil Aviation Authority "within 15 days from the day on which
  the change took place". Revision 7 took effect on 30 October 2026, so the
  last day is 14 November 2026. Revision 6 took effect on 12 March 2026: by
  27 March 2026.
- The next review proposed on issue is the same day a year later (ours,
  Decisions.md, Phase 6): Revision 7, 30 October 2026, is next reviewed by
  30 October 2027. An issue on 29 February 2028 is next reviewed by
  28 February 2029.
- Required reading: the Part-66 L2 [Name] has not acknowledged Revision 7,
  due 13 November 2026, so it is 5 days overdue on 18 November. N-2026-004
  is due 25 November 2026: 7 days, inside the 30-day lead time, so Due Soon.
"""

from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from airworthiness_rules import documents as rules
from airworthiness_rules.programme import Flag

TODAY = date(2026, 11, 18)


def test_an_own_procedure_amendment_goes_to_the_authority_within_15_days() -> None:
    """REQ-544, CAO.A.105(b). Golden: 30 October 2026 and 15 days is 14 November 2026."""
    assert rules.authority_submission_deadline(date(2026, 10, 30)) == date(2026, 11, 14)
    assert rules.authority_submission_deadline(date(2026, 3, 12)) == date(2026, 3, 27)
    # Across the end of a year and a leap day.
    assert rules.authority_submission_deadline(date(2026, 12, 20)) == date(2027, 1, 4)
    assert rules.authority_submission_deadline(date(2028, 2, 20)) == date(2028, 3, 6)


def test_the_next_review_proposed_is_a_year_on() -> None:
    """REQ-548 (ours). Golden: 30 October 2026 is reviewed by 30 October 2027."""
    assert rules.next_review_proposed(date(2026, 10, 30)) == date(2027, 10, 30)
    assert rules.next_review_proposed(date(2028, 2, 29)) == date(2029, 2, 28)


def test_reading_flags_follow_the_calendar_lead_time() -> None:
    """REQ-556. Golden: 13 November is Overdue on 18 November; 25 November is Due Soon."""
    assert rules.reading_flag(TODAY, date(2026, 11, 13), outstanding=1, lead_days=30) is (
        Flag.OVERDUE
    )
    assert rules.reading_flag(TODAY, date(2026, 11, 25), outstanding=5, lead_days=30) is (
        Flag.DUE_SOON
    )
    assert rules.reading_flag(TODAY, TODAY, outstanding=1, lead_days=30) is Flag.DUE
    assert rules.reading_flag(TODAY, date(2026, 12, 19), outstanding=1, lead_days=30) is (Flag.NONE)
    # Nothing outstanding is never flagged, however late; no day is never flagged.
    assert rules.reading_flag(TODAY, date(2026, 11, 13), outstanding=0, lead_days=30) is (Flag.NONE)
    assert rules.reading_flag(TODAY, None, outstanding=1, lead_days=30) is Flag.NONE


def test_days_overdue_and_remaining_are_counted_exactly() -> None:
    """REQ-556. Golden: 5 Days Overdue, 7 Days."""
    assert rules.days_left(TODAY, date(2026, 11, 13)) == -5
    assert rules.days_left(TODAY, date(2026, 11, 25)) == 7


@given(
    changed=st.dates(min_value=date(1900, 1, 1), max_value=date(2900, 1, 1)),
    offset=st.integers(-400, 400),
    lead=st.integers(1, 365),
    outstanding=st.integers(0, 50),
)
def test_the_dates_hold_for_any_day(
    changed: date, offset: int, lead: int, outstanding: int
) -> None:
    """REQ-544, REQ-556. Property: exactly 15 days on; a flag only when someone is outstanding,
    Overdue exactly after the day, Due on it, Due Soon within the lead time."""
    deadline = rules.authority_submission_deadline(changed)
    assert (deadline - changed).days == 15
    today = date.fromordinal(changed.toordinal() + offset)
    flag = rules.reading_flag(today, changed, outstanding=outstanding, lead_days=lead)
    left = (changed - today).days
    if outstanding == 0:
        assert flag is Flag.NONE
    elif left < 0:
        assert flag is Flag.OVERDUE
    elif left == 0:
        assert flag is Flag.DUE
    elif left <= lead:
        assert flag is Flag.DUE_SOON
    else:
        assert flag is Flag.NONE
