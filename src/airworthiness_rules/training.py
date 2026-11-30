"""When recurrent training falls due (REQ-582 to REQ-584).

Read in the UK text in the Civil Aviation Authority Regulatory Library on
29 November 2026:

- AMC4 145.A.30(e) (CAA ORS9 Decision No. 38): initial safety training,
  which includes human factors, is completed before the job function is
  started; staff newly and directly employed who work under direct
  supervision may be trained within 6 months of joining. Recurrent training
  is given within each 2-year period.
- 145.A.35(d): certifying staff and support staff receive sufficient
  recurrent training in each 2-year period (read 27 November 2026).
- AMC5 145.A.30(e): the organisation assesses whether training such as
  Electrical Wiring Interconnection System training is needed, with
  AMC 20-22 as guidance. It gives no period.
- Fuel Tank Safety: Appendix IV to AMC5 145.A.30(e), sections A to D, gives
  the phases and periods for specified Part-145 work. The sample organisation
  adopts this cycle for the staff groups it selects.

A Part-CAO is given no training period at all: CAO.A.040 gives none for
certifying staff, and AMC1 CAO.A.035(e) asks only that initial and
recurrent training be given and recorded. So every cycle here is the
organisation's own setting, with the board's value as its default
(Decisions.md, Canvas Build, decision 6), and is shown with the reference
it was taken from.

A cycle is a run of initial stages, each first due a number of months
after joining, then a renewal every so many months from the last
completion of the final stage, or of a recurrent session. A completion
keeps the renewal date worked out when it was recorded, so a later change
to the cycle does not move a date already given.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date

from airworthiness_rules.dates import add_months, days_between
from airworthiness_rules.programme import Flag

RECURRENT = "Recurrent"


@dataclass(frozen=True)
class Stage:
    """An initial stage of a training cycle, first due a number of months after joining.

    With no months, the stage has no date of its own, such as continuation
    training due before the first authorisation.
    """

    name: str
    months_from_joining: int | None


@dataclass(frozen=True)
class Cycle:
    """The stages and renewal interval of one training subject."""

    key: str
    title: str
    stages: tuple[Stage, ...]
    interval_months: int | None
    reference: str

    @property
    def stage_names(self) -> tuple[str, ...]:
        return (*(stage.name for stage in self.stages), RECURRENT)

    def with_interval(self, months: int | None) -> "Cycle":
        return replace(self, interval_months=months)

    def with_first_due(self, months: int | None) -> "Cycle":
        """Return the cycle with its first stage due ``months`` after joining."""
        first, *rest = self.stages
        return replace(self, stages=(Stage(first.name, months), *rest))

    def renews(self, stage: str) -> bool:
        """Return whether completing ``stage`` starts the renewal interval."""
        return stage in (self.stages[-1].name, RECURRENT)


HUMAN_FACTORS = Cycle(
    "human_factors",
    "Human Factors",
    (Stage("Initial", 6),),
    24,
    "AMC4 145.A.30(e)",
)
EWIS = Cycle(
    "ewis",
    "Electrical Wiring Interconnection System",
    (Stage("Initial", None),),
    24,
    "AMC5 145.A.30(e); 24 Months Set by the Organisation",
)
FUEL_TANK_SAFETY = Cycle(
    "fuel_tank_safety",
    "Fuel Tank Safety",
    (Stage("Phase 1", 6), Stage("Phase 2", 12)),
    24,
    "Appendix IV to AMC5 145.A.30(e), Applicable Part-145 Work",
)
CONTINUATION = Cycle(
    "continuation",
    "Continuation Training",
    (Stage("Before First Authorisation", None),),
    24,
    "145.A.35(d)",
)
CYCLES: tuple[Cycle, ...] = (HUMAN_FACTORS, EWIS, FUEL_TANK_SAFETY, CONTINUATION)
BY_KEY = {cycle.key: cycle for cycle in CYCLES}


@dataclass(frozen=True)
class Completion:
    """One completed session: its stage, the day, and the renewal date it was given."""

    stage: str
    completed_on: date
    due_on: date | None


@dataclass(frozen=True)
class Next:
    """What is next for one person in one subject, and by when, if a day can be given."""

    stage: str
    on: date | None


def renewal_due(cycle: Cycle, stage: str, completed_on: date) -> date | None:
    """Return the renewal date a completion is given when it is recorded.

    Only the final initial stage, or a recurrent session, starts the
    interval. An earlier stage, such as Fuel Tank Safety Phase 1, renews
    nothing: the next stage is due from the day of joining.
    """
    if stage not in cycle.stage_names:
        raise ValueError(f"{stage} is not a stage of {cycle.title}")
    if not cycle.renews(stage) or cycle.interval_months is None:
        return None
    return add_months(completed_on, cycle.interval_months)


def next_due(cycle: Cycle, *, joined: date | None, completions: Iterable[Completion]) -> Next:
    """Return the next stage due and its date.

    The latest completion that renews gives the date it was recorded with.
    Before any has, the first stage not yet completed is due its months
    after joining; with no day of joining, or a stage with no months, no
    date can be given.
    """
    done = list(completions)
    renewing = [item for item in done if cycle.renews(item.stage)]
    if renewing:
        latest = max(renewing, key=lambda item: item.completed_on)
        return Next(RECURRENT, latest.due_on)
    completed = {item.stage for item in done}
    for stage in cycle.stages:
        if stage.name not in completed:
            if joined is None or stage.months_from_joining is None:
                return Next(stage.name, None)
            return Next(stage.name, add_months(joined, stage.months_from_joining))
    return Next(RECURRENT, None)  # pragma: no cover  the last stage always renews


def training_flag(today: date, due: date, lead_days: int) -> Flag:
    """Return the flag of a due date: Overdue after it, Due on it, Due Soon within the lead time."""
    remaining = days_between(today, due)
    if remaining < 0:
        return Flag.OVERDUE
    if remaining == 0:
        return Flag.DUE
    return Flag.DUE_SOON if remaining <= lead_days else Flag.NONE
