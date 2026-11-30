"""Record changes under CAO.A.105, CAMO.A.130 and 145.A.85."""

from datetime import date, timedelta
from typing import Any

from airworthiness_plus.organisations.models import ApprovalType, ChangeCategory, OrganisationChange

CAO_NOTIFICATION_DAYS = 15


def notification_deadline(
    approval: str, made_on: date | None, procedure_due_on: date | None
) -> date | None:
    if approval == ApprovalType.PART_CAO:
        return made_on + timedelta(days=CAO_NOTIFICATION_DAYS) if made_on else None
    return procedure_due_on


def validate_change(change: OrganisationChange, today: date) -> None:
    kind, category = change.approval.approval, change.category
    grounds: dict[str, set[str]] = {
        ChangeCategory.AIRCRAFT: {ApprovalType.PART_CAO},
        ChangeCategory.TURBINE: {ApprovalType.PART_CAO},
        ChangeCategory.LOCATION: {ApprovalType.PART_145},
        ChangeCategory.REPORTING: {ApprovalType.PART_CAMO, ApprovalType.PART_145},
        ChangeCategory.OTHER_PRIOR: {ApprovalType.PART_CAMO, ApprovalType.PART_145},
    }
    if category in grounds and kind not in grounds[category]:
        raise ValueError("Choose a Change Category for This Approval")
    if any(
        day and day > today
        for day in (change.applied_on, change.approved_on, change.made_on, change.notified_on)
    ):
        raise ValueError("An Event Already Recorded Cannot Be in the Future")
    if category == ChangeCategory.OWN:
        if change.applied_on or change.approved_on or change.approval_reference:
            raise ValueError("Record Submission Under the Approved Procedure")
        if kind == ApprovalType.PART_CAO:
            if change.procedure_due_on:
                raise ValueError("The Part-CAO Submission Deadline Is Calculated From the Change")
            if change.notified_on and (not change.made_on or change.notified_on < change.made_on):
                raise ValueError("Record the Change Before Its Part-CAO Submission")
        if bool(change.notified_on) != bool(change.notification_reference):
            raise ValueError("Give Both the Submission Date and the Evidence Reference")
    else:
        if change.notified_on or change.notification_reference or change.procedure_due_on:
            raise ValueError("Record the Application and Formal Approval for This Route")
        if bool(change.approved_on) != bool(change.approval_reference):
            raise ValueError("Give Both the Formal Approval Date and Reference")
        if change.approved_on and (not change.applied_on or change.approved_on < change.applied_on):
            raise ValueError("Formal Approval Follows the Application")
        if change.made_on and (not change.approved_on or change.made_on < change.approved_on):
            raise ValueError("Record Formal Approval Before Implementation")


def add_evidence(change: OrganisationChange, evidence: dict[str, Any], today: date) -> list[str]:
    fields = []
    for key, value in evidence.items():
        if not value or value == getattr(change, key):
            continue
        if getattr(change, key):
            raise ValueError("Evidence Already Recorded Is Preserved")
        setattr(change, key, value)
        fields.append(key)
    validate_change(change, today)
    return fields


def status(change: OrganisationChange, today: date) -> tuple[str, date | None]:
    if change.category != ChangeCategory.OWN:
        if change.made_on:
            return "Implemented", change.made_on
        if change.approved_on:
            return "Formal Approval Received", change.approved_on
        if change.applied_on:
            return "With the Civil Aviation Authority", change.applied_on
        return "Application Pending", None
    due = notification_deadline(change.approval.approval, change.made_on, change.procedure_due_on)
    if change.notified_on:
        late = due is not None and change.notified_on > due
        return ("Submitted Late" if late else "Submitted"), change.notified_on
    if due:
        return ("Submission Overdue" if today > due else "Submit By"), due
    return ("See Approved Procedure" if change.made_on else "Planned"), None
