"""The time limits of the Part-66 licence route (REQ-700 to REQ-709).

Read in the UK text: UK Regulation (EU) No 1321/2014, Annex III (Part-66),
in the Civil Aviation Authority's Regulatory Library and its consolidated
edition (Fifth Edition, Amendment 2, September 2026), on 29 November 2026.

- 66.A.25(a) and Appendix I: the modules of each licence category. Appendix
  II, 1.4 and 2: which modules have essay questions.
- 66.A.25(d): the training courses and examinations "shall have been passed
  within 10 years prior to the application". Appendix II, 1.12: the period
  applies to each module, except a module passed as part of another
  category licence that has already been issued.
- Appendix II, 1.7 and 1.8: the pass mark is 75% for the multi-choice part
  and for each essay question. 1.9: only the part failed is retaken.
- Appendix II, 1.11: a failed module may not be retaken for at least 90
  days, or 30 days after retraining tailored to the failed subjects by a
  Part-147 organisation. 1.13: at most three consecutive attempts; further
  sets of three are allowed with a 1-year waiting period between sets.
- 66.A.30(a): the basic experience by category and route. (d) and AMC
  66.A.30(d): at least 1 year of recent experience on aircraft of the
  category sought, at least half of it in the 12 months before the
  application and the rest within 7 years. (f): all experience within the
  10 years before the application.
- Appendix III, 1(a)(iv) and 1(b)(v): theoretical and practical type
  training "started and completed within the 3 years preceding the
  application for a type rating endorsement". 4.1(g): the type training
  examination pass mark is 75%. Section 5(h): type examination attempts,
  30 days after the first failure and 60 after the second, three in a set,
  1 year between sets, and the examination and practical experience
  within 3 years. Section 6: on the job training within 3 years.
- AMC to Section 6 of Appendix III, (5): up to 50% of the required on the
  job training may be undertaken before the theoretical type training
  starts.

Ours, not the regulation's (design-system/Decisions.md, Phase 7 Licensing):

- A period that limits how long something may be used ends on the same day
  of the month, and on 28 February where there is no 29 February, so it is
  never longer than the text allows. A window "within N years prior to the
  application" includes the day N years before the application, as the
  2-year window of recency already does (``maintenance_experience``).
- A period one must wait is never shorter than the text says: a wait that
  would end on a day the month does not have ends on the first day of the
  next month.
- A module passed in parts counts from the earlier part, so that its use
  ends no later than the text allows.
- Experience is counted in complete calendar months of the periods
  recorded, overlaps counted once.
- The numbers the text does not give for on the job training (how long a
  mentor or assessor has held the category, when a failed final assessment
  may be taken again, after how many failures the training is repeated)
  are the organisation's settings, passed in here.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from airworthiness_rules.dates import BeyondCalendarError, add_days, add_months, add_years

PASS_MARK = 75  # Appendix II 1.7, 1.8; Appendix III 4.1(g)
MODULE_YEARS = 10  # 66.A.25(d)
RETAKE_DAYS = 90  # Appendix II 1.11
RETAKE_DAYS_AFTER_RETRAINING = 30  # Appendix II 1.11
ATTEMPTS_IN_A_SET = 3  # Appendix II 1.13; Appendix III 5(h)1
YEARS_BETWEEN_SETS = 1  # Appendix II 1.13; Appendix III 5(h)1
TYPE_EXAMINATION_WAITS = (30, 60)  # Appendix III 5(h)1
TYPE_TRAINING_YEARS = 3  # Appendix III 1(a)(iv), 1(b)(v), 5(h)2, Section 6
EXPERIENCE_YEARS = 10  # 66.A.30(f)
RECENT_MONTHS = 12  # 66.A.30(d)
RECENT_WITHIN_A_YEAR = 6  # AMC 66.A.30(d): at least 50% of the 12 months
RECENT_YEARS = 7  # AMC 66.A.30(d)


class Category(StrEnum):
    """The licence categories and subcategories whose modules Appendix I gives.

    Category L has its own appendices (VII and VIII), and B2L its system
    ratings: neither is built yet.
    """

    A1 = "A1"
    A2 = "A2"
    A3 = "A3"
    A4 = "A4"
    B1_1 = "B1.1"
    B1_2 = "B1.2"
    B1_3 = "B1.3"
    B1_4 = "B1.4"
    B2 = "B2"
    B3 = "B3"


class Route(StrEnum):
    """The three routes to basic experience of 66.A.30(a)."""

    NONE = "No Previous Relevant Technical Training"
    SKILLED_WORKER = "Training as a Skilled Worker in a Technical Trade"
    BASIC_COURSE = "Part-147 Approved Basic Training Course"


# Appendix I, 2. Modularisation, with the subjects as Appendix I names them.
SUBJECTS: dict[str, str] = {
    "1": "Mathematics",
    "2": "Physics",
    "3": "Electrical Fundamentals",
    "4": "Electronic Fundamentals",
    "5": "Digital Techniques and Electronic Instrument Systems",
    "6": "Materials and Hardware",
    "7A": "Maintenance Practices",
    "7B": "Maintenance Practices",
    "8": "Basic Aerodynamics",
    "9A": "Human Factors",
    "9B": "Human Factors",
    "10": "Aviation Legislation",
    "11A": "Turbine Aeroplane Aerodynamics, Structures and Systems",
    "11B": "Piston Aeroplane Aerodynamics, Structures and Systems",
    "11C": "Piston Aeroplane Aerodynamics, Structures and Systems",
    "12": "Helicopter Aerodynamics, Structures and Systems",
    "13": "Aircraft Aerodynamics, Structures and Systems",
    "14": "Propulsion",
    "15": "Gas Turbine Engine",
    "16": "Piston Engine",
    "17A": "Propeller",
    "17B": "Propeller",
}

_COMMON = ("1", "2", "3", "4", "5", "6", "7A", "8", "9A", "10")
_TURBINE_AEROPLANE = (*_COMMON, "11A", "15", "17A")
_PISTON_AEROPLANE = (*_COMMON, "11B", "16", "17A")
_TURBINE_HELICOPTER = (*_COMMON, "12", "15")
_PISTON_HELICOPTER = (*_COMMON, "12", "16")
MODULES: dict[Category, tuple[str, ...]] = {
    Category.A1: _TURBINE_AEROPLANE,
    Category.A2: _PISTON_AEROPLANE,
    Category.A3: _TURBINE_HELICOPTER,
    Category.A4: _PISTON_HELICOPTER,
    Category.B1_1: _TURBINE_AEROPLANE,
    Category.B1_2: _PISTON_AEROPLANE,
    Category.B1_3: _TURBINE_HELICOPTER,
    Category.B1_4: _PISTON_HELICOPTER,
    Category.B2: (*_COMMON, "13", "14"),
    Category.B3: ("1", "2", "3", "4", "5", "6", "7B", "8", "9B", "10", "11C", "16", "17B"),
}

# Appendix II, 1.4 and 2: the modules examined with essay questions as well.
ESSAY_MODULES = frozenset({"7A", "7B", "9A", "9B", "10"})

# 66.A.30(a)1 and 2: months of practical maintenance experience on operating
# aircraft, by route.
_SHORTER = {Route.NONE: 36, Route.SKILLED_WORKER: 24, Route.BASIC_COURSE: 12}
_LONGER = {Route.NONE: 60, Route.SKILLED_WORKER: 36, Route.BASIC_COURSE: 24}
EXPERIENCE_MONTHS: dict[Category, dict[Route, int]] = {
    Category.A1: _SHORTER,
    Category.A2: _SHORTER,
    Category.A3: _SHORTER,
    Category.A4: _SHORTER,
    Category.B1_2: _SHORTER,
    Category.B1_4: _SHORTER,
    Category.B3: _SHORTER,
    Category.B1_1: _LONGER,
    Category.B1_3: _LONGER,
    Category.B2: _LONGER,
}


def at_least_years(start: date, years: int) -> date:
    """Return the day a wait of ``years`` years from ``start`` is over (ours).

    29 February waits until 1 March of a year that has none, never 28 February.
    """
    if not date.min.year <= start.year + years <= date.max.year:
        raise BeyondCalendarError(f"{years} years after {start} is not a date")
    try:
        return start.replace(year=start.year + years)
    except ValueError:
        return date(start.year + years, 3, 1)


def at_least_months(start: date, months: int) -> date:
    """Return the day a wait of ``months`` months from ``start`` is over (ours).

    31 August plus 3 months is 1 December, not 30 November.
    """
    landed = add_months(start, months)
    if landed.day != start.day:
        return landed + timedelta(days=1)
    return landed


def within_years_before(earlier: date, application_on: date, years: int) -> bool:
    """Return whether ``earlier`` falls within ``years`` years before ``application_on``.

    The window includes the day ``years`` years before and the day itself.
    """
    return add_years(application_on, -years) <= earlier <= application_on


# Basic examinations (66.A.25, Appendix II)


def module_usable_until(passed_on: date) -> date:
    """Return the last day an application may use a module passed on ``passed_on``.

    66.A.25(d): passed within 10 years prior to the application. 12 October
    2023 is usable until 12 October 2033.
    """
    return add_years(passed_on, MODULE_YEARS)


def modules_for(category: Category) -> tuple[str, ...]:
    """Return the modules of ``category`` in the order of Appendix I."""
    return MODULES[category]


def essay_required(module: str) -> bool:
    """Return whether ``module`` is examined with essay questions (Appendix II 1.4)."""
    return module in ESSAY_MODULES


@dataclass(frozen=True)
class Sitting:
    """One attempt at one module: the day and the marks of the parts sat.

    A part not sat at this attempt has no mark. ``after_retraining`` marks
    an attempt that follows retraining by a Part-147 organisation tailored
    to the failed subjects (Appendix II 1.11).
    """

    on: date
    multi_choice: int | None = None
    essay: int | None = None
    after_retraining: bool = False

    def __post_init__(self) -> None:
        for mark in (self.multi_choice, self.essay):
            if mark is not None and not 0 <= mark <= 100:
                raise ValueError("A mark is a percentage from 0 to 100")
        if self.multi_choice is None and self.essay is None:
            raise ValueError("An attempt sits at least one part")

    @property
    def failed(self) -> bool:
        """Return whether a part sat at this attempt was failed."""
        return any(mark is not None and mark < PASS_MARK for mark in self.marks)

    @property
    def marks(self) -> tuple[int | None, int | None]:
        return self.multi_choice, self.essay


@dataclass(frozen=True)
class ModuleResult:
    """Where one module stands after the attempts recorded.

    ``retake_from`` is the first day of the next attempt, and
    ``retake_after_retraining_from`` the first day of one that follows
    Part-147 retraining tailored to the failed subjects (Appendix II 1.11).
    After a third failure in a set both are a year on (1.13).
    """

    passed_on: date | None
    counts_from: date | None
    attempts_in_set: int
    retake_from: date | None
    retake_after_retraining_from: date | None

    @property
    def passed(self) -> bool:
        return self.passed_on is not None


def _part_passed_on(sittings: Sequence[Sitting], part: int) -> date | None:
    for sitting in sittings:
        mark = sitting.marks[part]
        if mark is not None and mark >= PASS_MARK:
            return sitting.on
    return None


def earliest_retake(failed_on: date, *, retrained: bool) -> date:
    """Return the first day a module failed on ``failed_on`` may be sat again.

    Appendix II 1.11: not for at least 90 days, or 30 days after Part-147
    retraining. 14 October 2026 is 12 January 2027, or 13 November 2026.
    """
    return add_days(failed_on, RETAKE_DAYS_AFTER_RETRAINING if retrained else RETAKE_DAYS)


def module_result(sittings: Iterable[Sitting], *, module: str) -> ModuleResult:
    """Return whether a module is passed, from when it counts, and when it may be sat next.

    A module is passed when each part it has is passed, at the same attempt
    or at different ones (Appendix II 1.9). Its use is counted from the
    earlier part (ours). Attempts are counted in sets of three consecutive
    attempts; after a third failure in a set the next set waits a year from
    that failure (Appendix II 1.13).
    """
    ordered = sorted(sittings, key=_on)
    parts = (0, 1) if essay_required(module) else (0,)
    passed = [_part_passed_on(ordered, part) for part in parts]
    if all(day is not None for day in passed):
        dates = [day for day in passed if day is not None]
        return ModuleResult(max(dates), min(dates), 0, None, None)
    in_set = 0
    retake: tuple[date, date] | None = None
    for sitting in ordered:
        in_set += 1
        if not sitting.failed:
            continue
        if in_set == ATTEMPTS_IN_A_SET:
            year = at_least_years(sitting.on, YEARS_BETWEEN_SETS)
            retake = (year, year)
            in_set = 0
        else:
            retake = (
                earliest_retake(sitting.on, retrained=False),
                earliest_retake(sitting.on, retrained=True),
            )
    if retake is None:
        return ModuleResult(None, None, in_set, None, None)
    return ModuleResult(None, None, in_set, *retake)


class AttemptRefusedError(ValueError):
    """An attempt dated before the rules allow it."""


def check_attempt(earlier: Iterable[Sitting], attempt: Sitting, *, module: str) -> None:
    """Refuse an attempt that Appendix II 1.11 and 1.13 do not allow on its day."""
    check_day(earlier, attempt.on, after_retraining=attempt.after_retraining, module=module)


def check_day(earlier: Iterable[Sitting], on: date, *, after_retraining: bool, module: str) -> None:
    """Refuse an attempt, sat or booked, on a day the rules do not allow.

    Only the attempts before it count: one recorded late, for history, is
    checked against what came before it.
    """
    recorded = list(earlier)
    if any(sitting.on == on for sitting in recorded):
        raise AttemptRefusedError("An Attempt at This Module Is Already Recorded on This Day")
    result = module_result([s for s in recorded if s.on < on], module=module)
    if result.passed:
        raise AttemptRefusedError("This Module Is Already Passed")
    if result.retake_from is None or result.retake_after_retraining_from is None:
        return
    if result.attempts_in_set == 0 and on < result.retake_from:
        raise AttemptRefusedError(
            "Three Consecutive Attempts Were Failed: The Next Set Waits 1 Year"
        )
    allowed = result.retake_after_retraining_from if after_retraining else result.retake_from
    if on < allowed:
        raise AttemptRefusedError(
            "A Failed Module Is Not Sat Again for 90 Days, or 30 Days After Part-147 Retraining"
        )


def _on(sitting: Sitting) -> date:
    return sitting.on


def usable_on(result: ModuleResult, application_on: date, *, used_for_issued_licence: bool) -> bool:
    """Return whether a passed module can support an application on ``application_on``.

    Appendix II 1.12: a module passed as part of another category licence
    already issued is not limited.
    """
    if result.counts_from is None:
        return False
    if used_for_issued_licence:
        return True
    return within_years_before(result.counts_from, application_on, MODULE_YEARS)


# Basic experience (66.A.30)


@dataclass(frozen=True)
class Period:
    """A period of practical maintenance experience, from its first day to its last.

    ``on_category`` marks experience on aircraft of the category or
    subcategory sought, which alone is recent experience (66.A.30(d)).
    """

    first: date
    last: date
    on_category: bool = True

    def __post_init__(self) -> None:
        if self.last < self.first:
            raise ValueError("A period ends on or after its first day")


def full_months(periods: Iterable[Period], *, since: date, before: date) -> int:
    """Count complete calendar months of ``periods`` from ``since`` to before ``before``.

    Overlapping periods are counted once. A part month at either end of a
    block is not counted (ours).
    """
    blocks: list[tuple[date, date]] = []
    for period in sorted(periods, key=lambda one: one.first):
        first, stop = max(period.first, since), min(period.last + timedelta(days=1), before)
        if first >= stop:
            continue
        if blocks and first <= blocks[-1][1]:
            blocks[-1] = (blocks[-1][0], max(blocks[-1][1], stop))
        else:
            blocks.append((first, stop))
    total = 0
    for first, stop in blocks:
        candidate = (stop.year - first.year) * 12 + stop.month - first.month
        total += candidate - (add_months(first, candidate) > stop)
    return total


@dataclass(frozen=True)
class Experience:
    """Basic experience for an application on a given day."""

    required_months: int
    months: int
    recent_months: int
    recent_in_last_year: int
    window_from: date
    earliest: date | None
    left_out: int

    @property
    def meets_duration(self) -> bool:
        return self.months >= self.required_months

    @property
    def meets_recent(self) -> bool:
        return self.recent_months >= RECENT_MONTHS and self.recent_in_last_year >= (
            RECENT_WITHIN_A_YEAR
        )

    @property
    def months_short(self) -> int:
        return max(0, self.required_months - self.months)


def experience(
    periods: Sequence[Period], *, category: Category, route: Route, application_on: date
) -> Experience:
    """Assess basic experience for an application on ``application_on`` (66.A.30).

    The application day itself is not counted. Only experience within the 10
    years before counts (66.A.30(f)). Recent experience is on aircraft of
    the category, within 7 years, with at least 6 months in the last 12
    (66.A.30(d), AMC 66.A.30(d)).
    """
    window_from = add_years(application_on, -EXPERIENCE_YEARS)
    months = full_months(periods, since=window_from, before=application_on)
    everything = full_months(periods, since=date.min, before=application_on)
    on_category = [period for period in periods if period.on_category]
    recent = full_months(
        on_category, since=add_years(application_on, -RECENT_YEARS), before=application_on
    )
    last_year = full_months(on_category, since=add_years(application_on, -1), before=application_on)
    counted = [period.first for period in periods if period.last >= window_from]
    return Experience(
        EXPERIENCE_MONTHS[category][route],
        months,
        recent,
        last_year,
        window_from,
        max(min(counted), window_from) if counted else None,
        everything - months,
    )


def experience_complete_on(
    periods: Sequence[Period], *, category: Category, route: Route, ongoing_from: date
) -> date | None:
    """Return the first application day on which the duration is met if work goes on.

    ``periods`` are the other periods; the one that began on ``ongoing_from``
    is taken to continue unbroken, so the day is a forecast, not a record.
    The count only grows on a monthly anniversary of ``ongoing_from``, so
    those are the days tried. None if the 10-year window means it is never
    met within ten years and the months required.
    """
    ongoing = [*periods, Period(ongoing_from, date(9999, 12, 30))]
    limit = EXPERIENCE_MONTHS[category][route] + 12 * EXPERIENCE_YEARS
    for months in range(limit + 1):
        day = add_months(ongoing_from, months)
        found = experience(ongoing, category=category, route=route, application_on=day)
        if found.meets_duration:
            return day
    return None


# Type training (66.A.45, Appendix III)


def apply_by(*starts: date) -> date:
    """Return the last day a type rating may be applied for with these elements.

    Each element was started within the 3 years preceding the application
    (Appendix III 1(a)(iv), 1(b)(v), Section 6), so the earliest start
    governs. Theory starting 9 March 2026: apply by 9 March 2029.
    """
    if not starts:
        raise ValueError("At least one element has started")
    return add_years(min(starts), TYPE_TRAINING_YEARS)


def type_examination_next(results: Iterable[tuple[date, bool]]) -> date | None:
    """Return the first day a type examination may be sat again (Appendix III 5(h)1).

    30 days after the first failure of a set, 60 after the second, and a
    year after the third, when a new set of three begins. None once passed.
    """
    in_set = 0
    next_from: date | None = None
    for on, passed in sorted(results):
        if passed:
            return None
        in_set += 1
        if in_set == ATTEMPTS_IN_A_SET:
            next_from = at_least_years(on, YEARS_BETWEEN_SETS)
            in_set = 0
        else:
            next_from = add_days(on, TYPE_EXAMINATION_WAITS[in_set - 1])
    return next_from


# On the job training (Appendix III Section 6 and its AMC)


def most_before_theory(tasks_required: int) -> int:
    """Return how many tasks may be done before the theoretical type training starts.

    AMC to Section 6 of Appendix III, (5): up to 50% of the required on the
    job training. Of 40 tasks, 20.
    """
    if tasks_required < 1:
        raise ValueError("A programme requires at least one task")
    return tasks_required // 2


def held_long_enough(held_since: date, on: date, years: int) -> bool:
    """Return whether a category held since ``held_since`` is held ``years`` years by ``on``."""
    return at_least_years(held_since, years) <= on


class AssessmentRefusedError(ValueError):
    """A final assessment the organisation's rules do not allow on its day."""


@dataclass(frozen=True)
class AssessmentRules:
    """The organisation's own rules for a failed final assessment (ours, decision 6)."""

    retake_months: int = 3
    earlier_with_training: bool = True
    failures_before_repeat: int = 3


def next_assessment_from(
    failures: Sequence[date], rules: AssessmentRules, *, additional_training: bool
) -> date | None:
    """Return the first day the final assessment may be taken again.

    None when the failures reach the organisation's limit and the whole
    training is to be repeated. With additional training and a new mentor
    recommendation an earlier assessment is allowed where the organisation
    allows it.
    """
    if not failures:
        raise ValueError("Only a failed assessment is taken again")
    if len(failures) >= rules.failures_before_repeat:
        return None
    last = max(failures)
    if additional_training and rules.earlier_with_training:
        return add_days(last, 1)
    return at_least_months(last, rules.retake_months)
