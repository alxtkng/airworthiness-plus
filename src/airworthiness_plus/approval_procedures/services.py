"""Record the Part-CAMO and Part-145 procedures of Phase 10 (REQ-740 to REQ-779).

Each procedure belongs to one approval and is offered only to an organisation that holds
it on the day of the record (Procedures.md, Part-CAMO and Part 145 Procedures). The
database holds the same rules (``migrations/0002_data_inaccuracy_rules.py``).
"""

from dataclasses import dataclass
from datetime import date

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.approval_procedures.models import (
    Concession,
    ConcessionStage,
    ConcessionStep,
    DataInaccuracy,
    DataInaccuracyFollowUp,
    DesignStage,
    EngineeringDesign,
    EngineeringDesignStep,
    ExternalTeam,
    FollowUp,
    Problem,
    ReleaseBasis,
)
from airworthiness_plus.maintenance_data.models import DataSet
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import Approval, ApprovalType, Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.planning.models import WorkPackage


class RefusedError(ValueError):
    """What was sent does not agree with the regulation or the records."""


def held_now(organisation: Organisation, kind: ApprovalType) -> bool:
    """Return whether ``organisation`` holds the approval ``kind`` today."""
    return any(
        approval.approval == kind and approval.held_on(aircraft_services.today())
        for approval in approvals.every(organisation)
    )


def _not_future(day: date, what: str) -> None:
    if day > aircraft_services.today():
        raise RefusedError(f"{what} Cannot Be in the Future")


def _approval_on(organisation: Organisation, kind: ApprovalType, day: date) -> tuple[Approval, str]:
    for approval in approvals.every(organisation):
        if approval.approval == kind and (reference := approval.reference_on(day)):
            return approval, reference
    raise RefusedError(f"The Organisation Held No {kind.label} Approval on That Day")


def _person_on(person: Person, organisation: Organisation, day: date) -> None:
    if person.organisation_id != organisation.id:
        raise RefusedError("Choose a Person of This Organisation")
    if (person.joined_on and person.joined_on > day) or (person.left_on and person.left_on < day):
        raise RefusedError(f"{person.full_name} Was Not With the Organisation on That Day")


def _next_reference(organisation: Organisation, day: date) -> str:
    """Return the next reference of the year, as WP-2026-046 is written. Ours."""
    # One at a time for an organisation, so that two reports never share a number.
    Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
    start = f"DI-{day.year}-"
    taken = DataInaccuracy.objects.filter(
        organisation=organisation, reference__startswith=start
    ).count()
    return f"{start}{taken + 1:03d}"


@transaction.atomic
def report_inaccuracy(
    organisation: Organisation,
    *,
    data_set: DataSet,
    revision: str,
    location: str,
    problem: str,
    description: str,
    effect: str,
    found_on: date,
    found_by: Person,
    safety_report: str,
    package: WorkPackage | None = None,
) -> DataInaccuracy:
    """Record maintenance data found inaccurate, incomplete or ambiguous (145.A.45(c))."""
    _not_future(found_on, "The Day It Was Found")
    approval, reference = _approval_on(organisation, ApprovalType.PART_145, found_on)
    if data_set.organisation_id != organisation.id:
        raise RefusedError("Choose Maintenance Data of This Organisation")
    if package is not None and package.organisation_id != organisation.id:
        raise RefusedError("Choose a Work Package of This Organisation")
    if problem not in Problem.values:
        raise RefusedError("Choose Whether the Data Is Inaccurate, Incomplete or Ambiguous")
    _person_on(found_by, organisation, found_on)
    return DataInaccuracy.objects.create(
        organisation=organisation,
        approval=approval,
        approval_reference=reference,
        reference=_next_reference(organisation, found_on),
        data_set=data_set,
        revision=revision.strip(),
        location=location.strip(),
        problem=problem,
        description=description.strip(),
        effect=effect.strip(),
        package=package,
        found_on=found_on,
        found_by=found_by,
        found_by_name=found_by.full_name,
        safety_report=safety_report.strip(),
    )


@transaction.atomic
def follow_up_inaccuracy(
    report: DataInaccuracy,
    *,
    kind: str,
    dated: date,
    by: Person,
    detail: str,
    staff_told: str = "",
) -> DataInaccuracyFollowUp:
    """Record that the author was told, or that the author clarified the data. Each once."""
    # One at a time for an organisation: a report is added to and never changed, so the
    # organisation is locked, not the report.
    organisation = Organisation.objects.select_for_update(no_key=True).get(
        pk=report.organisation_id
    )
    done = {step.kind: step for step in report.follow_ups.all()}
    if kind not in FollowUp.values:
        raise RefusedError("Choose the Follow-Up")
    if kind in done:
        raise RefusedError(f"{kind} Is Already Recorded")
    _not_future(dated, "The Follow-Up")
    if dated < report.found_on:
        raise RefusedError("A Follow-Up Cannot Be Before the Data Was Found Wrong")
    if kind == FollowUp.CLARIFIED:
        notified = done.get(FollowUp.NOTIFIED)
        if notified is None:
            # AMC1 145.A.45(c) point 1: the organisation notifies the author.
            raise RefusedError("Record That the Author Was Told Before the Clarification")
        if dated < notified.dated:
            raise RefusedError("The Author Cannot Clarify Before Being Told")
        if not staff_told.strip():
            # CAP 2375 2.27: feedback to staff of the correction.
            raise RefusedError("Say How Staff Were Told of the Clarification")
    else:
        staff_told = ""
    _person_on(by, organisation, dated)
    return DataInaccuracyFollowUp.objects.create(
        organisation=organisation,
        report=report,
        kind=kind,
        dated=dated,
        by=by,
        by_name=by.full_name,
        detail=detail.strip(),
        staff_told=staff_told.strip(),
    )


def inaccuracy_status(report: DataInaccuracy) -> str:
    """Return where a report stands: with the organisation, with the author, or clarified."""
    kinds = {step.kind for step in report.follow_ups.all()}
    if FollowUp.CLARIFIED in kinds:
        return "Clarified by the Author"
    if FollowUp.NOTIFIED in kinds:
        return "Awaiting the Author"
    return "Author Not Yet Told"


@dataclass(frozen=True)
class InaccuracyLine:
    report: DataInaccuracy
    status: str


def inaccuracies(organisation: Organisation) -> list[InaccuracyLine]:
    """Every report, those still to tell the author first, then those awaiting the author."""
    order = {"Author Not Yet Told": 0, "Awaiting the Author": 1, "Clarified by the Author": 2}
    lines = [
        InaccuracyLine(report, inaccuracy_status(report))
        for report in DataInaccuracy.objects.filter(organisation=organisation)
        .select_related("data_set", "package")
        .prefetch_related("follow_ups")
    ]
    lines.sort(key=lambda line: (order[line.status], -line.report.found_on.toordinal()))
    return lines


def procedure_approval(
    organisation: Organisation, kind: ApprovalType, dated: date, by: Person
) -> Approval:
    """Validate the attested day and operator before looking up the governing approval."""
    _not_future(dated, "The Recorded Day")
    _person_on(by, organisation, dated)
    return _approval_on(organisation, kind, dated)[0]


@transaction.atomic
def record_external_team(
    organisation: Organisation,
    *,
    dated: date,
    by: Person,
    release_basis: str,
    external_approval: str = "",
    **details: str,
) -> ExternalTeam:
    approval = procedure_approval(organisation, ApprovalType.PART_145, dated, by)
    if (release_basis == ReleaseBasis.TEAM) != bool(external_approval.strip()):
        raise RefusedError(
            "Give the External Approval Reference Only When the Team Releases Its Own Work"
        )
    return ExternalTeam.objects.create(
        organisation=organisation,
        approval=approval,
        dated=dated,
        by=by,
        release_basis=release_basis,
        external_approval=external_approval.strip(),
        **details,
    )


@transaction.atomic
def record_concession(
    organisation: Organisation,
    *,
    dated: date,
    by: Person,
    valid_from: date,
    valid_to: date,
    **details: str,
) -> Concession:
    approval = procedure_approval(organisation, ApprovalType.PART_145, dated, by)
    if valid_from > valid_to:
        raise RefusedError("The End of Validity Cannot Be Before the Start")
    return Concession.objects.create(
        organisation=organisation,
        approval=approval,
        by=by,
        dated=dated,
        valid_from=valid_from,
        valid_to=valid_to,
        **details,
    )


def concession_next(case: Concession) -> tuple[ConcessionStage, ...]:
    steps = list(case.steps.all())
    if not steps:
        return (ConcessionStage.VALIDATED,)
    if steps[-1].kind == ConcessionStage.VALIDATED:
        return (ConcessionStage.APPROVED, ConcessionStage.REFUSED)
    if steps[-1].kind == ConcessionStage.APPROVED:
        return (ConcessionStage.CLOSED,)
    return ()


def concession_status(case: Concession) -> str:
    steps = list(case.steps.all())
    if not steps:
        return "Awaiting Internal Validation"
    if steps[-1].kind == ConcessionStage.VALIDATED:
        return "Awaiting the Civil Aviation Authority"
    if steps[-1].kind == ConcessionStage.REFUSED:
        return ConcessionStage.REFUSED.label
    grant = next(step for step in steps if step.kind == ConcessionStage.APPROVED)
    if grant.granted_from is None or grant.granted_to is None:
        return "Authority Terms Awaiting Verification"
    today = aircraft_services.today()
    if today < grant.granted_from:
        return "Approved for a Future Period"
    if today > grant.granted_to:
        return "Expired"
    return "Effective"


@transaction.atomic
def progress_concession(
    case: Concession,
    *,
    kind: str,
    by: Person,
    dated: date,
    evidence: str,
    granted_from: date | None = None,
    granted_to: date | None = None,
    granted_conditions: str = "",
) -> ConcessionStep:
    organisation = Organisation.objects.select_for_update(no_key=True).get(pk=case.organisation_id)
    approval = procedure_approval(organisation, ApprovalType.PART_145, dated, by)
    # Read under the lock even if a caller previously prefetched the steps.
    case = Concession.objects.get(pk=case.pk, organisation=organisation)
    previous = case.steps.last()
    if kind not in concession_next(case):
        raise RefusedError("Choose the Next Step for This Concession")
    if dated < (previous.dated if previous else case.dated):
        raise RefusedError("The Step Cannot Predate the Previous Record")
    if kind == ConcessionStage.APPROVED:
        if not (granted_from and granted_to and granted_conditions.strip()):
            raise RefusedError("Record the Period and Conditions Granted by the Authority")
        if granted_to < granted_from:
            raise RefusedError("The Approved Period Ends Before It Starts")
    elif granted_from or granted_to or granted_conditions:
        raise RefusedError("Only an Authority Approval Has an Approved Period and Conditions")
    return ConcessionStep.objects.create(
        granted_from=granted_from,
        granted_to=granted_to,
        granted_conditions=granted_conditions.strip(),
        organisation=organisation,
        approval=approval,
        case=case,
        dated=dated,
        by=by,
        evidence=evidence,
        kind=kind,
    )


@transaction.atomic
def record_design(
    organisation: Organisation,
    *,
    dated: date,
    by: Person,
    aircraft: Aircraft | None = None,
    **details: str,
) -> EngineeringDesign:
    approval = procedure_approval(organisation, ApprovalType.PART_CAMO, dated, by)
    if aircraft is not None and aircraft.organisation_id != organisation.pk:
        raise RefusedError("Choose an Aircraft of This Organisation")
    return EngineeringDesign.objects.create(
        organisation=organisation,
        approval=approval,
        by=by,
        dated=dated,
        aircraft=aircraft,
        **details,
    )


def design_next(case: EngineeringDesign) -> tuple[DesignStage, ...]:
    steps = list(case.steps.all())
    if not steps:
        return (DesignStage.ACCEPTED,)
    if steps[-1].kind == DesignStage.ACCEPTED:
        return (DesignStage.SUBMITTED,)
    if steps[-1].kind == DesignStage.SUBMITTED:
        return (DesignStage.APPROVED, DesignStage.REFUSED)
    return ()


def design_status(case: EngineeringDesign) -> str:
    steps = list(case.steps.all())
    if not steps:
        return "Awaiting Acceptance"
    stage = DesignStage(steps[-1].kind)
    if stage == DesignStage.SUBMITTED:
        return "Awaiting the Civil Aviation Authority"
    return stage.label


@transaction.atomic
def progress_design(
    case: EngineeringDesign, *, kind: str, by: Person, dated: date, evidence: str
) -> EngineeringDesignStep:
    organisation = Organisation.objects.select_for_update(no_key=True).get(pk=case.organisation_id)
    approval = procedure_approval(organisation, ApprovalType.PART_CAMO, dated, by)
    case = EngineeringDesign.objects.get(pk=case.pk, organisation=organisation)
    previous = case.steps.last()
    if kind not in design_next(case):
        raise RefusedError("Choose the Next Step for This Design")
    if dated < (previous.dated if previous else case.dated):
        raise RefusedError("The Step Cannot Predate the Previous Record")
    return EngineeringDesignStep.objects.create(
        organisation=organisation,
        approval=approval,
        case=case,
        dated=dated,
        by=by,
        evidence=evidence,
        kind=kind,
    )
