"""Golden cases for the time limits of the Part-66 licence route (REQ-700 to REQ-709).

Each case is worked by hand from the UK text and from design-system/SampleData.md,
Licence Training: Ellie Ward, Mechanic, Trainee, working toward Part-66 B1.2.
Today in the sample world is 18 November 2026. The rules were read on
29 November 2026 in UK Regulation (EU) No 1321/2014, Annex III (Part-66), in the
Civil Aviation Authority's Regulatory Library and its consolidated edition
(Fifth Edition, Amendment 2, September 2026).
"""

from datetime import date

import pytest

from airworthiness_rules.licensing import (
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
    held_long_enough,
    module_result,
    module_usable_until,
    modules_for,
    most_before_theory,
    next_assessment_from,
    type_examination_next,
    usable_on,
)

TODAY = date(2026, 11, 18)

# Basic examinations: 66.A.25(d), Appendix I, Appendix II 1.7 to 1.13.


def test_the_b1_2_modules_are_the_13_of_appendix_i() -> None:
    """REQ-700. Appendix I, 2: a B1 aeroplane with piston engine. The board shows 13."""
    assert modules_for(Category.B1_2) == (
        "1", "2", "3", "4", "5", "6", "7A", "8", "9A", "10", "11B", "16", "17A",
    )  # fmt: skip


def test_a_b3_licence_takes_modules_7b_9b_11c_and_17b() -> None:
    """REQ-700. Appendix I, 2: B3, piston engine non-pressurised aeroplanes of 2000 kg and below."""
    assert modules_for(Category.B3) == (
        "1", "2", "3", "4", "5", "6", "7B", "8", "9B", "10", "11C", "16", "17B",
    )  # fmt: skip


def test_module_1_passed_12_october_2023_is_usable_until_12_october_2033() -> None:
    """REQ-701. 66.A.25(d): passed within 10 years prior to the application. As the board."""
    result = module_result([Sitting(date(2023, 10, 12), multi_choice=88)], module="1")
    assert result.passed_on == result.counts_from == date(2023, 10, 12)
    assert module_usable_until(date(2023, 10, 12)) == date(2033, 10, 12)
    assert usable_on(result, date(2033, 10, 12), used_for_issued_licence=False)
    assert not usable_on(result, date(2033, 10, 13), used_for_issued_licence=False)


def test_a_module_used_for_an_issued_licence_has_no_time_limit() -> None:
    """REQ-701. Appendix II 1.12: Used for Licence Issue, No Expiry, as the board."""
    result = module_result([Sitting(date(2012, 3, 1), multi_choice=80)], module="1")
    assert usable_on(result, TODAY, used_for_issued_licence=True)
    assert not usable_on(result, TODAY, used_for_issued_licence=False)


def test_module_7a_needs_both_parts_at_75_percent() -> None:
    """REQ-702. Appendix II 1.7, 1.8: 75% for the multi-choice part and for the essay."""
    passed = module_result([Sitting(date(2025, 3, 3), multi_choice=86, essay=80)], module="7A")
    assert passed.passed_on == date(2025, 3, 3)
    short = module_result([Sitting(date(2025, 3, 3), multi_choice=86, essay=74)], module="7A")
    assert not short.passed
    no_essay = module_result([Sitting(date(2025, 3, 3), multi_choice=86)], module="7A")
    assert not no_essay.passed


def test_only_the_failed_part_is_retaken_and_the_module_counts_from_the_earlier_part() -> None:
    """REQ-702. Appendix II 1.9: retake the part failed. Ours: counted from the earlier part.

    Module 9A: multi-choice 85% and essay 70% on 8 September 2025; the essay
    alone retaken at 80% on 10 December 2025, 93 days later, after the 90.
    The module is passed on 10 December 2025 and usable until 8 September 2035.
    """
    sittings = [
        Sitting(date(2025, 9, 8), multi_choice=85, essay=70),
        Sitting(date(2025, 12, 10), essay=80),
    ]
    check_attempt(sittings[:1], sittings[1], module="9A")
    result = module_result(sittings, module="9A")
    assert result.passed_on == date(2025, 12, 10)
    assert result.counts_from == date(2025, 9, 8)
    assert module_usable_until(result.counts_from) == date(2035, 9, 8)


def test_module_11b_failed_14_october_2026_is_retaken_from_12_january_or_13_november() -> None:
    """REQ-703. Appendix II 1.11: 90 days, or 30 after Part-147 retraining.

    14 October 2026: 17 days to the end of October, 30 of November, 31 of
    December and 12 of January make 90; 17 and 13 of November make 30. The
    board's retake on 25 November 2026 after retraining is allowed; without
    retraining it is not.
    """
    failed = [Sitting(date(2026, 10, 14), multi_choice=71)]
    result = module_result(failed, module="11B")
    assert result.attempts_in_set == 1
    assert result.retake_from == earliest_retake(date(2026, 10, 14), retrained=False)
    assert result.retake_from == date(2027, 1, 12)
    assert result.retake_after_retraining_from == date(2026, 11, 13)
    check_attempt(
        failed, Sitting(date(2026, 11, 25), multi_choice=80, after_retraining=True), module="11B"
    )
    with pytest.raises(AttemptRefusedError):
        check_attempt(failed, Sitting(date(2026, 11, 25), multi_choice=80), module="11B")


def test_after_three_consecutive_failures_the_next_set_waits_a_year() -> None:
    """REQ-703. Appendix II 1.13: three consecutive attempts, 1 year between sets.

    Failed 1 February 2027, 2 May 2027 (90 days on) and 31 July 2027 (90
    days on): the next set from 31 July 2028. The board's "3 in 12 Months"
    is corrected: the text counts consecutive attempts, not a year.
    """
    sittings = [
        Sitting(date(2027, 2, 1), multi_choice=60),
        Sitting(date(2027, 5, 2), multi_choice=70),
        Sitting(date(2027, 7, 31), multi_choice=72),
    ]
    for count in range(1, 3):
        check_attempt(sittings[:count], sittings[count], module="16")
    result = module_result(sittings, module="16")
    assert result.attempts_in_set == 0
    assert result.retake_from == result.retake_after_retraining_from == date(2028, 7, 31)
    with pytest.raises(AttemptRefusedError):
        check_attempt(
            sittings,
            Sitting(date(2028, 7, 30), multi_choice=80, after_retraining=True),
            module="16",
        )
    check_attempt(sittings, Sitting(date(2028, 7, 31), multi_choice=80), module="16")


def test_a_passed_module_is_not_sat_again() -> None:
    """REQ-703. A module already passed has no further attempt to record."""
    with pytest.raises(AttemptRefusedError):
        check_attempt(
            [Sitting(date(2023, 10, 12), multi_choice=88)],
            Sitting(date(2024, 1, 20), multi_choice=90),
            module="1",
        )


# Basic experience: 66.A.30(a), (d), (f) and AMC 66.A.30(d).

ELLIE = [
    Period(date(2024, 4, 1), date(2024, 12, 31)),  # [Previous Employer], made up days
    Period(date(2025, 1, 6), date(2026, 11, 17)),  # [Your Organisation], joined 6 January 2025
]


def test_ellie_ward_has_31_of_36_months() -> None:
    """REQ-704. 66.A.30(a)1(i): B1.2 with no previous relevant training, 3 years.

    1 April to 31 December 2024 is 9 complete months; 6 January 2025 to 17
    November 2026 is 22 (6 January 2025 plus 22 months is 6 November 2026).
    31 of 36, as the board.
    """
    found = experience(ELLIE, category=Category.B1_2, route=Route.NONE, application_on=TODAY)
    assert (found.required_months, found.months, found.months_short) == (36, 31, 5)
    assert not found.meets_duration
    assert found.window_from == date(2016, 11, 18)
    assert found.earliest == date(2024, 4, 1)
    assert found.left_out == 0


def test_ellie_ward_has_her_recent_experience() -> None:
    """REQ-705. 66.A.30(d), AMC 66.A.30(d): 12 months, at least 6 in the last 12.

    All 31 months are within 7 years and 12 are in the 12 months from 18
    November 2025. The board's 22 counted the current employer only.
    """
    found = experience(ELLIE, category=Category.B1_2, route=Route.NONE, application_on=TODAY)
    assert (found.recent_months, found.recent_in_last_year) == (31, 12)
    assert found.meets_recent


def test_ellie_ward_meets_the_3_years_on_6_april_2027_if_she_carries_on() -> None:
    """REQ-704. 5 more months from 6 January 2025 plus 22: 27 months is 6 April 2027."""
    day = experience_complete_on(
        ELLIE[:1], category=Category.B1_2, route=Route.NONE, ongoing_from=date(2025, 1, 6)
    )
    assert day == date(2027, 4, 6)


def test_experience_older_than_10_years_is_left_out() -> None:
    """REQ-706. 66.A.30(f): 1 March 2015 to 28 February 2017, applying on 1 March 2026.

    The window opens on 1 March 2016: 12 months count and 12 are left out.
    """
    found = experience(
        [Period(date(2015, 3, 1), date(2017, 2, 28))],
        category=Category.B1_2,
        route=Route.NONE,
        application_on=date(2026, 3, 1),
    )
    assert (found.months, found.left_out) == (12, 12)
    assert found.earliest == date(2016, 3, 1)


def test_experience_that_ended_over_a_year_ago_is_not_recent() -> None:
    """REQ-705. AMC 66.A.30(d): 60 months to 31 December 2024 leave none in the last 12."""
    found = experience(
        [Period(date(2020, 1, 1), date(2024, 12, 31))],
        category=Category.B1_2,
        route=Route.NONE,
        application_on=TODAY,
    )
    assert found.meets_duration
    assert (found.recent_months, found.recent_in_last_year) == (60, 0)
    assert not found.meets_recent


def test_experience_on_other_aircraft_is_not_recent() -> None:
    """REQ-705. 66.A.30(d): recent experience is on aircraft of the category sought."""
    found = experience(
        [Period(date(2023, 1, 1), date(2026, 11, 17), on_category=False)],
        category=Category.B1_2,
        route=Route.NONE,
        application_on=TODAY,
    )
    assert found.meets_duration
    assert found.recent_months == 0


@pytest.mark.parametrize(
    ("category", "route", "months"),
    [
        (Category.B1_2, Route.NONE, 36),
        (Category.B1_2, Route.SKILLED_WORKER, 24),
        (Category.B1_2, Route.BASIC_COURSE, 12),
        (Category.B1_1, Route.NONE, 60),
        (Category.B2, Route.SKILLED_WORKER, 36),
        (Category.B1_3, Route.BASIC_COURSE, 24),
        (Category.B3, Route.NONE, 36),
        (Category.A2, Route.BASIC_COURSE, 12),
    ],
)
def test_the_experience_required_is_that_of_66_a_30_a(
    category: Category, route: Route, months: int
) -> None:
    """REQ-704. 66.A.30(a)1 and 2, by category and route."""
    found = experience([], category=category, route=route, application_on=TODAY)
    assert found.required_months == months


# Type training: Appendix III 1(a)(iv), 1(b)(v), 5(h), Section 6.


def test_ellie_ward_applies_for_the_c172_rating_by_9_march_2029() -> None:
    """REQ-707. Appendix III 1(a)(iv): theory started 9 March 2026, 3 years. As the board."""
    assert apply_by(date(2026, 3, 9)) == date(2029, 3, 9)


def test_the_earliest_element_sets_the_day_to_apply_by() -> None:
    """REQ-707. Theory 9 March, practical 13 April, on the job training 30 March 2026.

    Every element is started within the 3 years, so the theory, started
    first, ends first: 9 March 2029, as the On the Job Training board says.
    """
    assert apply_by(date(2026, 4, 13), date(2026, 3, 30), date(2026, 3, 9)) == date(2029, 3, 9)


def test_a_course_started_on_29_february_is_applied_for_by_28_february() -> None:
    """REQ-707. Ours: a limit is never longer than the text allows."""
    assert apply_by(date(2028, 2, 29)) == date(2031, 2, 28)


def test_type_examination_waits_30_days_then_60_then_a_year() -> None:
    """REQ-708. Appendix III 5(h)1, for the type examination route of 66.A.45(d).

    Failed 1 February 2027: from 3 March 2027 (27 days of February and 3 of
    March). Failed again 3 March: from 2 May 2027 (28, 30 and 2). Failed a
    third time 2 May: from 2 May 2028.
    """
    first, second, third = date(2027, 2, 1), date(2027, 3, 3), date(2027, 5, 2)
    assert type_examination_next([(first, False)]) == date(2027, 3, 3)
    assert type_examination_next([(first, False), (second, False)]) == date(2027, 5, 2)
    assert type_examination_next([(first, False), (second, False), (third, False)]) == date(
        2028, 5, 2
    )
    assert type_examination_next([(first, False), (second, True)]) is None


# On the job training: Appendix III Section 6 and its AMC, and the organisation's rules.


def test_of_40_tasks_at_most_20_come_before_the_theory_starts() -> None:
    """REQ-709. AMC to Section 6 of Appendix III, (5): up to 50%."""
    assert most_before_theory(40) == 20
    assert most_before_theory(41) == 20


def test_the_mentor_and_assessor_have_held_the_category_long_enough() -> None:
    """REQ-709. Ours, the organisation's settings: mentor 1 year, assessor 3 years.

    Sam Patel holds B1.2 from 9 September 2019 and Chris Moore from 2 June
    2014 (SampleData.md, made up). On 30 March 2026 both qualify. A category
    held from 29 February 2024 is held a year on 1 March 2025, not 28 February.
    """
    assert held_long_enough(date(2019, 9, 9), date(2026, 3, 30), 1)
    assert held_long_enough(date(2014, 6, 2), date(2026, 3, 30), 3)
    assert not held_long_enough(date(2024, 2, 29), date(2025, 2, 28), 1)
    assert held_long_enough(date(2024, 2, 29), date(2025, 3, 1), 1)


def test_a_failed_final_assessment_is_taken_again_after_3_months() -> None:
    """REQ-709. Ours, the organisation's settings, as the board: after 3 months.

    Failed 15 January 2027: from 15 April 2027, or the next day with
    additional training and a new mentor recommendation. Failed 30 November
    2026: 28 February 2027 would be short of 3 months, so 1 March 2027.
    """
    rules = AssessmentRules()
    assert next_assessment_from([date(2027, 1, 15)], rules, additional_training=False) == date(
        2027, 4, 15
    )
    assert next_assessment_from([date(2027, 1, 15)], rules, additional_training=True) == date(
        2027, 1, 16
    )
    assert next_assessment_from([date(2026, 11, 30)], rules, additional_training=False) == date(
        2027, 3, 1
    )
    strict = AssessmentRules(earlier_with_training=False)
    assert next_assessment_from([date(2027, 1, 15)], strict, additional_training=True) == date(
        2027, 4, 15
    )


def test_after_3_failures_the_whole_training_is_repeated() -> None:
    """REQ-709. Ours, the organisation's setting, as the board: after 3 failures."""
    failures = [date(2027, 1, 15), date(2027, 4, 15), date(2027, 7, 15)]
    assert next_assessment_from(failures, AssessmentRules(), additional_training=False) is None
    assert next_assessment_from(
        failures, AssessmentRules(failures_before_repeat=4), additional_training=False
    ) == date(2027, 10, 15)


def test_a_wait_never_ends_early() -> None:
    """REQ-703, REQ-709. Ours: 31 August plus 3 months is 1 December."""
    assert at_least_months(date(2026, 8, 31), 3) == date(2026, 12, 1)
    assert at_least_years(date(2028, 2, 29), 1) == date(2029, 3, 1)
