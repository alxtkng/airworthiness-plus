"""Compliance Monitoring, GRC, Controls, and Audit services (REQ-420 to REQ-441)."""

import hashlib
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from django.db import IntegrityError, transaction

from airworthiness_plus.compliance.models import (
    ArtefactType,
    AuditEngagement,
    AuditItem,
    AuditType,
    AuditUniverseItem,
    CAPAActionType,
    CAPAItem,
    CAPAStatus,
    ClauseType,
    Control,
    ControlAssessment,
    ControlClauseLink,
    ControlType,
    EffectivenessRating,
    EngagementStatus,
    EvidenceArtefact,
    Finding,
    FindingLevel,
    FindingStatus,
    LineOfDefence,
    RCAMethod,
    RegulatoryClause,
    RegulatoryFramework,
    RiskTier,
    Workpaper,
)
from airworthiness_plus.hazards.models import Hazard
from airworthiness_plus.organisations.models import Organisation
from airworthiness_rules.dates import uk_today, utc_now

LEAD_DAYS = 30
LEVEL_2_MAX_DAYS = 92


class RefusedError(Exception):
    """Raised when a compliance monitoring action violates a regulatory or data rule."""


def today() -> date:
    """Return today's date in the United Kingdom; monkeypatched in tests."""
    return uk_today(utc_now())


def _add_twelve_months(on_date: date) -> date:
    try:
        return on_date.replace(year=on_date.year + 1)
    except ValueError:
        # 29 February -> 28 February next year.
        return on_date.replace(year=on_date.year + 1, day=28)


def _check_independent_auditor(area: str, auditor: str) -> None:
    if "compliance monitoring" in area.strip().lower() and (
        "compliance monitoring manager" in auditor.strip().lower()
    ):
        raise RefusedError(
            "An audit of the Compliance Monitoring System requires an independent auditor, "
            "not the Compliance Monitoring Manager (AMC1 CAO.A.100(b))."
        )


@transaction.atomic
def plan_audit(
    organisation: Organisation,
    *,
    area: str,
    audit_type: str,
    planned_on: date,
    auditor: str,
) -> AuditItem:
    """Add an audit to the Compliance Monitoring audit programme (REQ-420, REQ-421)."""
    clean_area = area.strip()
    clean_auditor = auditor.strip()
    if not clean_area:
        raise RefusedError("Enter an audit area.")
    if not clean_auditor:
        raise RefusedError("Enter an auditor.")
    if audit_type not in AuditType.values:
        raise RefusedError("Choose a valid audit type.")
    _check_independent_auditor(clean_area, clean_auditor)
    return AuditItem.objects.create(
        organisation=organisation,
        area=clean_area,
        audit_type=audit_type,
        planned_on=planned_on,
        auditor=clean_auditor,
    )


@transaction.atomic
def complete_audit(audit: AuditItem, *, completed_on: date) -> AuditItem:
    """Record completion of an audit and set the next due date 12 months ahead (REQ-420)."""
    if audit.completed_on is not None:
        raise RefusedError("This audit is already completed.")
    audit.completed_on = completed_on
    audit.next_due_on = _add_twelve_months(completed_on)
    audit.save(update_fields=["completed_on", "next_due_on"])
    return audit


@transaction.atomic
def raise_finding(
    organisation: Organisation,
    *,
    reference: str,
    title: str,
    level: str,
    raised_on: date,
    owner: str,
    due_on: date,
    audit_item: AuditItem | None = None,
    engagement: AuditEngagement | None = None,
    source: str = "",
    immediate_action: str = "",
    rca_method: str = "",
    preventive_action_plan: str = "",
) -> Finding:
    """Raise a compliance finding (Level 1, Level 2, or Observation) (REQ-422, REQ-423, REQ-441)."""
    clean_ref = reference.strip()
    clean_title = title.strip()
    clean_owner = owner.strip()
    clean_source = source.strip()
    clean_immediate = immediate_action.strip()
    clean_rca_method = rca_method.strip()
    clean_preventive = preventive_action_plan.strip()

    if not clean_ref:
        raise RefusedError("Enter a finding reference.")
    if not clean_title:
        raise RefusedError("Enter a finding description.")
    if not clean_owner:
        raise RefusedError("Enter a finding owner.")
    if level not in FindingLevel.values:
        raise RefusedError("Choose Level 1, Level 2, or Observation.")
    if clean_rca_method and clean_rca_method not in RCAMethod.values:
        raise RefusedError("Choose a valid root cause analysis method.")
    if due_on < raised_on:
        raise RefusedError("Corrective action due date cannot be before the raised date.")
    if level == FindingLevel.LEVEL_1 and not clean_immediate:
        raise RefusedError(
            "A Level 1 finding requires immediate action recorded when raised (CAO.B.050)."
        )
    if level == FindingLevel.LEVEL_2 and due_on > raised_on + timedelta(days=LEVEL_2_MAX_DAYS):
        raise RefusedError(
            "A Level 2 finding corrective action due date must be within 3 months of raising."
        )
    if audit_item is not None and audit_item.organisation_id != organisation.id:
        raise RefusedError("The selected audit belongs to a different organisation.")
    if engagement is not None and engagement.organisation_id != organisation.id:
        raise RefusedError("The selected audit engagement belongs to a different organisation.")
    if not clean_source:
        if engagement is not None:
            clean_source = f"{engagement.reference} {engagement.title}"
        elif audit_item is not None:
            clean_source = f"{audit_item.area} ({audit_item.audit_type})"

    try:
        return Finding.objects.create(
            organisation=organisation,
            audit_item=audit_item,
            engagement=engagement,
            reference=clean_ref,
            title=clean_title,
            source=clean_source,
            level=level,
            raised_on=raised_on,
            owner=clean_owner,
            due_on=due_on,
            rca_method=clean_rca_method,
            immediate_action=clean_immediate,
            preventive_action_plan=clean_preventive,
            status=FindingStatus.OPEN,
        )
    except IntegrityError as exc:
        raise RefusedError(f"Finding reference {clean_ref} already exists.") from exc


@transaction.atomic
def update_finding_response(
    finding: Finding,
    *,
    root_cause: str,
    immediate_action: str,
    corrective_action_plan: str,
    plan_accepted_on: date | None = None,
    action_submitted_on: date | None = None,
    due_on: date | None = None,
    rca_method: str | None = None,
    preventive_action_plan: str | None = None,
) -> Finding:
    """Record root cause, corrective action plan, and submission for verification (REQ-424)."""
    if finding.status == FindingStatus.CLOSED:
        raise RefusedError("Closed findings cannot be altered.")
    if due_on is not None:
        if due_on < finding.raised_on:
            raise RefusedError("Corrective action due date cannot be before the raised date.")
        if finding.level == FindingLevel.LEVEL_2 and due_on > finding.raised_on + timedelta(
            days=LEVEL_2_MAX_DAYS
        ):
            if plan_accepted_on is None and finding.plan_accepted_on is None:
                raise RefusedError(
                    "Extending a Level 2 finding beyond 3 months requires an accepted plan."
                )
        finding.due_on = due_on

    if rca_method is not None:
        clean_rca = rca_method.strip()
        if clean_rca and clean_rca not in RCAMethod.values:
            raise RefusedError("Choose a valid root cause analysis method.")
        finding.rca_method = clean_rca
    if preventive_action_plan is not None:
        finding.preventive_action_plan = preventive_action_plan.strip()

    finding.root_cause = root_cause.strip()
    finding.immediate_action = immediate_action.strip()
    finding.corrective_action_plan = corrective_action_plan.strip()
    finding.plan_accepted_on = plan_accepted_on
    finding.action_submitted_on = action_submitted_on
    if action_submitted_on is not None:
        if not finding.root_cause or not finding.corrective_action_plan:
            raise RefusedError(
                "Root cause and corrective action plan are required "
                "before submitting for verification."
            )
        finding.status = FindingStatus.AWAITING_VERIFICATION
    finding.save()
    return finding


@transaction.atomic
def verify_and_close_finding(
    finding: Finding,
    *,
    verified_on: date,
    verified_by: str,
    verification_notes: str = "",
) -> Finding:
    """Verify corrective action and close the finding (REQ-424, REQ-434)."""
    if finding.status == FindingStatus.CLOSED:
        raise RefusedError("This finding is already closed.")
    clean_verifier = verified_by.strip()
    if not clean_verifier:
        raise RefusedError("Enter who verified the corrective action.")
    if clean_verifier.lower() == finding.owner.strip().lower():
        raise RefusedError(
            "The verifier must be independent of the finding owner "
            "(Three Lines separation of duties)."
        )
    if not finding.root_cause or not finding.corrective_action_plan:
        raise RefusedError("Record root cause and corrective action plan before closing.")
    if verified_on < finding.raised_on:
        raise RefusedError("Verification date cannot be before the raised date.")

    finding.verified_on = verified_on
    finding.verified_by = clean_verifier
    finding.verification_notes = verification_notes.strip()
    finding.status = FindingStatus.CLOSED
    finding.save()
    return finding


@dataclass(frozen=True)
class AuditLine:
    audit: AuditItem
    status_text: str
    finding_count: int


@dataclass(frozen=True)
class FindingLine:
    finding: Finding
    status_text: str


def audit_programme_lines(organisation: Organisation) -> list[AuditLine]:
    """Return audit programme items with computed status text."""
    as_of = today()
    audits = list(AuditItem.objects.filter(organisation=organisation).prefetch_related("findings"))
    lines: list[AuditLine] = []
    for audit in audits:
        if audit.completed_on is not None:
            status_text = "Completed"
        else:
            days = (audit.planned_on - as_of).days
            if days < 0:
                status_text = f"Overdue by {abs(days)} Days"
            elif days <= LEAD_DAYS:
                status_text = f"Due in {days} Days"
            else:
                status_text = "Planned"
        lines.append(
            AuditLine(
                audit=audit,
                status_text=status_text,
                finding_count=audit.findings.count(),
            )
        )
    return lines


def finding_lines(organisation: Organisation, *, view: str = "all") -> list[FindingLine]:
    """Return compliance findings filtered by 'all', 'open', or 'closed'."""
    as_of = today()
    qs = Finding.objects.filter(organisation=organisation).select_related("audit_item")
    if view == "open":
        qs = qs.filter(status__in=[FindingStatus.OPEN, FindingStatus.AWAITING_VERIFICATION])
    elif view == "closed":
        qs = qs.filter(status=FindingStatus.CLOSED)

    lines: list[FindingLine] = []
    for finding in qs:
        if finding.status == FindingStatus.CLOSED:
            status_text = "Closed"
        elif finding.status == FindingStatus.AWAITING_VERIFICATION:
            status_text = "Awaiting Verification"
        else:
            days = (finding.due_on - as_of).days
            if days < 0:
                status_text = f"Overdue by {abs(days)} Days"
            elif days <= LEAD_DAYS:
                status_text = f"Due in {days} Days"
            else:
                status_text = "Open"
        lines.append(FindingLine(finding=finding, status_text=status_text))
    return lines


def _require_text(value: str, message: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise RefusedError(message)
    return cleaned


def _require_same_org(record: object, organisation: Organisation, label: str) -> None:
    if getattr(record, "organisation_id", None) != organisation.id:
        raise RefusedError(f"The selected {label} belongs to a different organisation.")


def _supersede_record[SupersedableT](
    record: SupersedableT, replacement: SupersedableT, label: str
) -> SupersedableT:
    if getattr(record, "pk", None) == getattr(replacement, "pk", None):
        raise RefusedError(f"A {label} cannot supersede itself.")
    if getattr(record, "organisation_id", None) != getattr(replacement, "organisation_id", None):
        raise RefusedError(f"Replacement {label} must belong to the same organisation.")
    if getattr(record, "superseded_by_id", None) is not None:
        raise RefusedError(f"This {label} has already been superseded.")
    record.superseded_by = replacement  # type: ignore[attr-defined]
    record.save(update_fields=["superseded_by"])  # type: ignore[attr-defined]
    return record


@transaction.atomic
def supersede_finding(finding: Finding, replacement: Finding) -> Finding:
    """Mark a finding as superseded by a replacement finding (REQ-435)."""
    return _supersede_record(finding, replacement, "finding")


@transaction.atomic
def add_regulatory_clause(
    organisation: Organisation,
    *,
    framework: str,
    reference: str,
    title: str,
    clause_type: str = ClauseType.IR,
    parent_reference: str = "",
    source_amendment: str = "",
    text: str = "",
) -> RegulatoryClause:
    """Add a regulatory clause to the organisation's register (REQ-438)."""
    if framework not in RegulatoryFramework.values:
        raise RefusedError("Choose a valid regulatory framework.")
    if clause_type not in ClauseType.values:
        raise RefusedError("Choose a valid clause type.")
    clean_ref = _require_text(reference, "Enter a clause reference.")
    clean_title = _require_text(title, "Enter a clause title.")
    try:
        return RegulatoryClause.objects.create(
            organisation=organisation,
            framework=framework,
            reference=clean_ref,
            title=clean_title,
            clause_type=clause_type,
            parent_reference=parent_reference.strip(),
            source_amendment=source_amendment.strip(),
            text=text.strip(),
        )
    except IntegrityError as exc:
        raise RefusedError(f"Regulatory clause {framework} {clean_ref} already exists.") from exc


@transaction.atomic
def supersede_regulatory_clause(
    clause: RegulatoryClause, replacement: RegulatoryClause
) -> RegulatoryClause:
    """Mark a regulatory clause as superseded by a replacement clause (REQ-435, REQ-438)."""
    return _supersede_record(clause, replacement, "regulatory clause")


@transaction.atomic
def add_control(
    organisation: Organisation,
    *,
    reference: str,
    title: str,
    owner: str,
    description: str = "",
    control_type: str = ControlType.PREVENTIVE,
    next_review_on: date | None = None,
) -> Control:
    """Add a reusable internal control to the organisation's register (REQ-439)."""
    clean_ref = _require_text(reference, "Enter a control reference.")
    clean_title = _require_text(title, "Enter a control title.")
    clean_owner = _require_text(owner, "Enter a control owner.")
    if control_type not in ControlType.values:
        raise RefusedError("Choose a valid control type.")
    try:
        return Control.objects.create(
            organisation=organisation,
            reference=clean_ref,
            title=clean_title,
            description=description.strip(),
            control_type=control_type,
            owner=clean_owner,
            next_review_on=next_review_on,
        )
    except IntegrityError as exc:
        raise RefusedError(f"Control reference {clean_ref} already exists.") from exc


@transaction.atomic
def link_control_to_clause(
    control: Control,
    clause: RegulatoryClause,
    *,
    rationale: str = "",
) -> ControlClauseLink:
    """Link an internal control to a regulatory clause within the same organisation (REQ-439)."""
    if control.organisation_id != clause.organisation_id:
        raise RefusedError("Control and regulatory clause must belong to the same organisation.")
    try:
        return ControlClauseLink.objects.create(
            organisation=control.organisation,
            control=control,
            clause=clause,
            rationale=rationale.strip(),
        )
    except IntegrityError as exc:
        raise RefusedError("This control is already linked to the regulatory clause.") from exc


@transaction.atomic
def assess_control(
    control: Control,
    *,
    assessed_on: date,
    assessed_by: str = "",
    assessor: str = "",
    design_effectiveness: str,
    operating_effectiveness: str,
    notes: str = "",
    next_review_on: date | None = None,
) -> ControlAssessment:
    """Record an independent effectiveness assessment for a control (REQ-434, REQ-439)."""
    clean_assessor = _require_text(assessed_by or assessor, "Enter the control assessor.")
    if clean_assessor.lower() == control.owner.strip().lower():
        raise RefusedError(
            "Control assessor must be independent of the control owner "
            "(Three Lines separation of duties)."
        )
    if design_effectiveness not in EffectivenessRating.values:
        raise RefusedError("Choose a valid design effectiveness rating.")
    if operating_effectiveness not in EffectivenessRating.values:
        raise RefusedError("Choose a valid operating effectiveness rating.")

    assessment = ControlAssessment.objects.create(
        organisation=control.organisation,
        control=control,
        assessed_on=assessed_on,
        assessor=clean_assessor,
        design_effectiveness=design_effectiveness,
        operating_effectiveness=operating_effectiveness,
        notes=notes.strip(),
    )
    control.design_effectiveness = design_effectiveness
    control.operating_effectiveness = operating_effectiveness
    control.last_assessed_on = assessed_on
    update_fields = ["design_effectiveness", "operating_effectiveness", "last_assessed_on"]
    if next_review_on is not None:
        control.next_review_on = next_review_on
        update_fields.append("next_review_on")
    control.save(update_fields=update_fields)
    return assessment


@transaction.atomic
def supersede_control(control: Control, replacement: Control) -> Control:
    """Mark a control as superseded by a replacement control (REQ-435, REQ-439)."""
    return _supersede_record(control, replacement, "control")


@transaction.atomic
def add_audit_universe_item(
    organisation: Organisation,
    *,
    reference: str,
    process_area: str,
    owner: str,
    line_of_defence: str = LineOfDefence.FIRST,
    risk_tier: str = RiskTier.MEDIUM,
    frequency_months: int = 12,
) -> AuditUniverseItem:
    """Add an auditable process or entity to the Audit Universe (REQ-440)."""
    clean_ref = _require_text(reference, "Enter an audit universe reference.")
    clean_area = _require_text(process_area, "Enter a process area.")
    clean_owner = _require_text(owner, "Enter a process owner.")
    if line_of_defence not in LineOfDefence.values:
        raise RefusedError("Choose a valid line of defence.")
    if risk_tier not in RiskTier.values:
        raise RefusedError("Choose a valid risk tier.")
    if frequency_months < 1:
        raise RefusedError("Audit frequency must be at least 1 month.")
    try:
        return AuditUniverseItem.objects.create(
            organisation=organisation,
            reference=clean_ref,
            process_area=clean_area,
            line_of_defence=line_of_defence,
            risk_tier=risk_tier,
            frequency_months=frequency_months,
            owner=clean_owner,
        )
    except IntegrityError as exc:
        raise RefusedError(f"Audit universe reference {clean_ref} already exists.") from exc


@transaction.atomic
def start_audit_engagement(
    organisation: Organisation,
    *,
    reference: str,
    title: str,
    lead_auditor: str,
    planned_start: date,
    planned_end: date,
    audit_item: AuditItem | None = None,
    universe_item: AuditUniverseItem | None = None,
    scope: str = "",
    sampling_plan: str = "",
    actual_start: date | None = None,
    status: str = EngagementStatus.FIELDWORK,
) -> AuditEngagement:
    """Start an ISO 19011 audit engagement with independence checks (REQ-434, REQ-440)."""
    clean_ref = _require_text(reference, "Enter an engagement reference.")
    clean_title = _require_text(title, "Enter an engagement title.")
    clean_lead = _require_text(lead_auditor, "Enter a lead auditor.")
    if status not in EngagementStatus.values:
        raise RefusedError("Choose a valid engagement status.")
    if planned_end < planned_start:
        raise RefusedError("Planned end date cannot be before planned start date.")

    if audit_item is not None:
        _require_same_org(audit_item, organisation, "audit item")
        _check_independent_auditor(audit_item.area, clean_lead)
    if universe_item is not None:
        _require_same_org(universe_item, organisation, "audit universe item")
        if clean_lead.lower() == universe_item.owner.strip().lower():
            raise RefusedError(
                "Lead auditor must be independent of the process owner "
                "(Three Lines separation of duties)."
            )
        _check_independent_auditor(universe_item.process_area, clean_lead)
    _check_independent_auditor(clean_title, clean_lead)

    try:
        return AuditEngagement.objects.create(
            organisation=organisation,
            audit_item=audit_item,
            universe_item=universe_item,
            reference=clean_ref,
            title=clean_title,
            scope=scope.strip(),
            sampling_plan=sampling_plan.strip(),
            lead_auditor=clean_lead,
            planned_start=planned_start,
            planned_end=planned_end,
            actual_start=actual_start,
            status=status,
        )
    except IntegrityError as exc:
        raise RefusedError(f"Engagement reference {clean_ref} already exists.") from exc


@transaction.atomic
def complete_audit_engagement(engagement: AuditEngagement, *, actual_end: date) -> AuditEngagement:
    """Complete an audit engagement and record its actual end date (REQ-440)."""
    if engagement.status == EngagementStatus.COMPLETED:
        raise RefusedError("This audit engagement is already completed.")
    if engagement.actual_start is not None and actual_end < engagement.actual_start:
        raise RefusedError("Actual end date cannot be before actual start date.")
    engagement.actual_end = actual_end
    engagement.status = EngagementStatus.COMPLETED
    engagement.save(update_fields=["actual_end", "status"])
    return engagement


@transaction.atomic
def add_workpaper(
    engagement: AuditEngagement,
    *,
    reference: str,
    title: str,
    prepared_by: str,
    prepared_on: date,
    procedure: str = "",
    sample_tested: str = "",
    conclusion: str = "",
    reviewed_by: str = "",
    reviewed_on: date | None = None,
) -> Workpaper:
    """Record an audit workpaper under an engagement (REQ-440)."""
    clean_ref = _require_text(reference, "Enter a workpaper reference.")
    clean_title = _require_text(title, "Enter a workpaper title.")
    clean_preparer = _require_text(prepared_by, "Enter who prepared the workpaper.")
    clean_reviewer = reviewed_by.strip()
    if clean_reviewer and clean_reviewer.lower() == clean_preparer.lower():
        raise RefusedError("Workpaper reviewer must be independent of the preparer.")
    return Workpaper.objects.create(
        organisation=engagement.organisation,
        engagement=engagement,
        reference=clean_ref,
        title=clean_title,
        procedure=procedure.strip(),
        sample_tested=sample_tested.strip(),
        conclusion=conclusion.strip(),
        prepared_by=clean_preparer,
        prepared_on=prepared_on,
        reviewed_by=clean_reviewer,
        reviewed_on=reviewed_on,
    )


@transaction.atomic
def attach_evidence_artefact(
    organisation: Organisation,
    *,
    reference: str,
    title: str,
    collected_by: str,
    collected_on: date,
    artefact_type: str = ArtefactType.DOCUMENT,
    workpaper: Workpaper | None = None,
    control_assessment: ControlAssessment | None = None,
    finding: Finding | None = None,
    sha256_digest: str = "",
    content_bytes: bytes | None = None,
    notes: str = "",
) -> EvidenceArtefact:
    """Attach an objective evidence artefact with SHA-256 integrity digest (REQ-440)."""
    clean_ref = _require_text(reference, "Enter an evidence reference.")
    clean_title = _require_text(title, "Enter an evidence title.")
    clean_collector = _require_text(collected_by, "Enter who collected the evidence.")
    if artefact_type not in ArtefactType.values:
        raise RefusedError("Choose a valid evidence artefact type.")
    if workpaper is not None:
        _require_same_org(workpaper, organisation, "workpaper")
    if control_assessment is not None:
        _require_same_org(control_assessment, organisation, "control assessment")
    if finding is not None:
        _require_same_org(finding, organisation, "finding")

    clean_digest = sha256_digest.strip().lower()
    if content_bytes is not None:
        computed = hashlib.sha256(content_bytes).hexdigest()
        if clean_digest and clean_digest != computed:
            raise RefusedError("Provided SHA-256 digest does not match content bytes.")
        clean_digest = computed
    elif clean_digest:
        if len(clean_digest) != 64 or any(ch not in "0123456789abcdef" for ch in clean_digest):
            raise RefusedError("SHA-256 digest must be a 64-character hexadecimal string.")

    return EvidenceArtefact.objects.create(
        organisation=organisation,
        workpaper=workpaper,
        control_assessment=control_assessment,
        finding=finding,
        reference=clean_ref,
        title=clean_title,
        artefact_type=artefact_type,
        sha256_digest=clean_digest,
        collected_by=clean_collector,
        collected_on=collected_on,
        notes=notes.strip(),
    )


@transaction.atomic
def create_capa_item(
    organisation: Organisation,
    *,
    reference: str,
    description: str,
    owner: str,
    due_on: date,
    action_type: str = CAPAActionType.CORRECTIVE,
    finding: Finding | None = None,
    hazard: Hazard | None = None,
) -> CAPAItem:
    """Create a Corrective or Preventive Action item linked to a Finding or Hazard (REQ-441)."""
    clean_ref = _require_text(reference, "Enter a CAPA reference.")
    clean_desc = _require_text(description, "Enter a CAPA action plan description.")
    clean_owner = _require_text(owner, "Enter a CAPA owner.")
    if action_type not in CAPAActionType.values:
        raise RefusedError("Choose a valid CAPA action type.")
    if finding is not None:
        _require_same_org(finding, organisation, "finding")
    if hazard is not None:
        _require_same_org(hazard, organisation, "hazard")
    try:
        return CAPAItem.objects.create(
            organisation=organisation,
            finding=finding,
            hazard=hazard,
            reference=clean_ref,
            action_type=action_type,
            description=clean_desc,
            owner=clean_owner,
            due_on=due_on,
            status=CAPAStatus.OPEN,
        )
    except IntegrityError as exc:
        raise RefusedError(f"CAPA reference {clean_ref} already exists.") from exc


@transaction.atomic
def submit_capa_for_verification(capa: CAPAItem, *, completed_on: date) -> CAPAItem:
    """Submit a completed CAPA item for independent verification (REQ-441)."""
    if capa.status == CAPAStatus.CLOSED:
        raise RefusedError("Closed CAPA items cannot be altered.")
    capa.completed_on = completed_on
    capa.status = CAPAStatus.AWAITING_VERIFICATION
    capa.save(update_fields=["completed_on", "status"])
    return capa


@transaction.atomic
def verify_and_close_capa_item(
    capa: CAPAItem,
    *,
    verified_by: str,
    verified_on: date,
    verification_notes: str = "",
) -> CAPAItem:
    """Independently verify and close a CAPA item (REQ-434, REQ-441)."""
    if capa.status == CAPAStatus.CLOSED:
        raise RefusedError("This CAPA item is already closed.")
    clean_verifier = _require_text(verified_by, "Enter who verified the CAPA item.")
    if clean_verifier.lower() == capa.owner.strip().lower():
        raise RefusedError(
            "CAPA verifier must be independent of the CAPA owner "
            "(Three Lines separation of duties)."
        )
    capa.verified_by = clean_verifier
    capa.verified_on = verified_on
    capa.verification_notes = verification_notes.strip()
    capa.status = CAPAStatus.CLOSED
    capa.save(update_fields=["verified_by", "verified_on", "verification_notes", "status"])
    return capa


def _read_xlsx_rows(path: Path) -> list[dict[str, str]]:
    """Read rows from the first sheet of an xlsx workbook using Python stdlib."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            ss_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))  # noqa: S314
            for si in ss_root.findall(".//m:si", ns):
                shared.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))
        ws_root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))  # noqa: S314
        parsed_rows: list[list[str]] = []
        for row_el in ws_root.findall(".//m:row", ns):
            cells: list[str] = []
            for cell_el in row_el.findall("m:c", ns):
                cell_type = cell_el.attrib.get("t")
                inline = "".join(t.text or "" for t in cell_el.findall(".//m:t", ns))
                val_el = cell_el.find("m:v", ns)
                if inline:
                    cells.append(inline.strip())
                elif val_el is not None and val_el.text is not None:
                    if cell_type == "s":
                        cells.append(shared[int(val_el.text)].strip())
                    else:
                        cells.append(val_el.text.strip())
                else:
                    cells.append("")
            if any(cells):
                parsed_rows.append(cells)

    if not parsed_rows:
        return []
    headers = parsed_rows[0]
    result: list[dict[str, str]] = []
    for row in parsed_rows[1:]:
        padded = row + [""] * max(0, len(headers) - len(row))
        result.append(dict(zip(headers, padded[: len(headers)], strict=True)))
    return result


@transaction.atomic
def import_part_145_clauses_from_xlsx(
    organisation: Organisation,
    xlsx_path: Path,
) -> list[RegulatoryClause]:
    """Import Part-145 clauses from EU_1321_2014_Regulations.xlsx (REQ-438)."""
    if not xlsx_path.exists():
        raise RefusedError(f"Regulation workbook not found: {xlsx_path}")

    existing_refs = set(
        RegulatoryClause.objects.filter(
            organisation=organisation,
            framework=RegulatoryFramework.PART_145,
            superseded_by__isnull=True,
        ).values_list("reference", flat=True)
    )
    created: list[RegulatoryClause] = []
    type_map = {
        "IR": ClauseType.IR,
        "AMC": ClauseType.AMC,
        "GM": ClauseType.GM,
    }
    for row in _read_xlsx_rows(xlsx_path):
        ref = row.get("Reference", "").strip()
        title = row.get("Title", "").strip()
        if not ref or not title or ref in existing_refs:
            continue
        raw_type = row.get("Type", "").strip().upper()
        clause = RegulatoryClause.objects.create(
            organisation=organisation,
            framework=RegulatoryFramework.PART_145,
            reference=ref[:80],
            title=title[:250],
            clause_type=type_map.get(raw_type, ClauseType.STANDARD),
            parent_reference=row.get("Parent IR", "").strip()[:80],
            source_amendment=row.get("Source / Amendment", "").strip()[:120],
            text=row.get("Text", "").strip(),
        )
        existing_refs.add(ref)
        created.append(clause)
    return created
