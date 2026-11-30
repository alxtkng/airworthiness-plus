"""Three fictitious occurrences from the Occurrence Reports board."""

from datetime import date, datetime

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.history.session import working_for
from airworthiness_plus.management_system import occurrences
from airworthiness_plus.management_system.models import Recipient
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample.models import Added, Part


def top_up(organisation: Organisation, by: User) -> None:
    with working_for(organisation.pk, by.pk):
        Organisation.objects.select_for_update().get(pk=organisation.pk)
        if Added.objects.filter(part=Part.OCCURRENCES).exists():
            return
        cases = [
            (
                "G-BXYZ",
                "Fuel Contamination Found on the Water Drain Check",
                "2026-06-03T09:40",
                "2026-06-04T11:15",
                "2026-07-01",
                "Check Fuel Drains Before Use",
            ),
            (
                "G-DGHI",
                "Stabilator Trim Cable Frayed at the Pulley",
                "2026-11-14T10:30",
                "2026-11-15T09:00",
                "",
                "",
            ),
            (
                "G-FMNO",
                "Suspected Unapproved Part in Owner-Supplied Alternator",
                "2026-11-06T15:20",
                "2026-11-07T10:05",
                "2026-11-18",
                "Quarantined the Item",
            ),
        ]
        for registration, description, identified, sent, followed, action in cases:
            report = occurrences.record(
                organisation,
                description=description,
                aircraft=Aircraft.objects.get(registration=registration),
                identified_at=datetime.fromisoformat(identified).replace(tzinfo=occurrences.UK),
                identified_by=Person.objects.get(user=by),
            )
            recipients = [Recipient.AUTHORITY, Recipient.OWNER]
            if registration == "G-DGHI":
                recipients.append(Recipient.DESIGN)
            for recipient in recipients:
                occurrences.record_sending(
                    report,
                    recipient=recipient,
                    sent_at=datetime.fromisoformat(sent).replace(tzinfo=occurrences.UK),
                    reference=f"Sample {report.reference}",
                )
            if followed:
                occurrences.follow_up(
                    report,
                    followed_on=date.fromisoformat(followed),
                    preventive_action=action,
                    no_follow_up_reason="",
                )
        Added.objects.create(organisation=organisation, part=Part.OCCURRENCES)
