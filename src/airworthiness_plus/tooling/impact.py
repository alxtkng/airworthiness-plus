"""Investigate the retained maintenance evidence without changing its history."""

from datetime import date
from decimal import Decimal
from typing import Any, TypedDict
from uuid import UUID, uuid4

from django.db import transaction
from django.db.models import Q, QuerySet

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.planning.models import WorkPackage
from airworthiness_plus.programme.models import WorkDone
from airworthiness_plus.releases.models import Release
from airworthiness_plus.tooling import services, status
from airworthiness_plus.tooling.calibration_models import (
    CalibrationReinstatement,
    MovementKind,
    ToolImpactCase,
)
from airworthiness_plus.tooling.custody_models import HistoricalToolClaim, ToolIssue, ToolUse
from airworthiness_plus.tooling.impact_models import (
    CandidateKind,
    DispositionOutcome,
    FollowUpKind,
    ImpactCandidate,
    ImpactDisposition,
    ImpactFollowUp,
    ImpactFollowUpEvidence,
    ImpactSearch,
    ImpactTransition,
    TransitionKind,
)
from airworthiness_plus.tooling.models import ToolAction, ToolDelegation

RefusedError = services.RefusedError
WRITE = Action.RECORD_TOOL_IMPACT
INCOMPLETE: tuple[str, ...] = (DispositionOutcome.UNRESOLVED, DispositionOutcome.REMEDIAL_REQUIRED)
COVERAGE_OUTCOMES = {DispositionOutcome.UNRESOLVED, DispositionOutcome.GAP_RESOLVED}
MEASURED_OUTCOMES = {DispositionOutcome.NO_EFFECT, DispositionOutcome.RECHECK}


class MeasuredEvidence(TypedDict):
    instruction: str
    method: str
    configuration: str
    setting: Decimal | None
    rule: str
    measured_on: date | None
    reference_tool: CalibrationReinstatement | None
    minimum: Decimal | None
    maximum: Decimal | None
    measured: Decimal | None
    uncertainty: Decimal | None
    unit: str


def _scope(
    user: User, case: ToolImpactCase, action: ToolAction = ToolAction.IMPACT_REVIEW
) -> tuple[ToolDelegation, date]:
    organisation, today = services._lock(user, WRITE)
    if organisation.pk != case.organisation_id:
        raise RefusedError("Choose a case from this organisation")
    order = case.order
    return (
        services._authorise(
            organisation,
            user,
            order.delegation.approval.approval,
            action,
            order.delegation.site,
            today,
        ),
        today,
    )


def is_closed(case: ToolImpactCase) -> bool:
    return case.transitions.values_list("kind", flat=True).first() == TransitionKind.CLOSED


def _open(case: ToolImpactCase) -> None:
    if is_closed(case):
        raise RefusedError("Reopen the closed case before recording new review evidence")


def _search(case: ToolImpactCase) -> ImpactSearch:
    latest = case.searches.first()
    if latest is None:
        raise RefusedError("Record the inclusive search and its sources first")
    return latest


def _find(case: ToolImpactCase, starts_on: date, ends_on: date) -> list[dict[str, Any]]:
    """Return newly attributable candidates; an earlier inference stays as recorded."""
    tool = case.order.tool
    uses = ToolUse.objects.filter(issue__tool=tool, occurred_on__range=(starts_on, ends_on))
    issues = ToolIssue.objects.filter(tool=tool, occurred_on__lte=ends_on).filter(
        Q(return_record__isnull=True) | Q(return_record__occurred_on__gte=starts_on)
    )
    claims = HistoricalToolClaim.objects.filter(tool=tool, occurred_on__range=(starts_on, ends_on))
    linked = case.candidates.all()
    return (
        [
            {
                "kind": CandidateKind.USE,
                "use": use,
                "work_id": use.card.work_id,
                "occurred_on": use.occurred_on,
                "subject": use.aircraft_registration,
                "source": str(use.card),
                "evidence": use.evidence,
            }
            for use in uses.exclude(
                pk__in=linked.filter(use__isnull=False).values("use_id")
            ).select_related("card")
        ]
        + [
            {
                "kind": CandidateKind.ISSUE,
                "issue": issue,
                "occurred_on": issue.occurred_on,
                "period_end": issue.return_record.occurred_on
                if hasattr(issue, "return_record")
                else None,
                "subject": str(issue.work_approval.package),
                "source": issue.location,
                "evidence": issue.evidence,
            }
            for issue in issues.exclude(pk__in=uses.values("issue_id"))
            .exclude(pk__in=linked.filter(issue__isnull=False).values("issue_id"))
            .select_related("return_record", "work_approval__package")
        ]
        + [
            {
                "kind": CandidateKind.CLAIM,
                "claim": claim,
                "work_id": claim.work_id,
                "occurred_on": claim.occurred_on,
                "subject": claim.subject,
                "source": claim.source,
                "evidence": claim.gaps,
            }
            for claim in claims.exclude(
                pk__in=linked.filter(claim__isnull=False).values("claim_id")
            )
        ]
    )


@transaction.atomic
def record_search(
    user: User,
    case: ToolImpactCase,
    *,
    request_id: UUID,
    starts_on: date,
    ends_on: date,
    known_good: str,
    removed: str,
    sources: str,
    rationale: str,
) -> ImpactSearch:
    grant, today = _scope(user, case)
    fields = dict(
        case=case,
        organisation_id=case.organisation_id,
        delegation=grant,
        starts_on=starts_on,
        ends_on=ends_on,
        known_good=known_good,
        removed=removed,
        sources=sources,
        rationale=rationale,
    )
    if existing := services._retry(ImpactSearch, request_id, fields):
        return existing
    _open(case)
    movement = case.order.movements.filter(kind=MovementKind.DESPATCHED).first()
    minimum_end = movement.occurred_on if movement else case.opened_on
    if not starts_on <= minimum_end <= ends_on <= today:
        raise RefusedError("Search from defensible in-tolerance evidence through removal from use")
    previous = case.searches.first()
    if previous and (starts_on > previous.starts_on or ends_on < previous.ends_on):
        raise RefusedError("The window must cover the previous search. Widen it with evidence")
    search = ImpactSearch.objects.create(submission=request_id, signed_on=today, **fields)
    ImpactCandidate.objects.bulk_create(
        [
            ImpactCandidate(
                case=case,
                organisation_id=case.organisation_id,
                search=search,
                submission=uuid4(),
                **candidate,
            )
            for candidate in _find(case, starts_on, ends_on)
        ]
    )
    return search


@transaction.atomic
def record_candidate(
    user: User,
    case: ToolImpactCase,
    *,
    request_id: UUID,
    kind: str,
    occurred_on: date,
    period_end: date | None,
    subject: str,
    source: str,
    evidence: str,
    work: WorkDone | None,
) -> ImpactCandidate:
    _scope(user, case)
    fields = dict(
        case=case,
        organisation_id=case.organisation_id,
        kind=kind,
        occurred_on=occurred_on,
        period_end=period_end,
        subject=subject,
        source=source,
        evidence=evidence,
        work=work,
    )
    if existing := services._retry(ImpactCandidate, request_id, fields):
        return existing
    _open(case)
    search = _search(case)
    if not search.starts_on <= occurred_on <= (period_end or occurred_on) <= search.ends_on:
        raise RefusedError("Record evidence within the search window or widen the search first")
    if kind == CandidateKind.GAP and (period_end is None or work is not None):
        raise RefusedError("Give both dates of missing coverage")
    if work and work.organisation_id != case.organisation_id:
        raise RefusedError("Choose maintenance work from this organisation")
    return ImpactCandidate.objects.create(submission=request_id, search=search, **fields)


def work_links(candidate: ImpactCandidate) -> tuple[WorkDone | None, WorkPackage | None]:
    if candidate.use:
        return candidate.use.card.work, candidate.use.card.package
    if candidate.issue:
        return None, candidate.issue.work_approval.package
    if candidate.claim and candidate.claim.card:
        return candidate.claim.work or candidate.claim.card.work, candidate.claim.card.package
    return candidate.work, None


def _correction(candidate: ImpactCandidate, work: WorkDone) -> None:
    original, package = work_links(candidate)
    aircraft = original.aircraft_id if original else package.aircraft_id if package else None
    if (
        work.organisation_id != candidate.organisation_id
        or (aircraft and work.aircraft_id != aircraft)
        or work == original
        or work.dated < candidate.occurred_on
    ):
        raise RefusedError(
            "Link separate corrective work on the affected aircraft after the candidate"
        )


def _measurement(
    candidate: ImpactCandidate,
    today: date,
    outcome: str,
    *,
    instruction: str,
    method: str,
    configuration: str,
    setting: Decimal | None,
    rule: str,
    measured_on: date | None,
    reference_tool: CalibrationReinstatement | None,
    minimum: Decimal | None,
    maximum: Decimal | None,
    measured: Decimal | None,
    uncertainty: Decimal | None,
    unit: str,
) -> None:
    if (
        not all((instruction, method, configuration, rule, unit))
        or setting is None
        or measured_on is None
        or reference_tool is None
        or minimum is None
        or maximum is None
        or measured is None
        or uncertainty is None
    ):
        raise RefusedError(
            "Give the task revision and limits, a permitted method, "
            "independently calibrated reference, "
            "measured value, uncertainty, date and decision rule"
        )
    if not candidate.occurred_on <= measured_on <= today or (
        outcome == DispositionOutcome.NO_EFFECT and measured_on != candidate.occurred_on
    ):
        raise RefusedError(
            "The no-effect evidence must be contemporaneous; a recheck follows the work"
        )
    reference_order = reference_tool.decision.certificate.order
    approval = reference_tool.delegation.approval
    reference = approval.reference_on(measured_on)
    if (
        reference_tool.organisation_id != candidate.organisation_id
        or reference_order.tool_id == candidate.case.order.tool_id
        or not reference_tool.signed_on <= measured_on <= reference_tool.due_on
        or not reference
        or reference != reference_tool.delegation.approval_reference
        or reference_order.unit != unit
        or reference_order.configuration.casefold() != configuration.casefold()
        or not reference_order.range_from <= setting <= reference_order.range_to
        or not reference_order.range_from <= measured <= reference_order.range_to
        or status.label(reference_order.tool, approval, reference, measured_on, 0).restricted
    ):
        raise RefusedError(
            "The independent tool must have applicable current calibration covering the measurement"
        )
    if (
        uncertainty < 0
        or not minimum <= measured - uncertainty <= measured + uncertainty <= maximum
    ):
        raise RefusedError(
            "The full interval including expanded uncertainty must fit the task limits"
        )


@transaction.atomic
def record_disposition(
    user: User,
    candidate: ImpactCandidate,
    *,
    request_id: UUID,
    outcome: str,
    evidence: str,
    instruction: str,
    method: str,
    configuration: str,
    setting: Decimal | None,
    rule: str,
    measured_on: date | None,
    reference_tool: CalibrationReinstatement | None,
    minimum: Decimal | None,
    maximum: Decimal | None,
    measured: Decimal | None,
    uncertainty: Decimal | None,
    unit: str,
    corrective_work: WorkDone | None,
) -> ImpactDisposition:
    case = candidate.case
    grant, today = _scope(user, case)
    measurement = MeasuredEvidence(
        instruction=instruction,
        method=method,
        configuration=configuration,
        setting=setting,
        rule=rule,
        measured_on=measured_on,
        reference_tool=reference_tool,
        minimum=minimum,
        maximum=maximum,
        measured=measured,
        uncertainty=uncertainty,
        unit=unit,
    )
    fields = dict(
        candidate=candidate,
        delegation=grant,
        organisation_id=case.organisation_id,
        outcome=outcome,
        evidence=evidence,
        corrective_work=corrective_work,
        **measurement,
    )
    if existing := services._retry(ImpactDisposition, request_id, fields):
        return existing
    _open(case)
    if candidate.kind == CandidateKind.GAP and outcome not in COVERAGE_OUTCOMES:
        raise RefusedError("Resolve coverage with evidence accounting for the missing period")
    if candidate.kind != CandidateKind.GAP and outcome == DispositionOutcome.GAP_RESOLVED:
        raise RefusedError("Only a coverage gap can be resolved as a gap")
    if outcome in MEASURED_OUTCOMES:
        _measurement(candidate, today, outcome, **measurement)
    elif any(value is not None and value != "" for value in measurement.values()):
        raise RefusedError("Record measured evidence as a no-effect assessment or recheck")
    if outcome == DispositionOutcome.REMEDIAL_COMPLETE:
        if corrective_work is None:
            raise RefusedError("Link the verified corrective work")
        if not candidate.follow_ups.filter(
            kind=FollowUpKind.LOGBOOK, verification__work=corrective_work
        ).exists():
            raise RefusedError("Verify the signed logbook evidence for the corrective work")
    if corrective_work:
        _correction(candidate, corrective_work)
    return ImpactDisposition.objects.create(submission=request_id, signed_on=today, **fields)


@transaction.atomic
def record_follow_up(
    user: User,
    candidate: ImpactCandidate,
    *,
    request_id: UUID,
    kind: str,
    requirement: str,
) -> ImpactFollowUp:
    case = candidate.case
    grant, today = _scope(user, case)
    fields = dict(
        candidate=candidate,
        delegation=grant,
        organisation_id=case.organisation_id,
        kind=kind,
        requirement=requirement,
    )
    if existing := services._retry(ImpactFollowUp, request_id, fields):
        return existing
    _open(case)
    return ImpactFollowUp.objects.create(submission=request_id, signed_on=today, **fields)


@transaction.atomic
def verify_follow_up(
    user: User,
    follow_up: ImpactFollowUp,
    *,
    request_id: UUID,
    evidence: str,
    work: WorkDone | None,
    release: Release | None,
) -> ImpactFollowUpEvidence:
    candidate = follow_up.candidate
    case = candidate.case
    grant, today = _scope(user, case)
    fields = dict(
        follow_up=follow_up,
        delegation=grant,
        organisation_id=case.organisation_id,
        evidence=evidence,
        work=work,
        release=release,
    )
    if existing := services._retry(ImpactFollowUpEvidence, request_id, fields):
        return existing
    _open(case)
    if hasattr(follow_up, "verification"):
        raise RefusedError("Verification is already recorded. Add a follow-up for new evidence")
    if follow_up.kind == FollowUpKind.RELEASE and release is None:
        raise RefusedError("Link the subsequent certificate of release to service")
    if follow_up.kind in {FollowUpKind.REWORK, FollowUpKind.LOGBOOK} and work is None:
        raise RefusedError("Link the verified corrective work")
    if release:
        if release.issued_on > today or (work and release.work_id != work.pk):
            raise RefusedError("Link the certificate for the recorded corrective work")
        _correction(candidate, release.work)
    if work:
        _correction(candidate, work)
    return ImpactFollowUpEvidence.objects.create(submission=request_id, signed_on=today, **fields)


def _pending(candidates: QuerySet[ImpactCandidate]) -> bool:
    for candidate in candidates:
        disposition = candidate.dispositions.values_list("outcome", flat=True).first()
        if (
            disposition is None
            or disposition in INCOMPLETE
            or candidate.follow_ups.filter(verification__isnull=True).exists()
            or (
                candidate.claim_id is not None
                and disposition != DispositionOutcome.EXCLUDED
                and not candidate.follow_ups.filter(
                    kind=FollowUpKind.SOURCE, verification__isnull=False
                ).exists()
            )
        ):
            return True
    return False


@transaction.atomic
def transition(
    user: User,
    case: ToolImpactCase,
    *,
    request_id: UUID,
    kind: TransitionKind,
    evidence: str,
) -> ImpactTransition:
    grant, today = _scope(user, case, ToolAction.IMPACT_CLOSE)
    fields = dict(
        case=case,
        organisation_id=case.organisation_id,
        delegation=grant,
        kind=kind,
        evidence=evidence,
    )
    if existing := services._retry(ImpactTransition, request_id, fields):
        return existing
    search = _search(case)
    previous = case.transitions.first()
    if is_closed(case) == (kind == TransitionKind.CLOSED):
        raise RefusedError("The case is already in this state")
    if kind == TransitionKind.CLOSED:
        if (
            previous
            and previous.kind == TransitionKind.REOPENED
            and search.entered_at <= previous.entered_at
        ):
            raise RefusedError("Record a search after reopening before signing closure")
        if _find(case, search.starts_on, search.ends_on):
            raise RefusedError("Run the search again to include newly recorded evidence")
        if _pending(case.candidates.all()):
            raise RefusedError(
                "Account for every unresolved candidate and required follow-up before closure"
            )
    return ImpactTransition.objects.create(
        submission=request_id, signed_on=today, search=search, **fields
    )


def has_new_sources(case: ToolImpactCase) -> bool:
    search = case.searches.first()
    return bool(search and _find(case, search.starts_on, search.ends_on))


def check_release(work: WorkDone, package: WorkPackage | None) -> None:
    matches = (
        Q(work=work) | Q(use__card__work=work) | Q(claim__work=work) | Q(claim__card__work=work)
    )
    if package is not None:
        matches |= (
            Q(use__card__package=package)
            | Q(issue__work_approval__package=package)
            | Q(claim__card__package=package)
        )
    candidates = ImpactCandidate.objects.filter(matches).select_related("case")
    if any(
        not is_closed(row.case) and _pending(candidates.filter(pk=row.pk)) for row in candidates
    ) or _unreviewed_source(work, package):
        raise RefusedError(
            "Resolve the linked affected-work finding before releasing the implicated work"
        )


def _unreviewed_source(work: WorkDone, package: WorkPackage | None) -> bool:
    """Check directly linked evidence even before the investigator runs a search."""
    use_links = Q(card__work=work)
    claim_links = Q(work=work) | Q(card__work=work)
    if package is not None:
        use_links |= Q(card__package=package)
        claim_links |= Q(card__package=package)
    sources = {
        "use": dict(ToolUse.objects.filter(use_links).values_list("id", "issue__tool_id")),
        "claim": dict(HistoricalToolClaim.objects.filter(claim_links).values_list("id", "tool_id")),
        "issue": dict(
            ToolIssue.objects.filter(work_approval__package=package).values_list("id", "tool_id")
        )
        if package is not None
        else {},
    }
    tool_ids = {tool_id for lookup in sources.values() for tool_id in lookup.values()}
    cases = ToolImpactCase.objects.filter(order__tool_id__in=tool_ids).select_related("order__tool")
    for case in cases:
        search = case.searches.first()
        starts = search.starts_on if search else date.min
        ends = search.ends_on if search else case.opened_on
        for entry in _find(case, starts, ends):
            if any(entry[key].pk in lookup for key, lookup in sources.items() if key in entry):
                return True
    return False
