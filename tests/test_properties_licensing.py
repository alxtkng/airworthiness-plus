"""Properties of the Part-66 time limits that hold for every date (REQ-700 to REQ-709).

The golden cases are in ``test_golden_licensing.py``. These check the
arithmetic itself: boundaries agree with the windows they come from, waits
are never shorter than the text says, and counting experience behaves as
counting should.
"""

from datetime import date, timedelta

from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from airworthiness_rules.dates import add_days, add_months, add_years
from airworthiness_rules.licensing import (
    MODULE_YEARS,
    TYPE_TRAINING_YEARS,
    AssessmentRules,
    AttemptRefusedError,
    Category,
    Period,
    Route,
    Sitting,
    apply_by,
    at_least_months,
    at_least_years,
    check_attempt,
    earliest_retake,
    experience,
    experience_complete_on,
    full_months,
    module_result,
    module_usable_until,
    next_assessment_from,
    type_examination_next,
    within_years_before,
)

# The machine these run on may be busy: no case is failed for taking long.
RELAXED = settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])

DATES = st.dates(min_value=date(1990, 1, 1), max_value=date(2090, 12, 31))
SPANS = st.integers(min_value=0, max_value=4000)
MARKS = st.integers(min_value=0, max_value=100)


@st.composite
def periods(draw: st.DrawFn) -> Period:
    first = draw(DATES)
    return Period(first, add_days(first, draw(SPANS)), draw(st.booleans()))


@RELAXED
@given(DATES, DATES)
def test_a_module_is_usable_exactly_until_its_last_day(passed: date, application: date) -> None:
    """REQ-701. The day given and the 10-year window of 66.A.25(d) agree."""
    assume(application >= passed)
    usable = within_years_before(passed, application, MODULE_YEARS)
    assert usable == (application <= module_usable_until(passed))


@RELAXED
@given(st.lists(DATES, min_size=1, max_size=3), DATES)
def test_apply_by_is_the_last_day_every_element_is_within_3_years(
    starts: list[date], application: date
) -> None:
    """REQ-707. Appendix III: every element started within the 3 years preceding."""
    assume(application >= max(starts))
    every = all(within_years_before(start, application, TYPE_TRAINING_YEARS) for start in starts)
    assert every == (application <= apply_by(*starts))


@RELAXED
@given(DATES, st.integers(min_value=1, max_value=10))
def test_a_wait_in_years_is_never_shorter_than_the_years(start: date, years: int) -> None:
    """REQ-703. Ours: a wait is never cut short."""
    assert at_least_years(start, years) >= add_years(start, years)
    assert (at_least_years(start, years) - start).days >= 365 * years


@RELAXED
@given(DATES, st.integers(min_value=1, max_value=36))
def test_a_wait_in_months_is_never_shorter_than_the_months(start: date, months: int) -> None:
    """REQ-709. Ours: 31 August plus 3 months is 1 December."""
    over = at_least_months(start, months)
    assert over >= add_months(start, months)
    assert over <= add_days(add_months(start, months), 1)


@RELAXED
@given(DATES)
def test_retraining_shortens_the_wait_and_never_ends_it(failed: date) -> None:
    """REQ-703. Appendix II 1.11: 30 days after retraining, else 90."""
    assert (
        failed < earliest_retake(failed, retrained=True) < earliest_retake(failed, retrained=False)
    )


@RELAXED
@given(DATES, st.lists(st.integers(min_value=1, max_value=400), min_size=1, max_size=6), MARKS)
def test_an_attempt_on_the_day_given_is_always_accepted(
    first: date, gaps: list[int], mark: int
) -> None:
    """REQ-703. The next day the result gives is one check_attempt accepts."""
    sittings: list[Sitting] = []
    day = first
    for gap in gaps:
        result = module_result(sittings, module="16")
        if result.retake_from is not None:
            day = max(day, result.retake_from)
        attempt = Sitting(day, multi_choice=min(mark, 74))
        check_attempt(sittings, attempt, module="16")
        sittings.append(attempt)
        day = add_days(day, gap)
    result = module_result(sittings, module="16")
    assert result.retake_from is not None
    check_attempt(sittings, Sitting(result.retake_from, multi_choice=80), module="16")
    if result.attempts_in_set:
        assert result.retake_after_retraining_from is not None
        try:
            check_attempt(
                sittings,
                Sitting(
                    add_days(result.retake_after_retraining_from, -1),
                    multi_choice=80,
                    after_retraining=True,
                ),
                module="16",
            )
        except AttemptRefusedError:
            pass
        else:
            raise AssertionError("An attempt before the 30 days was accepted")


@RELAXED
@given(st.lists(periods(), max_size=5), DATES)
def test_the_same_period_twice_counts_once(found: list[Period], application: date) -> None:
    """REQ-704. Overlaps are counted once."""
    once = full_months(found, since=date.min, before=application)
    assert full_months(found + found, since=date.min, before=application) == once


@RELAXED
@given(st.lists(periods(), max_size=5), periods(), DATES)
def test_adding_experience_never_takes_months_away(
    found: list[Period], more: Period, application: date
) -> None:
    """REQ-704. More experience is never less."""
    before = full_months(found, since=date.min, before=application)
    assert full_months([*found, more], since=date.min, before=application) >= before


@RELAXED
@given(st.lists(periods(), max_size=5), DATES)
def test_months_counted_fit_the_days(found: list[Period], application: date) -> None:
    """REQ-704. A complete month has at least 28 days, so no more months than days allow."""
    start = add_years(application, -10)
    counted = full_months(found, since=start, before=application)
    assert 0 <= counted <= (application - start).days // 28


@RELAXED
@given(st.lists(periods(), max_size=5), DATES)
def test_the_10_year_window_keeps_or_leaves_out_every_month(
    found: list[Period], application: date
) -> None:
    """REQ-706. 66.A.30(f): what is counted and what is left out make the whole, or less."""
    result = experience(found, category=Category.B1_2, route=Route.NONE, application_on=application)
    everything = full_months(found, since=date.min, before=application)
    assert result.months + result.left_out == everything
    assert result.recent_in_last_year <= 12
    assert result.recent_months <= result.months


@RELAXED
@given(st.lists(periods(), max_size=3), DATES)
def test_the_forecast_day_meets_the_duration_and_the_anniversary_before_does_not(
    found: list[Period], ongoing_from: date
) -> None:
    """REQ-704. The forecast is the first monthly anniversary that meets 66.A.30(a)."""
    day = experience_complete_on(
        found, category=Category.B1_2, route=Route.NONE, ongoing_from=ongoing_from
    )
    ongoing = [*found, Period(ongoing_from, date(9999, 12, 30))]
    assert day is not None

    def meets(on: date) -> bool:
        return experience(
            ongoing, category=Category.B1_2, route=Route.NONE, application_on=on
        ).meets_duration

    assert meets(day)
    months = next(k for k in range(200) if add_months(ongoing_from, k) == day)
    if months:
        assert not meets(add_months(ongoing_from, months - 1))


@RELAXED
@given(st.lists(st.tuples(DATES, st.booleans()), min_size=1, max_size=6))
def test_the_next_type_examination_is_at_least_30_days_after_a_failure(
    results: list[tuple[date, bool]],
) -> None:
    """REQ-708. Appendix III 5(h)1."""
    next_from = type_examination_next(results)
    ordered = sorted(results)
    passed = [on for on, ok in ordered if ok]
    if passed:
        assert next_from is None
    else:
        assert next_from is not None
        assert next_from >= add_days(ordered[-1][0], 30)


@RELAXED
@given(
    st.lists(DATES, min_size=1, max_size=5), st.integers(1, 12), st.integers(1, 5), st.booleans()
)
def test_a_final_assessment_is_never_taken_again_on_the_day_it_failed(
    failures: list[date], months: int, limit: int, training: bool
) -> None:
    """REQ-709. Every rule the organisation may set leaves at least a day."""
    rules = AssessmentRules(retake_months=months, failures_before_repeat=limit)
    next_from = next_assessment_from(failures, rules, additional_training=training)
    if len(failures) >= limit:
        assert next_from is None
    else:
        assert next_from is not None
        assert next_from > max(failures)
        if not training:
            assert next_from >= add_months(max(failures), months)


@RELAXED
@given(DATES)
def test_a_window_includes_its_first_day_and_not_the_day_before(application: date) -> None:
    """REQ-701, REQ-706, REQ-707. The window of N years includes the day N years before."""
    first = add_years(application, -10)
    assert within_years_before(first, application, 10)
    assert not within_years_before(first - timedelta(days=1), application, 10)
