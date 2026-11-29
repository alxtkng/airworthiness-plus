"""Alternative tooling and tooling need evaluations (REQ-464 to REQ-467).

Part-CAO: the organisation holds the tools the maintenance data specifies, or verified
equivalents listed in its exposition, for day-to-day maintenance, and has a procedure for
access to tools used only occasionally (CAO.A.050(a)(1), (2); AMC1 CAO.A.050(a)). A change
of tools controlled through the exposition's procedure is described to the Civil Aviation
Authority within 15 days of the change (CAO.A.105(b)).

Part-145: the tool the manufacturer specifies is used unless an alternative is agreed by
the Civil Aviation Authority through exposition procedures (145.A.40(a)).
"""

from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from django.db import connection, transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.logistics.services import maintenance_approvals
from airworthiness_plus.organisations.models import Approval, ApprovalType, Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.tooling import status as tool_status
from airworthiness_plus.tooling.assessment_models import (
    STEPS,
    AlternativeOutcome,
    AlternativeStep,
    AlternativeToolAssessment,
    AlternativeToolDecision,
    AlternativeToolStep,
    Availability,
    ToolingEvaluation,
    ToolingNeed,
)
from airworthiness_plus.tooling.models import Tool
from airworthiness_rules.dates import days_between
from airworthiness_rules.intervals import Limit, Unit
from airworthiness_rules.programme import Thresholds, limit_flag

# CAO.A.105(b): within 15 days from the day on which the change took place.
NOTIFY_DAYS = 15


class RefusedError(ValueError):
    """What was sent does not agree with the tooling records."""


def _not_future(day: date, what: str) -> None:
    if day > aircraft_services.today():
        raise RefusedError(f"{what} Cannot Be in the Future")


def _lock(key: UUID) -> None:
    # The application may not update these rows, so the record is locked by its key.
    with connection.cursor() as cursor:
        cursor.execute("SELECT logistics_lock_stock('tooling-assessment', %s)", [key])


def _approval_on(organisation: Organisation, kind: str, day: date) -> tuple[Approval, str]:
    for approval in maintenance_approvals(organisation, day):
        if approval.approval == kind and (reference := approval.reference_on(day)):
            return approval, reference
    raise RefusedError(f"The Organisation Held No {kind} Maintenance Approval on This Day")


def _person_on(person: Person, organisation: Organisation, day: date) -> None:
    if person.organisation_id != organisation.id:
        raise RefusedError("Choose a Person of This Organisation")
    if (person.joined_on and person.joined_on > day) or (person.left_on and person.left_on < day):
        raise RefusedError(f"{person.full_name} Was Not With the Organisation on That Day")


# Alternative tooling


def step_label(step: str, approval_type: str) -> str:
    """Return what the exposition step is under the approval the assessment is made for."""
    if step != AlternativeStep.EXPOSITION:
        return step
    if approval_type == ApprovalType.PART_145:
        return "Agreed Through the Exposition Procedure"
    return "Listed in the Exposition"


def next_reference(organisation: Organisation, year: int) -> str:
    """Return the next reference of the year: 2026-A01, 2026-A02 and so on. Ours."""
    taken = AlternativeToolAssessment.objects.filter(
        organisation=organisation, reference__startswith=f"{year}-A"
    ).values_list("reference", flat=True)
    highest = max((int(one.split("-A", 1)[1]) for one in taken), default=0)
    return f"{year}-A{highest + 1:02d}"


@transaction.atomic
def start(
    organisation: Organisation,
    *,
    approval: str,
    named_tool: str,
    data_reference: str,
    alternative: str,
    assessor: Person,
    started_on: date,
) -> AlternativeToolAssessment:
    """Start the assessment of an alternative tool, under one maintenance approval."""
    _lock(organisation.pk)
    _not_future(started_on, "The Start")
    term, reference = _approval_on(organisation, approval, started_on)
    _person_on(assessor, organisation, started_on)
    return AlternativeToolAssessment.objects.create(
        organisation=organisation,
        reference=next_reference(organisation, started_on.year),
        approval=term,
        approval_reference=reference,
        named_tool=named_tool.strip(),
        data_reference=data_reference.strip(),
        alternative=alternative.strip(),
        assessor=assessor,
        assessor_name=assessor.full_name,
        assessor_licence=assessor.licence,
        started_on=started_on,
    )


def recorded_steps(assessment: AlternativeToolAssessment) -> dict[str, AlternativeToolStep]:
    return {one.step: one for one in assessment.steps.all()}


def next_step(assessment: AlternativeToolAssessment) -> AlternativeStep | None:
    done = recorded_steps(assessment)
    for step in STEPS:
        if step not in done:
            return step
    return None


@transaction.atomic
def record_step(
    assessment: AlternativeToolAssessment,
    *,
    done_on: date,
    satisfactory: bool,
    evidence: str,
    tool: Tool | None = None,
) -> AlternativeToolStep:
    """Record the next step of the assessment, once, after the step before it."""
    _lock(assessment.pk)
    if AlternativeToolDecision.objects.filter(assessment=assessment).exists():
        raise RefusedError("The Assessment Is Decided. No Step Is Added")
    step = next_step(assessment)
    if step is None:
        raise RefusedError("Every Step Is Recorded. Record the Decision")
    done = recorded_steps(assessment)
    earlier = [done[one] for one in STEPS[: STEPS.index(step)]]
    if any(not one.satisfactory for one in earlier):
        raise RefusedError("An Earlier Step Was Not Satisfactory. Record the Rejection")
    _not_future(done_on, "The Step")
    floor = max([assessment.started_on, *(one.done_on for one in earlier)])
    if done_on < floor:
        raise RefusedError("A Step Cannot Be Dated Before the Step Before It")
    if step == AlternativeStep.ACCEPTANCE:
        # The accepted tool is entered in the register and controlled (CAO.A.050(b);
        # AMC 145.A.40(a)).
        if tool is None or tool.organisation_id != assessment.organisation_id:
            raise RefusedError("Choose the Tool It Was Entered As in the Register")
    elif tool is not None:
        raise RefusedError("A Tool Is Chosen Only at Acceptance")
    return AlternativeToolStep.objects.create(
        organisation_id=assessment.organisation_id,
        assessment=assessment,
        step=step,
        done_on=done_on,
        satisfactory=satisfactory,
        evidence=evidence.strip(),
        tool=tool,
    )


@transaction.atomic
def decide(
    assessment: AlternativeToolAssessment, *, outcome: str, decided_on: date, reason: str
) -> AlternativeToolDecision:
    """Release the alternative for use, or reject it. Recorded once."""
    _lock(assessment.pk)
    if AlternativeToolDecision.objects.filter(assessment=assessment).exists():
        raise RefusedError("The Assessment Is Already Decided")
    _not_future(decided_on, "The Decision")
    done = recorded_steps(assessment)
    if outcome == AlternativeOutcome.RELEASED:
        missing = [
            step_label(step, assessment.approval.approval)
            for step in STEPS
            if step not in done or not done[step].satisfactory
        ]
        if missing:
            raise RefusedError(f"Released Only With Every Step Satisfactory: {', '.join(missing)}")
    elif outcome != AlternativeOutcome.REJECTED:
        raise RefusedError("Choose Released or Rejected")
    if decided_on < max([assessment.started_on, *(one.done_on for one in done.values())]):
        raise RefusedError("The Decision Cannot Be Dated Before the Last Step")
    return AlternativeToolDecision.objects.create(
        organisation_id=assessment.organisation_id,
        assessment=assessment,
        outcome=outcome,
        decided_on=decided_on,
        reason=reason.strip(),
    )


def released(assessment: AlternativeToolAssessment) -> bool:
    decision = getattr(assessment, "decision", None)
    return decision is not None and decision.outcome == AlternativeOutcome.RELEASED


def assessment_status(assessment: AlternativeToolAssessment) -> str:
    decision = getattr(assessment, "decision", None)
    if decision is not None:
        if decision.outcome == AlternativeOutcome.RELEASED:
            return "Released"
        done = recorded_steps(assessment)
        last = next(
            (step for step in reversed(STEPS) if step in done),
            None,
        )
        return (
            f"Rejected at {step_label(last, assessment.approval.approval)}"
            if last
            else ("Rejected")
        )
    step = next_step(assessment)
    if step is None:
        return "In Progress, Decision"
    return f"In Progress, {step_label(step, assessment.approval.approval)}"


@dataclass(frozen=True)
class Notice:
    """When the Civil Aviation Authority is to be told of the exposition change."""

    due_on: date
    days: int
    flag: str


def notice(assessment: AlternativeToolAssessment, today: date, lead_days: int) -> Notice | None:
    """Part-CAO: 15 days from the change to the exposition (CAO.A.105(b))."""
    if assessment.approval.approval != ApprovalType.PART_CAO:
        return None
    step = recorded_steps(assessment).get(AlternativeStep.EXPOSITION)
    if step is None or not step.satisfactory:
        return None
    due = step.done_on + timedelta(days=NOTIFY_DAYS)
    remaining = days_between(today, due)
    flag = limit_flag(Limit(Unit.CALENDAR, due, remaining), Thresholds(days=lead_days))
    return Notice(due, remaining, flag.value)


# Tooling need evaluations


@transaction.atomic
def evaluate(
    organisation: Organisation,
    *,
    type_rating: str,
    approval: str,
    evaluated_on: date,
    evaluator: Person,
    basis: str,
) -> ToolingEvaluation:
    """Start an evaluation of the tools one type rating needs."""
    _not_future(evaluated_on, "The Evaluation")
    term, reference = _approval_on(organisation, approval, evaluated_on)
    _person_on(evaluator, organisation, evaluated_on)
    return ToolingEvaluation.objects.create(
        organisation=organisation,
        type_rating=type_rating.strip(),
        approval=term,
        approval_reference=reference,
        evaluated_on=evaluated_on,
        evaluator=evaluator,
        evaluator_name=evaluator.full_name,
        basis=basis.strip(),
    )


def current_evaluation(organisation: Organisation, type_rating: str) -> ToolingEvaluation | None:
    return (
        ToolingEvaluation.objects.filter(organisation=organisation, type_rating=type_rating)
        .order_by("-evaluated_on", "-recorded_at")
        .first()
    )


@transaction.atomic
def add_need(
    evaluation: ToolingEvaluation,
    *,
    task: str,
    data_reference: str,
    named_tool: str,
    control: str,
    occasional: bool,
    availability: str,
    tool: Tool | None = None,
    assessment: AlternativeToolAssessment | None = None,
    arrangement: str = "",
) -> ToolingNeed:
    """Add one task to the evaluation that stands for its type rating."""
    _lock(evaluation.pk)
    organisation = Organisation.objects.get(pk=evaluation.organisation_id)
    if current_evaluation(organisation, evaluation.type_rating) != evaluation:
        raise RefusedError("A Later Evaluation Stands for This Type Rating. Add the Task There")
    arrangement = arrangement.strip()
    if availability == Availability.HELD:
        if tool is None or tool.organisation_id != organisation.id:
            raise RefusedError("Choose the Tool That Is Held")
        assessment = None
    elif availability == Availability.ALTERNATIVE:
        if assessment is None or assessment.organisation_id != organisation.id:
            raise RefusedError("Choose the Alternative Tool Assessment")
        tool = None
    elif availability == Availability.ACCESS:
        if not occasional:
            # CAO.A.050(a)(1), AMC1 CAO.A.050(a): day-to-day tools are held.
            raise RefusedError(
                "A Tool for Day-to-Day Maintenance Is Held. The Access Procedure Is Only for "
                "Tools Used Occasionally"
            )
        if not arrangement:
            raise RefusedError("Say How the Tool Is Obtained When Needed")
        tool = assessment = None
    elif availability == Availability.NOT_YET:
        tool = assessment = None
    else:
        raise RefusedError("Choose How the Tool Is Available")
    return ToolingNeed.objects.create(
        organisation=organisation,
        evaluation=evaluation,
        task=task.strip(),
        data_reference=data_reference.strip(),
        named_tool=named_tool.strip(),
        control=control,
        occasional=occasional,
        availability=availability,
        tool=tool,
        assessment=assessment,
        arrangement=arrangement,
    )


@dataclass(frozen=True)
class NeedLine:
    need: ToolingNeed
    met: bool
    shown: str
    note: str


def need_line(need: ToolingNeed, today: date, lead_days: int) -> NeedLine:
    """Return whether the task's tool is available today, and how the page says it."""
    if need.availability == Availability.HELD and need.tool is not None:
        evaluation = need.evaluation
        label = tool_status.label(
            need.tool, evaluation.approval, evaluation.approval_reference, today, lead_days
        )
        if label.restricted:
            return NeedLine(need, False, "Held, Unserviceable", f"Tool {need.tool.asset_id}")
        return NeedLine(need, True, "Held", f"Tool {need.tool.asset_id}")
    if need.availability == Availability.ALTERNATIVE and need.assessment is not None:
        if released(need.assessment):
            return NeedLine(need, True, "Alternative Tool", need.assessment.reference)
        return NeedLine(
            need,
            False,
            "Not Yet Available",
            f"Alternative Tool {need.assessment.reference} {assessment_status(need.assessment)}",
        )
    if need.availability == Availability.ACCESS:
        return NeedLine(need, True, "Access Procedure", need.arrangement)
    return NeedLine(need, False, "Not Yet Available", need.arrangement)


@dataclass(frozen=True)
class TypeLine:
    type_rating: str
    evaluation: ToolingEvaluation | None
    lines: list[NeedLine]

    @property
    def tasks(self) -> int:
        return len(self.lines)

    @property
    def held(self) -> int:
        return sum(
            1 for line in self.lines if line.met and line.shown in ("Held", "Alternative Tool")
        )

    @property
    def access(self) -> int:
        return sum(1 for line in self.lines if line.shown == "Access Procedure")

    @property
    def not_yet(self) -> int:
        return sum(1 for line in self.lines if not line.met)

    @property
    def status(self) -> str:
        if self.evaluation is None:
            return "Not Evaluated"
        if not self.lines:
            return "No Tasks Recorded"
        return "Complete" if self.not_yet == 0 else "Gap"

    @property
    def gaps(self) -> str:
        return ", ".join(line.need.named_tool for line in self.lines if not line.met)


def by_type_rating(organisation: Organisation, today: date) -> list[TypeLine]:
    """Every type rating of the fleet and every one evaluated, those with a gap first."""
    ratings = set(
        Aircraft.objects.filter(organisation=organisation).values_list("type_rating", flat=True)
    ) | set(
        ToolingEvaluation.objects.filter(organisation=organisation).values_list(
            "type_rating", flat=True
        )
    )
    found = []
    for rating in sorted(ratings):
        evaluation = current_evaluation(organisation, rating)
        lines = []
        if evaluation is not None:
            lines = [
                need_line(need, today, organisation.due_soon_days)
                for need in evaluation.needs.select_related("tool", "assessment")
            ]
        found.append(TypeLine(rating, evaluation, lines))
    order = {"Not Evaluated": 0, "Gap": 1, "No Tasks Recorded": 2, "Complete": 3}
    found.sort(key=lambda line: (order[line.status], line.type_rating))
    return found
