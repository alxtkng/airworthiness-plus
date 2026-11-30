"""The organisation records what the authority actually authorised."""

from datetime import date
from typing import Any

from airworthiness_plus.management_system.findings import Level, check_verification
from airworthiness_plus.oversight.models import AuthorityAudit, AuthorityFinding
from airworthiness_rules.dates import add_months

INITIAL_FINDING_MONTHS = 3


def initial_period(raised: date, due: date) -> bool:
    return raised <= due <= add_months(raised, INITIAL_FINDING_MONTHS)


def record_audit(audit: AuthorityAudit, today: date) -> None:
    if not audit.planned_month and not audit.audited_on:
        raise ValueError("Give the Planned Month or the Audit Date")
    if bool(audit.audited_on) != bool(audit.report_reference):
        raise ValueError("Give Both the Audit Date and the Report Reference")
    if audit.audited_on and audit.audited_on > today:
        raise ValueError("The Audit Date Cannot Be in the Future")
    if audit.closed_on:
        if not audit.audited_on or not audit.audited_on <= audit.closed_on <= today:
            raise ValueError("Closure Must Be Between the Audit Date and Today")
        if audit.findings.filter(verified_on=None).exists():
            raise ValueError("The Audit Has Open Findings")
        if audit.findings.filter(verified_on__gt=audit.closed_on).exists():
            raise ValueError("The Audit Must Close After Its Findings")


def raise_finding(finding: AuthorityFinding, today: date) -> None:
    if not finding.audit.audited_on or finding.audit.closed_on:
        raise ValueError("Select an Audit Already Held and Still Open")
    if not finding.audit.audited_on <= finding.raised_on <= today:
        raise ValueError("The Written Communication Must Be Between the Audit Date and Today")
    if finding.level == Level.LEVEL_2 and (
        not finding.due_on or not initial_period(finding.raised_on, finding.due_on)
    ):
        raise ValueError("The Initial Level 2 Deadline Must Be Within Three Calendar Months")
    if finding.due_on and finding.due_on < finding.raised_on:
        raise ValueError("The Deadline Cannot Precede the Finding")


def append_facts(record: AuthorityAudit | AuthorityFinding, values: dict[str, Any]) -> None:
    for field, value in values.items():
        if value is None or value == "" or value == getattr(record, field):
            continue
        if getattr(record, field):
            raise ValueError("Evidence Already Recorded Is Preserved")
        setattr(record, field, value)


def respond(finding: AuthorityFinding, values: dict[str, Any], today: date) -> None:
    if finding.verified_on:
        raise ValueError("The Authority Finding Is Closed")
    extension = {
        key: values.pop(key, None)
        for key in ("extension_agreed_on", "extension_due_on", "extension_reference")
    }
    verified_on = values.pop("verified_on", None)
    verified_by = values.pop("verified_by", None)
    closure = values.pop("closure_reference", "")
    append_facts(finding, values)
    if finding.plan_accepted_on and not finding.corrective_action_plan:
        raise ValueError("Record the Plan Accepted by the Authority")
    if finding.submitted_on and not all(
        (finding.root_cause, finding.correction, finding.corrective_action_plan)
    ):
        raise ValueError("Record Root Cause, Correction and Corrective Action Before Submission")
    for day in (finding.plan_accepted_on, finding.submitted_on):
        if day and not finding.raised_on <= day <= today:
            raise ValueError("The Evidence Date Must Be Between Notification and Today")
    if any(extension.values()):
        agreed, due, reference = extension.values()
        previous_due = finding.extension_due_on or finding.due_on
        if not (
            finding.level == Level.LEVEL_2
            and all((agreed, due, reference, previous_due, finding.plan_accepted_on))
        ):
            raise ValueError("Record the Agreed Plan, Extension Dates and Authority Reference")
        if not finding.plan_accepted_on <= agreed <= today or due <= previous_due or due < agreed:
            raise ValueError("The Agreed Extension Must Extend the Recorded Deadline")
        if finding.extension_agreed_on and agreed < finding.extension_agreed_on:
            raise ValueError("The Extension Cannot Precede the Last Agreement")
        finding.extension_agreed_on, finding.extension_due_on, finding.extension_reference = (
            agreed,
            due,
            reference,
        )
    if verified_on or verified_by or closure:
        if not (verified_on and verified_by and closure and finding.submitted_on):
            raise ValueError("Record Submission, Verification and the Authority Closure Reference")
        if not finding.submitted_on <= verified_on <= today:
            raise ValueError("Verification Must Be Between Submission and Today")
        check_verification(finding, by=verified_by, on=verified_on)
        finding.verified_on, finding.verified_by, finding.closure_reference = (
            verified_on,
            verified_by,
            closure,
        )
