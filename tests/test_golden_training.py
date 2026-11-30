"""Golden cases and properties for recurrent training due dates (REQ-582 to REQ-584).

Read in the UK text in the Civil Aviation Authority Regulatory Library on
29 November 2026:

- AMC4 145.A.30(e): initial safety training, which includes human factors,
  before starting the job function; staff newly and directly employed who
  work under direct supervision may be trained within 6 months of joining;
  recurrent training within each 2-year period.
- 145.A.35(d): certifying staff and support staff receive sufficient
  recurrent training in each 2-year period (read 27 November 2026).
- AMC5 145.A.30(e): the organisation assesses whether particular training
  such as Electrical Wiring Interconnection System training is needed. No
  period is given; the 24 months are the canvas value, kept as ours.
- Fuel Tank Safety Phase 1 within 6 months and Phase 2 within 12 months,
  then every 2 years, are the sample organisation's planning settings.
  Appendix IV to AMC5 145.A.30(e) gives these intervals for affected Part-145 work.

The people are those of design-system/SampleData.md, Recurrent Training.
Today in the sample world is 18 November 2026; the calendar lead time is
the organisation's 30 days.
"""

from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from airworthiness_rules.dates import add_months
from airworthiness_rules.programme import Flag
from airworthiness_rules.training import (
    CONTINUATION,
    EWIS,
    FUEL_TANK_SAFETY,
    HUMAN_FACTORS,
    RECURRENT,
    Completion,
    next_due,
    renewal_due,
    training_flag,
)

TODAY = date(2026, 11, 18)
LEAD = 30


def test_sam_patel_human_factors_is_due_in_18_days() -> None:
    """REQ-582, AMC4 145.A.30(e). Last 6 December 2024: due 6 December 2026, Due Soon."""
    due = renewal_due(HUMAN_FACTORS, RECURRENT, date(2024, 12, 6))
    assert due == date(2026, 12, 6)
    done = (Completion(RECURRENT, date(2024, 12, 6), due),)
    assert next_due(HUMAN_FACTORS, joined=None, completions=done).on == date(2026, 12, 6)
    assert training_flag(TODAY, date(2026, 12, 6), LEAD) is Flag.DUE_SOON


def test_the_review_staff_human_factors_is_overdue() -> None:
    """REQ-582. Last 30 October 2024: due 30 October 2026, overdue on 18 November 2026."""
    due = renewal_due(HUMAN_FACTORS, RECURRENT, date(2024, 10, 30))
    assert due == date(2026, 10, 30)
    assert training_flag(TODAY, due, LEAD) is Flag.OVERDUE


def test_chris_moore_fuel_tank_safety_follows_his_other_training() -> None:
    """REQ-582, SampleData.md correction. Phase 2 continuation 14 August 2025: 14 August 2027."""
    due = renewal_due(FUEL_TANK_SAFETY, RECURRENT, date(2025, 8, 14))
    assert due == date(2027, 8, 14)
    assert training_flag(TODAY, due, LEAD) is Flag.NONE


def test_ellie_ward_fuel_tank_safety_runs_from_phase_2() -> None:
    """REQ-583. Joined 6 January 2025; Phase 1 3 March 2025; Phase 2 10 November 2025."""
    joined = date(2025, 1, 6)
    assert renewal_due(FUEL_TANK_SAFETY, "Phase 1", date(2025, 3, 3)) is None
    phase_1 = Completion("Phase 1", date(2025, 3, 3), None)
    waiting = next_due(FUEL_TANK_SAFETY, joined=joined, completions=(phase_1,))
    assert (waiting.on, waiting.stage) == (date(2026, 1, 6), "Phase 2")
    phase_2_due = renewal_due(FUEL_TANK_SAFETY, "Phase 2", date(2025, 11, 10))
    assert phase_2_due == date(2027, 11, 10)
    phase_2 = Completion("Phase 2", date(2025, 11, 10), phase_2_due)
    both = next_due(FUEL_TANK_SAFETY, joined=joined, completions=(phase_1, phase_2))
    assert (both.on, both.stage) == (date(2027, 11, 10), RECURRENT)


def test_ellie_ward_initial_human_factors_and_wiring_training() -> None:
    """REQ-582. Initial 14 February 2025 and 3 March 2025: due 14 February and 3 March 2027."""
    assert renewal_due(HUMAN_FACTORS, "Initial", date(2025, 2, 14)) == date(2027, 2, 14)
    assert renewal_due(EWIS, "Initial", date(2025, 3, 3)) == date(2027, 3, 3)


def test_the_planner_human_factors_is_first_due_6_months_after_joining() -> None:
    """REQ-583, AMC4 145.A.30(e). Joined 1 September 2026, none completed: due 1 March 2027."""
    first = next_due(HUMAN_FACTORS, joined=date(2026, 9, 1), completions=())
    assert (first.on, first.stage) == (date(2027, 3, 1), "Initial")
    assert training_flag(TODAY, date(2027, 3, 1), LEAD) is Flag.NONE


def test_a_first_due_date_cannot_be_given_without_the_day_of_joining() -> None:
    """REQ-583. With no day of joining recorded, nothing is due by a date: Not Recorded."""
    assert next_due(HUMAN_FACTORS, joined=None, completions=()).on is None


def test_continuation_training_is_first_due_before_first_authorisation() -> None:
    """REQ-583, 145.A.35(d). No months from joining: the first is due by no date."""
    first = next_due(CONTINUATION, joined=date(2026, 9, 1), completions=())
    assert (first.on, first.stage) == (None, "Before First Authorisation")


def test_due_on_the_day_then_overdue() -> None:
    """REQ-584. Due on its last day, Overdue the day after, Due Soon within the lead time."""
    due = date(2026, 12, 6)
    assert training_flag(due, due, LEAD) is Flag.DUE
    assert training_flag(date(2026, 12, 7), due, LEAD) is Flag.OVERDUE
    assert training_flag(date(2026, 11, 6), due, LEAD) is Flag.DUE_SOON
    assert training_flag(date(2026, 11, 5), due, LEAD) is Flag.NONE


def test_six_months_from_31_august_is_the_end_of_february() -> None:
    """REQ-583. The month arithmetic of REQ-047: 31 August 2026 plus 6 months is 28 February."""
    first = next_due(HUMAN_FACTORS, joined=date(2026, 8, 31), completions=())
    assert first.on == date(2027, 2, 28)


def test_a_later_completion_decides_whatever_order_it_is_given_in() -> None:
    """REQ-582. The latest completion that renews the training gives the due date."""
    older = Completion(RECURRENT, date(2022, 1, 10), date(2024, 1, 10))
    newer = Completion(RECURRENT, date(2024, 1, 5), date(2026, 1, 5))
    assert next_due(HUMAN_FACTORS, joined=None, completions=(newer, older)).on == date(2026, 1, 5)


def test_a_renewal_date_given_by_the_organisation_is_kept() -> None:
    """REQ-582. A completion stores its renewal date; a later change of cycle does not move it."""
    kept = Completion(RECURRENT, date(2025, 5, 2), date(2027, 1, 2))
    assert next_due(EWIS, joined=None, completions=(kept,)).on == date(2027, 1, 2)


@given(
    completed=st.dates(min_value=date(2000, 1, 1), max_value=date(2090, 12, 31)),
    months=st.integers(min_value=1, max_value=120),
)
def test_a_renewal_is_always_after_its_completion(completed: date, months: int) -> None:
    """REQ-582. For any interval the renewal is after the completion, by add_months."""
    cycle = HUMAN_FACTORS.with_interval(months)
    due = renewal_due(cycle, RECURRENT, completed)
    assert due is not None
    assert due > completed
    assert due == add_months(completed, months)


@given(
    today=st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31)),
    due=st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31)),
    lead=st.integers(min_value=0, max_value=365),
)
def test_the_flag_only_worsens_as_the_day_passes(today: date, due: date, lead: int) -> None:
    """REQ-584. A later day never gives a better flag."""
    order = [Flag.NONE, Flag.DUE_SOON, Flag.DUE, Flag.OVERDUE]
    later = date.fromordinal(today.toordinal() + 1)
    assert order.index(training_flag(later, due, lead)) >= order.index(
        training_flag(today, due, lead)
    )
