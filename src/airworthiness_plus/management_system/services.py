"""What can be done with the records of the Management System. Views check the role first.

Hazards and actions (REQ-511 to REQ-523) and compliance monitoring
(REQ-524 to REQ-531). Each rule names its source; a rule with none is ours
and is recorded in Decisions.md, Phase 5 Management System.
"""

from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.db.models import Max

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Role
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.management_system import findings
from airworthiness_plus.management_system.findings import RefusedError
from airworthiness_plus.management_system.models import (
    Action,
    Audit,
    AuditCycle,
    AuditKind,
    Finding,
    Hazard,
    Occurrence,
)
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType, Organisation
from airworthiness_plus.people.models import Person
from airworthiness_rules import risk
from airworthiness_rules.dates import add_months

__all__ = ["RefusedError"]

OVERDUE, DUE, DUE_SOON = "Overdue", "Due", "Due Soon"


def today() -> date:
    """Return today in the United Kingdom, by the clock the tests can move."""
    return aircraft_services.today()


def _lock(organisation: Organisation) -> None:
    """One numbering at a time for an organisation, so that two forms sent at once differ."""
    Organisation.objects.select_for_update().get(pk=organisation.pk)


def _due(day: date, on: date, lead_days: int) -> str:
    """Return Overdue, Due or Due Soon for a day, or nothing (REQ-055; Interface)."""
    left = (day - on).days
    if left < 0:
        return OVERDUE
    if left == 0:
        return DUE
    if left <= lead_days:
        return DUE_SOON
    return ""


def compliance_post(organisation: Organisation) -> str:
    """Return the name of the compliance monitoring post for the approvals held (REQ-500).

    Quality Manager for a Part-CAO (CAO.A.100(a)); Compliance Monitoring
    Manager for a Part-CAMO or a Part-145 (CAMO.A.305(a)(4), 145.A.30(b)(2)).
    """
    held = approvals.types_held(organisation)
    names = []
    if ApprovalType.PART_CAO in held:
        names.append("Quality Manager")
    if ApprovalType.PART_CAMO in held or ApprovalType.PART_145 in held:
        names.append("Compliance Monitoring Manager")
    return " and ".join(names) or "Quality Manager"


def person_of(user: User) -> Person:
    """Return the person record of a sign-in. Every sign-in has one (REQ-204)."""
    return Person.objects.get(user=user)


# Hazards (REQ-511 to REQ-517)


def next_reference(
    model: type[Hazard] | type[Finding] | type[Occurrence],
    organisation: Organisation,
    prefix: str,
    width: int,
) -> str:
    found = model.objects.filter(
        organisation=organisation, reference__startswith=prefix
    ).values_list("reference", flat=True)
    numbers = [
        int(reference[len(prefix) :]) for reference in found if reference[len(prefix) :].isdigit()
    ]
    return f"{prefix}{max(numbers, default=0) + 1:0{width}d}"


@transaction.atomic
def add_hazard(
    *,
    organisation: Organisation,
    title: str,
    source: str,
    raised_on: date,
    existing_controls: str,
    severity_now: int,
    likelihood_now: int,
    further_mitigation: str,
    severity_after: int,
    likelihood_after: int,
    owner: Person,
    due_on: date,
    assessed_by: Person,
    next_review_on: date,
) -> Hazard:
    """Record a hazard with its risk now and after mitigation (REQ-511, REQ-512)."""
    risk.assess(severity_now, likelihood_now)
    risk.assess(severity_after, likelihood_after)
    if due_on < raised_on:
        raise RefusedError("The Mitigation Is Due on or After the Day the Hazard Was Raised")
    if next_review_on <= raised_on:
        raise RefusedError("The Next Review Is After the Day the Hazard Was Raised")
    _lock(organisation)
    return Hazard.objects.create(
        organisation=organisation,
        reference=next_reference(Hazard, organisation, f"{raised_on.year}-", 4),
        title=title.strip(),
        source=source.strip(),
        raised_on=raised_on,
        existing_controls=existing_controls.strip(),
        severity_now=severity_now,
        likelihood_now=likelihood_now,
        further_mitigation=further_mitigation.strip(),
        severity_after=severity_after,
        likelihood_after=likelihood_after,
        owner=owner,
        due_on=due_on,
        assessed_by=assessed_by,
        last_review_on=raised_on,
        next_review_on=next_review_on,
    )


def record_second_assessment(hazard: Hazard, *, by: Person, on: date) -> None:
    """Record that another person verified the assessment (REQ-513; CAP 795, Risk Assessment)."""
    if hazard.second_assessor_id is not None:
        raise RefusedError("This Assessment Is Already Verified")
    if by.pk == hazard.assessed_by_id:
        raise RefusedError("An Assessment Is Verified by Someone Other Than Its Assessor")
    if on < hazard.raised_on:
        raise RefusedError("An Assessment Is Verified on or After the Day the Hazard Was Raised")
    hazard.second_assessor = by
    hazard.second_assessed_on = on
    hazard.save(update_fields=["second_assessor", "second_assessed_on"])


def endorse(hazard: Hazard, *, by: Person, on: date) -> None:
    """Record the endorsement of a risk left in Review (REQ-514; CAP 795, Risk Classification)."""
    after = risk.assess(hazard.severity_after, hazard.likelihood_after)
    if after.risk_class == risk.UNACCEPTABLE:
        raise RefusedError("An Unacceptable Risk Cannot Be Accepted; Major Mitigation Is Needed")
    if after.risk_class != risk.REVIEW:
        raise RefusedError("Only a Risk in Review Needs Endorsement")
    if hazard.endorsed_by_id is not None:
        raise RefusedError("This Risk Is Already Endorsed")
    if on < hazard.raised_on:
        raise RefusedError("A Risk Is Endorsed on or After the Day the Hazard Was Raised")
    if by.role != "Accountable Manager" or by.left_on is not None:
        raise RefusedError("Endorsement Requires the Current Accountable Manager")
    hazard.endorsed_by = by
    hazard.endorsed_on = on
    hazard.save(update_fields=["endorsed_by", "endorsed_on"])


def record_review(hazard: Hazard, *, reviewed_on: date, next_review_on: date) -> None:
    """Record a review of the hazard and the day of the next (REQ-515)."""
    if reviewed_on < hazard.last_review_on:
        raise RefusedError("A Review Is on or After the Last Review")
    if next_review_on <= reviewed_on:
        raise RefusedError("The Next Review Is After This One")
    hazard.last_review_on = reviewed_on
    hazard.next_review_on = next_review_on
    hazard.save(update_fields=["last_review_on", "next_review_on"])


@dataclass(frozen=True)
class HazardLine:
    """One hazard as the Hazard Log shows it."""

    hazard: Hazard
    now: risk.Risk
    after: risk.Risk
    status: str
    verification: str
    endorsement: str
    actions: tuple[Action, ...]


def hazard_line(hazard: Hazard, on: date, lead_days: int) -> HazardLine:
    """Return a hazard with its risk, review status, verification and endorsement."""
    after = risk.assess(hazard.severity_after, hazard.likelihood_after)
    status = _due(hazard.next_review_on, on, lead_days) or (
        "Mitigation in Place" if hazard.mitigated_on is not None else "Open"
    )
    if hazard.second_assessor is not None and hazard.second_assessed_on is not None:
        verification = f"{hazard.second_assessor.full_name}, {_long(hazard.second_assessed_on)}"
    else:
        verification = "Not Yet Verified"
    endorsement = ""
    if after.risk_class == risk.REVIEW:
        if hazard.endorsed_by is not None and hazard.endorsed_on is not None:
            endorsement = f"{hazard.endorsed_by.full_name}, {_long(hazard.endorsed_on)}"
        else:
            endorsement = "Endorsement Needed"
    elif after.risk_class == risk.UNACCEPTABLE:
        endorsement = "Cannot Be Accepted"
    return HazardLine(
        hazard,
        risk.assess(hazard.severity_now, hazard.likelihood_now),
        after,
        status,
        verification,
        endorsement,
        tuple(hazard.actions.all()),
    )


def _long(day: date) -> str:
    from airworthiness_plus.interface.formatting import long_date

    return long_date(day)


def hazard_lines(organisation: Organisation) -> list[HazardLine]:
    """Return every hazard, newest first, as the Hazard Log shows them (REQ-516)."""
    hazards = Hazard.objects.select_related(
        "owner", "second_assessor", "endorsed_by", "assessed_by"
    ).prefetch_related("actions")
    return [hazard_line(hazard, today(), organisation.due_soon_days) for hazard in hazards]


# Actions (REQ-520 to REQ-523)

OPEN, AWAITING_VERIFICATION, CLOSED = (
    findings.OPEN,
    findings.AWAITING_VERIFICATION,
    findings.CLOSED,
)


@transaction.atomic
def add_action(
    *,
    organisation: Organisation,
    text: str,
    owner: Person,
    due_on: date,
    hazard: Hazard | None = None,
    finding: Finding | None = None,
) -> Action:
    """Add an action to a hazard, a finding, or both (REQ-520)."""
    _lock(organisation)
    if finding is not None:
        finding.refresh_from_db()
    if hazard is not None:
        hazard.refresh_from_db()
    if hazard is None and finding is None:
        raise RefusedError("An Action Comes From a Hazard or a Finding")
    if finding is not None and finding.verified_on is not None:
        raise RefusedError("This Finding Is Closed")
    if hazard is not None and hazard.mitigated_on is not None:
        raise RefusedError("This Hazard's Mitigation Is Already in Place")
    action = Action.objects.create(
        organisation=organisation,
        text=text.strip(),
        owner=owner,
        due_on=due_on,
        hazard=hazard,
        finding=finding,
    )
    if finding is not None and finding.submitted_on is not None:
        finding.submitted_on = None
        finding.save(update_fields=["submitted_on"])
    return action


def action_status(action: Action) -> str:
    """Return Open, Awaiting Verification or Closed (REQ-520)."""
    if action.verified_on is not None:
        return CLOSED
    if action.done_on is not None:
        return AWAITING_VERIFICATION
    return OPEN


@transaction.atomic
def record_done(action: Action, *, on: date, note: str) -> None:
    """Record an action done by its owner (REQ-520, REQ-522)."""
    _lock(action.organisation)
    action.refresh_from_db()
    if action.done_on is not None:
        raise RefusedError("This Action Is Already Recorded Done")
    action.done_on = on
    action.done_note = note.strip()
    action.save(update_fields=["done_on", "done_note"])
    finding = action.finding
    if finding is not None and not finding.actions.filter(done_on__isnull=True).exists():
        latest = finding.actions.aggregate(latest=Max("done_on"))["latest"]
        finding.submitted_on = latest
        finding.save(update_fields=["submitted_on"])


def _mitigate_if_done(hazard: Hazard | None, on: date) -> None:
    if hazard is None or hazard.mitigated_on is not None:
        return
    if not hazard.actions.filter(verified_on__isnull=True).exists():
        hazard.mitigated_on = on
        hazard.save(update_fields=["mitigated_on"])


@transaction.atomic
def verify_action(action: Action, *, user: User, on: date) -> None:
    """Verify an action done: by Compliance Monitoring for a finding, a Safety Manager for a hazard.

    REQ-521. Nobody verifies an action they own.
    """
    _lock(action.organisation)
    action.refresh_from_db()
    needed = Role.COMPLIANCE_MONITORING if action.finding_id else Role.SAFETY_MANAGER
    if needed not in user.roles:
        raise RefusedError(
            "An Action From a Finding Is Verified by Compliance Monitoring"
            if action.finding_id
            else "An Action From a Hazard Is Verified by a Safety Manager"
        )
    if action.done_on is None:
        raise RefusedError("An Action Is Verified Once It Is Recorded Done")
    if action.verified_on is not None:
        raise RefusedError("This Action Is Already Verified")
    by = person_of(user)
    if by.pk == action.owner_id:
        raise RefusedError("An Action Is Verified by Someone Other Than Its Owner")
    if on < action.done_on:
        raise RefusedError("An Action Is Verified on or After the Day It Was Done")
    action.verified_on = on
    action.verified_by = by
    action.save(update_fields=["verified_on", "verified_by"])
    _mitigate_if_done(action.hazard, on)


@dataclass(frozen=True)
class ActionLine:
    """One action as the Actions page shows it."""

    action: Action
    source: str
    status: str
    due: str


def action_lines(organisation: Organisation) -> list[ActionLine]:
    """Return every action not Closed, soonest due first (REQ-523)."""
    on = today()
    lines = []
    for action in Action.objects.filter(verified_on__isnull=True).select_related(
        "hazard", "finding", "owner"
    ):
        sources = []
        if action.hazard is not None:
            sources.append(f"Hazard {action.hazard.reference}")
        if action.finding is not None:
            sources.append(f"Finding {action.finding.reference}")
        state = action_status(action)
        due = _due(action.due_on, on, organisation.due_soon_days) if state == OPEN else ""
        lines.append(ActionLine(action, ", ".join(sources), state, due))
    return lines


@dataclass(frozen=True)
class ActionCounts:
    open: int
    due_soon: int
    overdue: int
    awaiting: int


def action_counts(lines: list[ActionLine]) -> ActionCounts:
    """Return the four counts of the Actions board (REQ-523)."""
    return ActionCounts(
        open=sum(line.status == OPEN for line in lines),
        due_soon=sum(line.due in (DUE_SOON, DUE) for line in lines),
        overdue=sum(line.due == OVERDUE for line in lines),
        awaiting=sum(line.status == AWAITING_VERIFICATION for line in lines),
    )


# Compliance monitoring (REQ-524 to REQ-531)
AUDIT_CYCLE_MONTHS = 12


def add_cycle(*, organisation: Organisation, starts_on: date, ends_on: date) -> AuditCycle:
    """Record an audit cycle of at most 12 months (REQ-524; AMC1 CAO.A.100(b)(e))."""
    if ends_on <= starts_on:
        raise RefusedError("A Cycle Ends After It Starts")
    if ends_on >= add_months(starts_on, AUDIT_CYCLE_MONTHS):
        raise RefusedError("A Cycle Is at Most 12 Months")
    return AuditCycle.objects.create(
        organisation=organisation, starts_on=starts_on, ends_on=ends_on
    )


def plan_audit(
    *,
    cycle: AuditCycle,
    area: str,
    planned_on: date,
    kind: AuditKind | str,
    auditor: Person,
    responsible: Person,
) -> Audit:
    """Plan an audit of an area by an auditor independent of it (REQ-524, REQ-525)."""
    if not cycle.starts_on <= planned_on <= cycle.ends_on:
        raise RefusedError("An Audit Is Planned Within Its Cycle")
    if auditor.pk == responsible.pk:
        raise RefusedError("The Auditor Is Not the Person Responsible for the Area Audited")
    return Audit.objects.create(
        organisation_id=cycle.organisation_id,
        cycle=cycle,
        area=area.strip(),
        planned_on=planned_on,
        kind=kind,
        auditor=auditor,
        responsible=responsible,
    )


def complete_audit(audit: Audit, *, completed_on: date, report: str) -> None:
    """Record an audit completed, with what was checked (REQ-526; AMC1 CAO.A.100(b)(h))."""
    if audit.completed_on is not None:
        raise RefusedError("This Audit Is Already Completed")
    if completed_on > today():
        raise RefusedError("An Audit Is Completed on a Day That Has Come")
    audit.completed_on = completed_on
    audit.report = report.strip()
    audit.save(update_fields=["completed_on", "report"])


@dataclass(frozen=True)
class AuditLine:
    """One audit as the programme shows it."""

    audit: Audit
    status: str
    next_due: date | None
    findings: int


def audit_line(audit: Audit, on: date, lead_days: int) -> AuditLine:
    """Return Completed with the next due day, or how the planned day stands (REQ-526)."""
    count = len(audit.findings.all())
    if audit.completed_on is not None:
        return AuditLine(
            audit, "Completed", add_months(audit.completed_on, AUDIT_CYCLE_MONTHS), count
        )
    return AuditLine(audit, _due(audit.planned_on, on, lead_days) or "Planned", None, count)


def current_cycle() -> AuditCycle | None:
    """Return the cycle that holds today, or the latest one."""
    on = today()
    cycles = list(AuditCycle.objects.all())
    for cycle in cycles:
        if cycle.starts_on <= on <= cycle.ends_on:
            return cycle
    return cycles[0] if cycles else None


@transaction.atomic
def raise_finding(
    *,
    audit: Audit,
    title: str,
    level: str,
    raised_on: date,
    due_on: date,
    owner: Person,
) -> Finding:
    """Raise a finding from an audit (REQ-527). Its reference is the year and F with a number."""
    if audit.completed_on is None:
        raise RefusedError("A Finding Is Raised From an Audit Completed")
    if raised_on < audit.completed_on:
        raise RefusedError("A Finding Is Raised on or After the Day of Its Audit")
    if due_on <= raised_on:
        raise RefusedError("Corrective Action Is Due After the Day the Finding Is Raised")
    organisation = Organisation.objects.get(pk=audit.organisation_id)
    _lock(organisation)
    return Finding.objects.create(
        organisation=organisation,
        audit=audit,
        reference=next_reference(Finding, organisation, f"{raised_on.year}-F", 2),
        title=title.strip(),
        level=level,
        raised_on=raised_on,
        due_on=due_on,
        owner=owner,
    )


@transaction.atomic
def record_response(
    finding: Finding, *, root_cause: str, correction: str, corrective_action_plan: str
) -> None:
    """Record the root cause, the correction and the plan (REQ-528; CAMO.A.150(a))."""
    _lock(finding.organisation)
    finding.refresh_from_db()
    if finding.verified_on is not None:
        raise RefusedError("This Finding Is Closed")
    if finding.plan_accepted_on is not None and (
        corrective_action_plan.strip() != finding.corrective_action_plan
    ):
        raise RefusedError("The Plan Was Accepted; a Changed Plan Is a New Action")
    finding.root_cause = root_cause.strip()
    finding.correction = correction.strip()
    finding.corrective_action_plan = corrective_action_plan.strip()
    finding.save(update_fields=["root_cause", "correction", "corrective_action_plan"])


@transaction.atomic
def accept_plan(finding: Finding, *, on: date) -> None:
    """Record the corrective action plan accepted by Compliance Monitoring (REQ-528)."""
    _lock(finding.organisation)
    finding.refresh_from_db()
    if finding.verified_on is not None:
        raise RefusedError("This Finding Is Closed")
    if not finding.corrective_action_plan:
        raise RefusedError("There Is No Corrective Action Plan to Accept")
    if finding.plan_accepted_on is not None:
        raise RefusedError("The Plan Is Already Accepted")
    if on < finding.raised_on:
        raise RefusedError("A Plan Is Accepted on or After the Day the Finding Was Raised")
    finding.plan_accepted_on = on
    finding.save(update_fields=["plan_accepted_on"])


@transaction.atomic
def verify_finding(finding: Finding, *, by: Person, on: date) -> None:
    """Close a finding by verification, with the actions recorded done (REQ-522, REQ-529).

    The view gives the person of the signed-in user, who holds Compliance
    Monitoring; the role is checked before.
    """
    _lock(finding.organisation)
    finding.refresh_from_db()
    findings.check_verification(finding, by=by, on=on)
    actions = list(finding.actions.all())
    if any(action.done_on is None for action in actions):
        raise RefusedError("A Finding Is Verified Once Every Action of It Is Done")
    if any(action.done_on is not None and on < action.done_on for action in actions):
        raise RefusedError("Verification Is On or After the Day Its Actions Were Done")
    for action in actions:
        if action.verified_on is None and action.owner_id == by.pk:
            raise RefusedError("An Action Is Verified by Someone Other Than Its Owner")
    finding.verified_on = on
    finding.verified_by = by
    finding.save(update_fields=["verified_on", "verified_by"])
    for action in actions:
        if action.verified_on is None:
            assert action.done_on is not None  # noqa: S101  checked above
            action.verified_on = on
            action.verified_by = by
            action.save(update_fields=["verified_on", "verified_by"])
            _mitigate_if_done(action.hazard, on)


@dataclass(frozen=True)
class FindingLine:
    finding: Finding
    status: findings.FindingStatus


def finding_lines() -> list[FindingLine]:
    """Return every finding, newest first, with its status (REQ-529, REQ-531)."""
    on = today()
    return [
        FindingLine(finding, findings.status(finding, on))
        for finding in Finding.objects.select_related("owner", "verified_by", "audit")
    ]
