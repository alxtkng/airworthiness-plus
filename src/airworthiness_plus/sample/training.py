"""The Recurrent Training board's sample, for the first sample organisation (REQ-589).

From design-system/SampleData.md, Recurrent Training, with the corrections
of 29 November 2026: Chris Moore's Fuel Tank Safety follows his other
training, 14 August 2025, as the Authorisations board's recurrent training
due date of 14 August 2027 needs; the planner's Human Factors course is
booked for 14 January 2027, inside the 6 months from joining on
1 September 2026.

It is added once. A training record other than Sam Patel's Human Factors,
which the people of the sample already carry, or any booking or exemption,
means it has been added, and nothing more is added. Bookings are written
as recorded on the sample day, so a start after their dates still adds them.
"""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.training import services
from airworthiness_plus.training.models import (
    Subject,
    TrainingBooking,
    TrainingExemption,
    TrainingRecord,
)

EVIDENCE = "[Training Certificate]"
PROVIDER = "[Training Provider]"
HF, EWIS, FTS, CT = (
    Subject.HUMAN_FACTORS,
    Subject.EWIS,
    Subject.FUEL_TANK_SAFETY,
    Subject.CONTINUATION,
)
R = "Recurrent"

# Name, subject, stage, completed on.
RECORDS: tuple[tuple[str, str, str, date], ...] = (
    ("Sam Patel", HF, R, date(2024, 12, 6)),
    ("Sam Patel", EWIS, R, date(2025, 5, 22)),
    ("Sam Patel", FTS, R, date(2025, 5, 22)),
    ("Sam Patel", CT, R, date(2024, 12, 6)),
    ("[Review Name]", HF, R, date(2024, 10, 30)),
    ("Chris Moore", HF, R, date(2025, 8, 14)),
    ("Chris Moore", EWIS, R, date(2025, 8, 14)),
    ("Chris Moore", FTS, R, date(2025, 8, 14)),
    ("Chris Moore", CT, R, date(2025, 8, 14)),
    ("Ellie Ward", HF, "Initial", date(2025, 2, 14)),
    ("Ellie Ward", EWIS, "Initial", date(2025, 3, 3)),
    ("Ellie Ward", FTS, "Phase 1", date(2025, 3, 3)),
    ("Ellie Ward", FTS, "Phase 2", date(2025, 11, 10)),
    ("Lucy Grant", HF, R, date(2025, 6, 9)),
    ("[Certifying Staff Name]", HF, R, date(2025, 5, 2)),
    ("[Certifying Staff Name]", EWIS, R, date(2025, 5, 2)),
    ("[Certifying Staff Name]", CT, R, date(2025, 5, 2)),
)
EXEMPTIONS = (
    ("[Certifying Staff Name]", FTS, "ELA1 Aeroplanes, Wooden Structure"),
    ("[Planning and Records Name]", EWIS, "Planning and Records, No Maintenance"),
    ("[Planning and Records Name]", FTS, "Planning and Records, No Maintenance"),
)
BOOKINGS = (
    ("Sam Patel", (HF, CT), date(2026, 12, 1)),
    ("[Review Name]", (HF,), date(2026, 12, 2)),
    ("[Planning and Records Name]", (HF,), date(2027, 1, 14)),
)
RECORDED_ON = date(2026, 11, 18)


def add(organisation: Organisation, administrator: User) -> int:
    """Add the board's training once; return how many records were added."""
    with working_for(organisation.id, administrator.id), transaction.atomic():
        Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if (
            TrainingBooking.objects.exists()
            or TrainingExemption.objects.exists()
            or TrainingRecord.objects.exclude(person__full_name="Sam Patel", subject=HF).exists()
        ):
            return 0
        people = {person.full_name: person for person in Person.objects.all()}
        count = 0
        for name, subject, stage, completed_on in RECORDS:
            person = people.get(name)
            if (
                person is None
                or TrainingRecord.objects.filter(
                    person=person, subject=subject, stage=stage, completed_on=completed_on
                ).exists()
            ):
                continue
            services.record_training(
                person,
                subject=subject,
                stage=stage,
                completed_on=completed_on,
                evidence_reference=EVIDENCE,
                delivered_by=PROVIDER,
            )
            count += 1
        for name, subject, reason in EXEMPTIONS:
            if name in people:
                TrainingExemption.objects.create(
                    organisation=organisation,
                    person=people[name],
                    subject=subject,
                    reason=reason,
                    recorded_on=RECORDED_ON,
                )
                count += 1
        for name, subjects, booked_for in BOOKINGS:
            if name in people:
                TrainingBooking.objects.create(
                    organisation=organisation,
                    person=people[name],
                    subjects=list(subjects),
                    booked_for=booked_for,
                    delivered_by=PROVIDER,
                )
                count += 1
        return count
