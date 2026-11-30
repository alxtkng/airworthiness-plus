"""External reporting clock: elapsed hours and United Kingdom calendar days (REQ-503, REQ-504)."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.db import transaction

from airworthiness_plus.management_system.models import Occurrence, OccurrenceSending, Recipient
from airworthiness_plus.management_system.services import next_reference
from airworthiness_plus.organisations.models import Organisation

REPORTING_HOURS = 72
FOLLOW_UP_DAYS = 30

UK = ZoneInfo("Europe/London")


def deadline(identified_at: datetime) -> datetime:
    """ML.A.202(d). The 72 hours continue through either clock change."""
    return identified_at.astimezone(UTC) + timedelta(hours=REPORTING_HOURS)


def follow_up_due(notified_at: datetime) -> date:
    return notified_at.astimezone(UK).date() + timedelta(days=FOLLOW_UP_DAYS)


def first_authority_sending(report: Occurrence) -> OccurrenceSending | None:
    return next((s for s in report.sendings.all() if s.recipient == Recipient.AUTHORITY), None)


def sending_status(report: Occurrence, now: datetime) -> str:
    sent = first_authority_sending(report)
    due = deadline(report.identified_at)
    if sent is None:
        return "Past 72 Hours" if now.astimezone(UTC) > due else "To Send"
    return "Sent Late" if sent.sent_at.astimezone(UTC) > due else "Sent"


def follow_up_status(report: Occurrence, on: date) -> str:
    if report.followed_on or report.no_follow_up_reason:
        return "Closed"
    return (
        "Follow-Up Overdue"
        if on > follow_up_due(report.reporter_notified_at or report.identified_at)
        else "Follow-Up Due"
    )


@transaction.atomic
def record(organisation: Organisation, **fields: Any) -> Occurrence:
    Organisation.objects.select_for_update().get(pk=organisation.pk)
    identified: datetime = fields["identified_at"]
    prefix = f"OR-{identified.astimezone(UK).year}-"
    return Occurrence.objects.create(
        organisation=organisation,
        reference=next_reference(Occurrence, organisation, prefix, 3),
        **fields,
    )


@transaction.atomic
def record_sending(
    report: Occurrence,
    *,
    recipient: str,
    sent_at: datetime,
    reference: str,
    exceptional_circumstances: str = "",
) -> None:
    report = Occurrence.objects.select_for_update().get(pk=report.pk)
    if sent_at.astimezone(UTC) < report.identified_at.astimezone(UTC):
        raise ValueError("A Sending Cannot Precede Identification")
    if exceptional_circumstances:
        report.exceptional_circumstances = exceptional_circumstances
        report.save(update_fields=["exceptional_circumstances"])
    OccurrenceSending.objects.get_or_create(
        organisation=report.organisation,
        occurrence=report,
        recipient=recipient,
        sent_at=sent_at,
        reference=reference,
    )


@transaction.atomic
def follow_up(
    report: Occurrence,
    *,
    followed_on: date | None,
    preventive_action: str,
    no_follow_up_reason: str,
) -> None:
    report = Occurrence.objects.select_for_update().get(pk=report.pk)
    if report.followed_on or report.no_follow_up_reason:
        raise ValueError("The Follow-Up Is Already Closed")
    sending = first_authority_sending(report)
    if sending is None:
        raise ValueError("Record the Sending to the Civil Aviation Authority First")
    if no_follow_up_reason:
        if followed_on or preventive_action:
            raise ValueError("Choose a Follow-Up or Record Why None Is Needed")
    elif not followed_on or not preventive_action:
        raise ValueError("Give the Follow-Up Date and Preventive Action")
    elif followed_on < sending.sent_at.astimezone(UK).date():
        raise ValueError("The Follow-Up Cannot Precede the Initial Sending")
    report.followed_on = followed_on
    report.preventive_action = preventive_action
    report.no_follow_up_reason = no_follow_up_reason
    report.save(update_fields=["followed_on", "preventive_action", "no_follow_up_reason"])
