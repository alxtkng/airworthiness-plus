"""The three authority audits of the sample Oversight board."""

from datetime import date

from airworthiness_plus.accounts.models import User
from airworthiness_plus.management_system.findings import Level
from airworthiness_plus.organisations.models import Approval
from airworthiness_plus.oversight import services
from airworthiness_plus.oversight.models import AuthorityAudit, AuthorityFinding
from airworthiness_plus.people.models import Person


def add(approval: Approval, administrator: User) -> None:
    """Called with the sample organisation locked and its record context active."""
    if AuthorityAudit.objects.filter(approval=approval).exists():
        return
    verifier = administrator.person
    owner = (
        Person.objects.filter(organisation_id=approval.organisation_id)
        .exclude(pk=verifier.pk)
        .order_by("id")
        .first()
    )
    if owner is None:
        return
    meeting = "Organisation Audit and Accountable Manager Meeting"
    held = date(2025, 3, 14)
    closed = date(2025, 6, 9)
    today = date(2026, 11, 18)
    audit = AuthorityAudit.objects.create(
        organisation_id=approval.organisation_id,
        approval=approval,
        title=meeting,
        audited_on=held,
        report_reference="[Sample Authority Audit Report]",
    )
    for index, title in enumerate(("Sample Record Incomplete", "Sample Check Overdue"), start=1):
        finding = AuthorityFinding(
            organisation_id=approval.organisation_id,
            audit=audit,
            reference=f"EX-{index}",
            title=title,
            level=Level.LEVEL_2,
            owner=owner,
            raised_on=held,
            due_on=date(2025, 6, 14),
        )
        services.raise_finding(finding, today)
        services.respond(
            finding,
            {
                "root_cause": "[Sample Root Cause]",
                "correction": "[Sample Correction]",
                "corrective_action_plan": "[Sample Corrective Action Plan]",
                "plan_accepted_on": date(2025, 3, 21),
                "submitted_on": date(2025, 6, 6),
                "verified_on": closed,
                "verified_by": verifier,
                "closure_reference": "[Sample Authority Closure]",
            },
            today,
        )
        finding.save()
    audit.closed_on = closed
    services.record_audit(audit, today)
    audit.save(update_fields=["closed_on"])
    product_day = date(2025, 10, 2)
    AuthorityAudit.objects.create(
        organisation_id=approval.organisation_id,
        approval=approval,
        title="Product Audit, G-CDEF Airworthiness Review",
        audited_on=product_day,
        report_reference="[Sample Product Audit Report]",
        closed_on=product_day,
    )
    AuthorityAudit.objects.create(
        organisation_id=approval.organisation_id,
        approval=approval,
        title=meeting,
        planned_month=date(2027, 3, 1),
    )
