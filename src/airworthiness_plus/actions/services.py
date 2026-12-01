"""Open Actions aggregation from Hazards and Compliance Findings (REQ-430, REQ-431)."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from airworthiness_plus.compliance.models import CAPAItem, CAPAStatus, Finding, FindingStatus
from airworthiness_plus.hazards.models import Hazard, HazardStatus
from airworthiness_plus.organisations.models import Organisation
from airworthiness_rules.dates import uk_today, utc_now

SOON_DAYS = 30


def today() -> date:
    """Return today's date in the United Kingdom; monkeypatched in tests."""
    return uk_today(utc_now())


@dataclass(frozen=True)
class ActionItem:
    """One open corrective or mitigation action from a Hazard, Finding, or CAPA item."""

    kind: str  # "hazard", "finding", or "capa"
    record_id: UUID
    action: str
    about: str
    source_label: str
    owner: str
    due_on: date
    days_remaining: int
    status_text: str
    awaiting_verification: bool


def _status_text(*, days_remaining: int, awaiting_verification: bool) -> str:
    if awaiting_verification:
        return "Awaiting Verification"
    if days_remaining < 0:
        return "Overdue"
    if days_remaining <= SOON_DAYS:
        return f"Due in {days_remaining} Days"
    return "On Track"


def open_actions(organisation: Organisation, *, show: str = "all") -> list[ActionItem]:
    """Return open actions from Hazards and Compliance Findings sorted by due date."""
    as_of = today()
    items: list[ActionItem] = []

    for hazard in Hazard.objects.filter(organisation=organisation).exclude(
        status=HazardStatus.CLOSED
    ):
        if not hazard.further_mitigation or hazard.action_due_on is None:
            continue
        days = (hazard.action_due_on - as_of).days
        items.append(
            ActionItem(
                kind="hazard",
                record_id=hazard.id,
                action=hazard.further_mitigation,
                about=hazard.title,
                source_label=f"Hazard {hazard.reference}",
                owner=hazard.owner,
                due_on=hazard.action_due_on,
                days_remaining=days,
                status_text=_status_text(days_remaining=days, awaiting_verification=False),
                awaiting_verification=False,
            )
        )

    for finding in Finding.objects.filter(organisation=organisation).exclude(
        status=FindingStatus.CLOSED
    ):
        action_text = finding.corrective_action_plan or finding.title
        days = (finding.due_on - as_of).days
        awaiting = finding.status == FindingStatus.AWAITING_VERIFICATION
        items.append(
            ActionItem(
                kind="finding",
                record_id=finding.id,
                action=action_text,
                about=finding.title,
                source_label=f"Finding {finding.reference}",
                owner=finding.owner,
                due_on=finding.due_on,
                days_remaining=days,
                status_text=_status_text(days_remaining=days, awaiting_verification=awaiting),
                awaiting_verification=awaiting,
            )
        )

    for capa in (
        CAPAItem.objects.filter(organisation=organisation, superseded_by__isnull=True)
        .exclude(status=CAPAStatus.CLOSED)
        .select_related("finding", "hazard")
    ):
        days = (capa.due_on - as_of).days
        awaiting = capa.status == CAPAStatus.AWAITING_VERIFICATION
        if capa.finding is not None:
            about_text = capa.finding.title
        elif capa.hazard is not None:
            about_text = capa.hazard.title
        else:
            about_text = f"{capa.action_type} Action"
        items.append(
            ActionItem(
                kind="capa",
                record_id=capa.id,
                action=capa.description,
                about=about_text,
                source_label=f"CAPA {capa.reference}",
                owner=capa.owner,
                due_on=capa.due_on,
                days_remaining=days,
                status_text=_status_text(days_remaining=days, awaiting_verification=awaiting),
                awaiting_verification=awaiting,
            )
        )

    items.sort(key=lambda item: (item.days_remaining, item.source_label))
    if show == "soon":
        return [item for item in items if item.days_remaining <= SOON_DAYS]
    if show in ("hazard", "finding", "capa"):
        return [item for item in items if item.kind == show]
    return items
