"""Compliance Monitoring, GRC, Controls, and Audit services (REQ-420 to REQ-441)."""

import hashlib
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from django.db import IntegrityError, transaction
from django.db.models import Q

from airworthiness_plus.compliance.models import (
    AccountableManagerReview,
    ArtefactType,
    AuditEngagement,
    AuditItem,
    AuditMethod,
    AuditReport,
    AuditScope,
    AuditType,
    AuditUniverseItem,
    CAPAActionType,
    CAPAItem,
    CAPAStatus,
    ClauseType,
    ConclusionRating,
    Control,
    ControlAssessment,
    ControlClauseLink,
    ControlType,
    EffectivenessRating,
    EngagementStatus,
    EvidenceArtefact,
    Finding,
    FindingLevel,
    FindingSourceType,
    FindingStatus,
    LineOfDefence,
    OperationalGate,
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

FINDING_DUE_DAYS: dict[tuple[str, str], int] = {
    (FindingLevel.LEVEL_1, "High"): 1,
    (FindingLevel.LEVEL_1, "Medium"): 1,
    (FindingLevel.LEVEL_1, "Low"): 1,
    (FindingLevel.LEVEL_2, "High"): 7,
    (FindingLevel.LEVEL_2, "Medium"): 30,
    (FindingLevel.LEVEL_2, "Low"): 90,
    (FindingLevel.LEVEL_3, "High"): 365,
    (FindingLevel.LEVEL_3, "Medium"): 365,
    (FindingLevel.LEVEL_3, "Low"): 365,
    (FindingLevel.OBSERVATION, "Low"): 365,
}


def default_finding_due_date(level: str, raised_on: date, *, risk_tier: str = "Low") -> date:
    """Return the default finding due date in days for a given level and risk tier."""
    days = FINDING_DUE_DAYS.get((level, risk_tier))
    if days is None:
        days = FINDING_DUE_DAYS.get((level, "Low"), 90)
    return raised_on + timedelta(days=days)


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
    audit_scope: str = AuditScope.VERTICAL,
    functional_area: str = "",
    audit_method: str = AuditMethod.SYSTEM,
    is_remote: bool = False,
    is_night_shift: bool = False,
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
    if audit_scope not in AuditScope.values:
        raise RefusedError("Choose Vertical or Horizontal audit scope.")
    if audit_method not in AuditMethod.values:
        raise RefusedError("Choose a valid audit method.")
    _check_independent_auditor(clean_area, clean_auditor)
    return AuditItem.objects.create(
        organisation=organisation,
        area=clean_area,
        audit_type=audit_type,
        planned_on=planned_on,
        auditor=clean_auditor,
        audit_scope=audit_scope,
        functional_area=functional_area.strip(),
        audit_method=audit_method,
        is_remote=is_remote,
        is_night_shift=is_night_shift,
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
    due_on: date | None = None,
    risk_tier: str = "Low",
    audit_item: AuditItem | None = None,
    engagement: AuditEngagement | None = None,
    regulation: str = "",
    finding_source: str = FindingSourceType.INTERNAL,
    source: str = "",
    problem_statement: str = "",
    erc_initial: str = "",
    operational_gate: str = OperationalGate.CONTINUE,
    gate_rationale: str = "",
    immediate_action: str = "",
    rca_method: str = "",
    preventive_action_plan: str = "",
) -> Finding:
    """Raise a compliance finding (Level 1, Level 2, or Level 3) (REQ-422, REQ-423, REQ-441)."""
    clean_ref = reference.strip()
    clean_title = title.strip()
    clean_owner = owner.strip()
    clean_regulation = regulation.strip()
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
        raise RefusedError("Choose Level 1, Level 2, or Level 3.")
    if due_on is None:
        due_on = default_finding_due_date(level, raised_on, risk_tier=risk_tier)
    if finding_source not in FindingSourceType.values:
        raise RefusedError("Choose a valid finding source type.")
    if operational_gate not in OperationalGate.values:
        raise RefusedError("Choose a valid operational gate.")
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
            regulation=clean_regulation,
            finding_source=finding_source,
            source=clean_source,
            level=level,
            raised_on=raised_on,
            owner=clean_owner,
            due_on=due_on,
            problem_statement=problem_statement.strip(),
            erc_initial=erc_initial.strip(),
            operational_gate=operational_gate,
            gate_rationale=gate_rationale.strip(),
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
        qs = qs.filter(
            status__in=[
                FindingStatus.OPEN,
                FindingStatus.EXTENDED,
                FindingStatus.AWAITING_VERIFICATION,
            ]
        )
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
            elif finding.status == FindingStatus.EXTENDED:
                status_text = "Extended"
            elif days <= LEAD_DAYS:
                status_text = f"Due in {days} Days"
            else:
                status_text = "Open"
        lines.append(FindingLine(finding=finding, status_text=status_text))
    return lines


@dataclass(frozen=True)
class MatrixClauseRow:
    """One Part-145 Section A clause row in the CAP 2375 Table 1 Regulatory Matrix."""

    clause: str
    title: str
    exposition_chapter: str
    applicability: str
    functional_areas: str
    open_findings: list[Finding]


PART_145_SECTION_A_MATRIX: tuple[tuple[str, str, str, str, str], ...] = (
    ("145.A.10", "Scope", "1.9", "Core", "Base Maintenance, Line Maintenance, Quality"),
    ("145.A.15", "Application for an Organisation Certificate", "1.1", "Core", "Quality"),
    (
        "145.A.20",
        "Terms of Approval and Scope of Work",
        "1.9",
        "Core",
        "Base Maintenance, Line Maintenance, Quality",
    ),
    (
        "145.A.25",
        "Facilities",
        "1.8, 2.7",
        "Core",
        "Base Maintenance, Line Maintenance, Receiving and Storage",
    ),
    (
        "145.A.30",
        "Personnel",
        "1.3, 1.4, 1.7, 3.6, 3.9, 3.12-3.14, 3.17, 3.19",
        "Core",
        "All Functional Areas",
    ),
    (
        "145.A.35",
        "Certifying Staff and Support Staff",
        "1.6, 3.9, 3.10",
        "Core",
        "Base Maintenance, Line Maintenance, Quality",
    ),
    (
        "145.A.37",
        "Airworthiness Review Staff",
        "1.6.2, 1.9.8, 2.29, 3.11",
        "Optional",
        "Airworthiness Review",
    ),
    (
        "145.A.40",
        "Equipment and Tools",
        "2.4, 2.5, 2.6",
        "Core",
        "Base Maintenance, Line Maintenance, Receiving and Storage",
    ),
    (
        "145.A.42",
        "Components",
        "2.2, 2.3, 2.19, 2.20, 2.30, 2.34",
        "Core",
        "Receiving and Storage, Base Maintenance, Line Maintenance",
    ),
    (
        "145.A.45",
        "Maintenance Data",
        "2.8, 2.27",
        "Core",
        "Base Maintenance, Line Maintenance, Quality",
    ),
    ("145.A.47", "Production Planning", "2.22, 2.26, 2.28", "Core", "Base Maintenance, Planning"),
    (
        "145.A.48",
        "Performance of Maintenance",
        "2.13, 2.23, 2.25",
        "Core",
        "Base Maintenance, Line Maintenance",
    ),
    (
        "145.A.50",
        "Certification of Maintenance",
        "2.16",
        "Core",
        "Base Maintenance, Line Maintenance",
    ),
    ("145.A.55", "Record-Keeping", "2.14, 2.21, 3.22", "Core", "All Functional Areas"),
    ("145.A.60", "Occurrence Reporting", "2.18", "Core", "All Functional Areas"),
    (
        "145.A.65",
        "Maintenance Procedures",
        "Part 2",
        "Core",
        "Base Maintenance, Line Maintenance",
    ),
    (
        "145.A.70",
        "Maintenance Organisation Exposition",
        "Part 0, 1.10, 1.11",
        "Core",
        "Quality",
    ),
    (
        "145.A.75",
        "Privileges",
        "1.9, 5.2, 5.3",
        "Core",
        "Base Maintenance, Line Maintenance",
    ),
    ("145.A.85", "Changes to the Organisation", "1.10, 1.11, 3.5", "Core", "Quality"),
    ("145.A.90", "Continued Validity", "1.1", "Core", "Quality"),
    ("145.A.95", "Findings and Observations", "3.8.3", "Core", "Quality"),
    ("145.A.120", "Means of Compliance", "1.12, 5.5", "Core", "Quality"),
    ("145.A.140", "Access", "1.1.1", "Core", "All Functional Areas"),
    (
        "145.A.155",
        "Immediate Reaction to a Safety Problem",
        "1.1.2, 3.7",
        "Core",
        "All Functional Areas",
    ),
    ("145.A.200", "Management System", "Part 3 (3.1-3.8)", "Core", "All Functional Areas"),
    (
        "145.A.200A",
        "Information Security Management System",
        "To Be Checked",
        "To Be Checked",
        "UK Civil Aviation Authority applicability pending",
    ),
    (
        "145.A.202",
        "Internal Safety Reporting Scheme",
        "3.2",
        "To Be Checked",
        "UK text alignment check",
    ),
    (
        "145.A.205",
        "Contracting and Subcontracting",
        "2.1, 5.2, 5.4",
        "Optional",
        "Subcontracting",
    ),
)


def part145_regulatory_matrix(organisation: Organisation) -> list[MatrixClauseRow]:
    """Return the 28 verbatim Part-145 Section A clauses with linked open findings."""
    open_findings = list(
        Finding.objects.filter(organisation=organisation).exclude(status=FindingStatus.CLOSED)
    )
    rows: list[MatrixClauseRow] = []
    for clause, title, moe, app, areas in PART_145_SECTION_A_MATRIX:
        linked = [f for f in open_findings if f.regulation.startswith(clause)]
        rows.append(
            MatrixClauseRow(
                clause=clause,
                title=title,
                exposition_chapter=moe,
                applicability=app,
                functional_areas=areas,
                open_findings=linked,
            )
        )
    return rows


@dataclass(frozen=True)
class AccountableManagerCheckStatus:
    """Half-yearly Accountable Manager review status (minimum twice per year)."""

    status_label: str
    detail: str
    last_review_date: date | None
    next_due_date: date | None


def _add_six_months(on_date: date) -> date:
    """Return the calendar date six months after ``on_date``."""
    month = on_date.month + 6
    year = on_date.year + (month - 1) // 12
    month = ((month - 1) % 12) + 1
    day = (
        min(on_date.day, 28)
        if month == 2
        else min(on_date.day, 30 if month in (4, 6, 9, 11) else 31)
    )
    return date(year, month, day)


def accountable_manager_check_status(organisation: Organisation) -> AccountableManagerCheckStatus:
    """Evaluate if the Accountable Manager checked Compliance Monitoring within 6 months."""
    as_of = today()
    latest = (
        AccountableManagerReview.objects.filter(organisation=organisation, signed_off=True)
        .order_by("-review_date", "-id")
        .first()
    )
    if latest is None:
        return AccountableManagerCheckStatus(
            status_label="Overdue",
            detail="No signed-off Accountable Manager review recorded (minimum: twice per year).",
            last_review_date=None,
            next_due_date=None,
        )
    next_due = _add_six_months(latest.review_date)
    days_remaining = (next_due - as_of).days
    if days_remaining < 0:
        return AccountableManagerCheckStatus(
            status_label=f"Overdue by {abs(days_remaining)} Days",
            detail="Minimum requirement: at least twice per year (every 6 months).",
            last_review_date=latest.review_date,
            next_due_date=next_due,
        )
    if days_remaining <= LEAD_DAYS:
        return AccountableManagerCheckStatus(
            status_label=f"Due in {days_remaining} Days",
            detail="Minimum requirement: at least twice per year (every 6 months).",
            last_review_date=latest.review_date,
            next_due_date=next_due,
        )
    return AccountableManagerCheckStatus(
        status_label="Compliant",
        detail="Minimum requirement met: at least twice per year (every 6 months).",
        last_review_date=latest.review_date,
        next_due_date=next_due,
    )


@transaction.atomic
def add_accountable_manager_review(
    organisation: Organisation,
    *,
    review_date: date,
    period_covered: str,
    cm_manager: str,
    accountable_manager: str,
    summary: str,
    signed_off: bool = False,
) -> AccountableManagerReview:
    """Record a periodic Compliance Feedback Review with the Accountable Manager."""
    clean_period = _require_text(period_covered, "Enter the period covered.")
    clean_cm = _require_text(cm_manager, "Enter the Compliance Monitoring Manager.")
    clean_am = _require_text(accountable_manager, "Enter the Accountable Manager.")
    clean_summary = _require_text(summary, "Enter a summary of actions.")
    return AccountableManagerReview.objects.create(
        organisation=organisation,
        review_date=review_date,
        period_covered=clean_period,
        cm_manager=clean_cm,
        accountable_manager=clean_am,
        summary=clean_summary,
        signed_off=signed_off,
    )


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


def _add_years(on_date: date, years: int) -> date:
    try:
        return on_date.replace(year=on_date.year + years)
    except ValueError:
        return on_date.replace(year=on_date.year + years, day=28)


def engagement_findings(engagement: AuditEngagement) -> list[Finding]:
    """Return active findings linked to an engagement or its parent programme audit item."""
    query = Q(engagement=engagement)
    if engagement.audit_item_id is not None:
        query |= Q(audit_item_id=engagement.audit_item_id)
    return list(
        Finding.objects.filter(
            organisation=engagement.organisation,
            superseded_by__isnull=True,
        )
        .filter(query)
        .order_by("reference", "id")
    )


def get_or_init_audit_report(engagement: AuditEngagement) -> AuditReport:
    """Return the existing AuditReport or an unsaved draft pre-populated from the engagement."""
    existing = AuditReport.objects.filter(engagement=engagement).first()
    if existing is not None:
        return existing
    audit_item = engagement.audit_item
    return AuditReport(
        organisation=engagement.organisation,
        engagement=engagement,
        audit_objectives=engagement.scope,
        operational_area=audit_item.area if audit_item is not None else engagement.title,
        functional_areas=audit_item.functional_area if audit_item is not None else "",
        audit_mode=audit_item.audit_type if audit_item is not None else AuditType.PLANNED,
        night_shift=audit_item.is_night_shift if audit_item is not None else False,
        audit_method=audit_item.audit_method if audit_item is not None else AuditMethod.SYSTEM,
        is_remote=audit_item.is_remote if audit_item is not None else False,
        report_writer=engagement.lead_auditor,
    )


@transaction.atomic
def save_audit_report(
    engagement: AuditEngagement,
    *,
    audit_objectives: str = "",
    audit_client: str = "Internal Compliance Monitoring Programme",
    operational_area: str = "",
    functional_areas: str = "",
    audit_mode: str = AuditType.PLANNED,
    night_shift: bool = False,
    audit_method: str = AuditMethod.SYSTEM,
    is_remote: bool = False,
    remote_methodology_statement: str = "",
    audit_team: str = "",
    report_writer: str = "",
    auditees: str = "",
    audit_criteria: str = "",
    undocumented_practices_found: bool = False,
    undocumented_practices_notes: str = "",
    conclusion_rating: str = "",
    criteria_fulfilment: str = "",
    scope_limitations: str = "",
    diverging_opinions: str = "",
    sampling_disclaimer: str = (
        "Audit conclusions are based on a sample of available objective evidence "
        "rather than 100 per cent inspection."
    ),
) -> AuditReport:
    """Create or update a draft AuditReport for an AuditEngagement."""
    report = AuditReport.objects.filter(engagement=engagement).first()
    if report is not None and report.report_issued_on is not None:
        raise RefusedError("Issued audit reports are immutable and cannot be modified.")
    if audit_mode not in AuditType.values:
        raise RefusedError("Choose a valid audit mode.")
    if audit_method not in AuditMethod.values:
        raise RefusedError("Choose a valid audit method.")
    clean_rating = conclusion_rating.strip()
    if clean_rating and clean_rating not in ConclusionRating.values:
        raise RefusedError("Choose Satisfactory, Needs Improvement, or Unsatisfactory.")

    if report is None:
        report = AuditReport(organisation=engagement.organisation, engagement=engagement)

    report.audit_objectives = audit_objectives.strip()
    report.audit_client = audit_client.strip() or "Internal Compliance Monitoring Programme"
    report.operational_area = operational_area.strip()
    report.functional_areas = functional_areas.strip()
    report.audit_mode = audit_mode
    report.night_shift = night_shift
    report.audit_method = audit_method
    report.is_remote = is_remote
    report.remote_methodology_statement = remote_methodology_statement.strip()
    report.audit_team = audit_team.strip()
    report.report_writer = report_writer.strip()
    report.auditees = auditees.strip()
    report.audit_criteria = audit_criteria.strip()
    report.undocumented_practices_found = undocumented_practices_found
    report.undocumented_practices_notes = undocumented_practices_notes.strip()
    report.conclusion_rating = clean_rating
    report.criteria_fulfilment = criteria_fulfilment.strip()
    report.scope_limitations = scope_limitations.strip()
    report.diverging_opinions = diverging_opinions.strip()
    report.sampling_disclaimer = (
        sampling_disclaimer.strip()
        or "Audit conclusions are based on a sample of available objective evidence "
        "rather than 100 per cent inspection."
    )
    report.save()
    return report


@transaction.atomic
def issue_audit_report(engagement: AuditEngagement, *, issued_on: date) -> AuditReport:
    """Validate, lock an immutable snapshot, and issue the Audit Report."""
    report = AuditReport.objects.filter(engagement=engagement).first()
    if report is None:
        raise RefusedError("Save the audit report before issuing.")
    if report.report_issued_on is not None:
        raise RefusedError("This audit report has already been issued.")

    required_fields: list[tuple[str, str]] = [
        (report.audit_objectives, "Enter the audit objectives."),
        (report.audit_client, "Enter the audit client."),
        (report.operational_area, "Enter the operational area."),
        (report.functional_areas, "Enter the functional areas covered."),
        (report.report_writer, "Enter the report writer."),
        (report.auditees, "Enter the auditees."),
        (report.audit_criteria, "Enter the audit criteria."),
        (report.conclusion_rating, "Select an audit conclusion rating."),
        (report.criteria_fulfilment, "Enter the criteria fulfilment statement."),
    ]
    for value, message in required_fields:
        if not value.strip():
            raise RefusedError(message)

    if report.conclusion_rating not in ConclusionRating.values:
        raise RefusedError("Select a valid audit conclusion rating.")
    if report.is_remote and not report.remote_methodology_statement.strip():
        raise RefusedError(
            "Remote audits require an explicit Remote Audit Methodology Statement (CAP 2375 3.8.1)."
        )
    if report.undocumented_practices_found and not report.undocumented_practices_notes.strip():
        raise RefusedError("Record details of any undocumented practices found (CAP 2375 3.8.1).")

    workpapers = list(
        Workpaper.objects.filter(
            engagement=engagement,
            organisation=engagement.organisation,
            superseded_by__isnull=True,
        ).prefetch_related("evidence")
    )
    findings = engagement_findings(engagement)

    has_level_1 = any(f.level == FindingLevel.LEVEL_1 for f in findings)
    if has_level_1:
        report.am_notified_on = issued_on
        report.caa_notified_on = issued_on
        for finding in findings:
            if finding.level == FindingLevel.LEVEL_1:
                updated_fields: list[str] = []
                if finding.am_notified_on is None:
                    finding.am_notified_on = issued_on
                    updated_fields.append("am_notified_on")
                if finding.caa_notified_on is None:
                    finding.caa_notified_on = issued_on
                    updated_fields.append("caa_notified_on")
                if updated_fields:
                    finding.save(update_fields=updated_fields)

    report.distributed_to_owners_on = issued_on if findings else None

    if findings and all(
        f.status == FindingStatus.CLOSED and f.verified_on is not None for f in findings
    ):
        latest_closure = max(f.verified_on for f in findings if f.verified_on is not None)
        retention_base = max(latest_closure, issued_on)
    else:
        retention_base = issued_on
    report.retention_until = _add_years(retention_base, 2)

    retention_notice = (
        "This Audit Report, together with notifications, checklists, and programme records, "
        "must be retained for at least 2 years from the date of finding closure "
        "(or 2 years from report issue if no findings were raised)."
    )

    workpaper_snapshots = [
        {
            "reference": wp.reference,
            "title": wp.title,
            "procedure": wp.procedure,
            "sample_tested": wp.sample_tested,
            "conclusion": wp.conclusion,
            "prepared_by": wp.prepared_by,
            "prepared_on": wp.prepared_on.isoformat(),
            "evidence": [
                {
                    "reference": art.reference,
                    "title": art.title,
                    "artefact_type": art.artefact_type,
                    "sha256_digest": art.sha256_digest,
                    "collected_by": art.collected_by,
                    "collected_on": art.collected_on.isoformat(),
                }
                for art in wp.evidence.all()
            ],
        }
        for wp in workpapers
    ]

    finding_snapshots = [
        {
            "id": str(f.id),
            "reference": f.reference,
            "title": f.title,
            "regulation": f.regulation,
            "level": f.level,
            "owner": f.owner,
            "due_on": f.due_on.isoformat(),
            "status": f.status,
        }
        for f in findings
    ]

    report.report_issued_on = issued_on
    report.snapshot = {
        "issued_on": issued_on.isoformat(),
        "engagement": {
            "reference": engagement.reference,
            "title": engagement.title,
            "scope": engagement.scope,
            "lead_auditor": engagement.lead_auditor,
            "planned_start": engagement.planned_start.isoformat(),
            "planned_end": engagement.planned_end.isoformat(),
            "actual_start": engagement.actual_start.isoformat()
            if engagement.actual_start
            else None,
            "actual_end": engagement.actual_end.isoformat() if engagement.actual_end else None,
        },
        "section_1_header": {
            "audit_objectives": report.audit_objectives,
            "audit_client": report.audit_client,
            "operational_area": report.operational_area,
            "functional_areas": report.functional_areas,
            "audit_mode": report.audit_mode,
            "night_shift": report.night_shift,
            "audit_method": report.audit_method,
            "is_remote": report.is_remote,
            "remote_methodology_statement": report.remote_methodology_statement,
            "audit_team": report.audit_team,
            "report_writer": report.report_writer,
            "auditees": report.auditees,
            "report_issued_on": issued_on.isoformat(),
        },
        "section_2_criteria_and_evidence": {
            "audit_criteria": report.audit_criteria,
            "undocumented_practices_found": report.undocumented_practices_found,
            "undocumented_practices_notes": report.undocumented_practices_notes,
            "workpapers": workpaper_snapshots,
        },
        "section_3_findings": finding_snapshots,
        "section_4_conclusions": {
            "conclusion_rating": report.conclusion_rating,
            "criteria_fulfilment": report.criteria_fulfilment,
            "scope_limitations": report.scope_limitations,
            "diverging_opinions": report.diverging_opinions,
            "sampling_disclaimer": report.sampling_disclaimer,
        },
        "section_5_issuance": {
            "report_issued_on": issued_on.isoformat(),
            "distributed_to_owners_on": (
                report.distributed_to_owners_on.isoformat()
                if report.distributed_to_owners_on
                else None
            ),
            "am_notified_on": report.am_notified_on.isoformat() if report.am_notified_on else None,
            "caa_notified_on": (
                report.caa_notified_on.isoformat() if report.caa_notified_on else None
            ),
            "retention_until": report.retention_until.isoformat(),
            "retention_notice": retention_notice,
        },
    }
    report.save()

    if engagement.audit_item is not None:
        engagement.audit_item.report_issued_on = issued_on
        engagement.audit_item.save(update_fields=["report_issued_on"])

    if engagement.status in (EngagementStatus.PLANNED, EngagementStatus.FIELDWORK):
        engagement.status = EngagementStatus.REPORTING
        engagement.save(update_fields=["status"])

    return report
