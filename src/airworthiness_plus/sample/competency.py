"""Competency Assessments and the planner's partially completed sample form."""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.training.models import AbilityChange, Assessment, SupportMeasure
from airworthiness_rules.competency import OUTSIDE


def add(organisation: Organisation, administrator: User) -> int:
    """Add each board entry once, retaining subsequent work on the sample forms."""
    with working_for(organisation.id, administrator.id), transaction.atomic():
        Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        people = {person.full_name: person for person in Person.objects.all()}
        planner = "[Planning and Records Name]"
        manager = "[Continuing Airworthiness Manager]"
        maintenance = "[Maintenance Manager]"
        review = "[Review Name]"
        entries = (
            (
                planner,
                manager,
                "Initial Assessment",
                "Planner, Work Packages",
                "2026-11-18",
                "",
                "Not Yet Authorised",
                "",
            ),
            (
                "[Certifying Staff Name]",
                "Chris Moore",
                "Lapse in Recent Experience",
                "Certifying Staff",
                "2026-11-25",
                "",
                "Lapsed",
                "",
            ),
            (
                review,
                manager,
                "Reassessment After Support",
                "Airworthiness Reviews",
                "2026-12-02",
                "",
                "Reviews Under Supervision",
                "",
            ),
            (
                "Ellie Ward",
                "Chris Moore",
                "Periodic",
                "Mechanic",
                "2026-10-09",
                "Competent",
                "Work Under Supervision",
                "6.8",
            ),
            (
                "Lucy Grant",
                manager,
                "Periodic",
                "Airworthiness Reviews",
                "2026-10-04",
                "Competent",
                "Full",
                "7.4",
            ),
            (
                "Sam Patel",
                maintenance,
                "Periodic",
                "Certifying Staff",
                "2026-04-14",
                "Competent",
                "Full",
                "7.9",
            ),
            (
                "Chris Moore",
                maintenance,
                "Periodic",
                "Certifying Staff",
                "2026-03-20",
                "Competent",
                "Full",
                "8.2",
            ),
        )
        count = 0
        for name, by, reason, scope, day, result, effect, average in entries:
            if name not in people or by not in people:
                continue
            record, created = Assessment.objects.get_or_create(
                organisation=organisation,
                person=people[name],
                reason=reason,
                scope=scope,
                scheduled_on=date.fromisoformat(day),
                defaults={
                    "assessor": people[by],
                    "result": result,
                    "effect": effect,
                    "evidence_reference": "[Earlier Assessment Record]" if result else "",
                    "statement": f"Recorded Average {average}, None Below 5" if result else "",
                },
            )
            if not created:
                continue
            count += 1
            if name == planner:
                record.checks = {
                    "job": "Yes",
                    "experience": "Yes",
                    "licence": "Not Applicable",
                    "type": "Not Applicable",
                    "continuation": "Not Applicable",
                    "hf": "Yes",
                    "recency": "Not Applicable",
                    "health": "Yes",
                }
                record.answers = dict(PLANNER_ANSWERS)
                record.activity = "Work Package for the G-ABCD 50-Hour Check"
                record.observed_on = date(2026, 11, 18)
                record.development = "Check Deferral Limits on the Defect Record"
                record.reassess_on = date(2027, 1, 18)
                record.save(
                    update_fields=[
                        "checks",
                        "answers",
                        "activity",
                        "observed_on",
                        "development",
                        "reassess_on",
                    ]
                )
                SupportMeasure.objects.create(
                    organisation=organisation,
                    assessment=record,
                    kind="Working Under Supervision",
                    need="Work Packages Checked Before Issue",
                    progress="Assessment in Progress",
                    due_on=record.reassess_on,
                )
                count += 1
            if name == review:
                for kind, need, progress in (
                    (
                        "Mentoring",
                        "Forecasting Airworthiness Directives and Maintenance Programme Review",
                        "3 of 5 Mentored Reviews",
                    ),
                    ("Formal Training", "Human Factors", "Booked 2 December 2026"),
                ):
                    SupportMeasure.objects.create(
                        organisation=organisation,
                        assessment=record,
                        kind=kind,
                        need=need,
                        progress=progress,
                        due_on=record.scheduled_on,
                    )
                    count += 1
        if review in people:
            _, created = AbilityChange.objects.get_or_create(
                organisation=organisation,
                person=people[review],
                reported_on=date(2026, 7, 22),
                change="Close Work After a Change of Glasses",
                defaults={"next_step": "No Change Needed, Eyesight Test Passed"},
            )
            count += int(created)
        return count


PLANNER_ANSWERS = {
    "reg-A": {"rating": 7, "feedback": ""},
    "reg-B": {"rating": 6, "feedback": ""},
    "reg-C": {"rating": 5, "feedback": ""},
    "reg-D": {"rating": 7, "feedback": ""},
    "reg-E": {"rating": 6, "feedback": ""},
    "reg-F": {"rating": 6, "feedback": ""},
    "reg-G": {"rating": 5, "feedback": ""},
    "reg-H": {"rating": 6, "feedback": ""},
    "man-A1": {"rating": 7, "feedback": ""},
    "man-A2": {"rating": 6, "feedback": ""},
    "man-A3": {"rating": 5, "feedback": ""},
    "caw-A": {"rating": 7, "feedback": ""},
    "caw-B": {"rating": 4, "feedback": ""},
    "caw-C": {"rating": 6, "feedback": ""},
    "caw-D": {"rating": 5, "feedback": ""},
    "caw-F": {"rating": 4, "feedback": ""},
    "caw-G": {"rating": 5, "feedback": ""},
    "caw-I": {"rating": 6, "feedback": ""},
    "caw-J": {"rating": 8, "feedback": ""},
    "tech-D": {"rating": 6, "feedback": ""},
    "tech-H": {"rating": 5, "feedback": ""},
    "tech-O": {"rating": 6, "feedback": ""},
    "att-A": {"rating": 7, "feedback": ""},
    "att-B": {"rating": 6, "feedback": ""},
    "att-C": {"rating": 8, "feedback": ""},
    "att-D": {"rating": 7, "feedback": ""},
    "job": {"rating": 6, "feedback": ""},
    "caw-H": {"rating": OUTSIDE, "feedback": ""},
    "caw-K": {"rating": OUTSIDE, "feedback": ""},
    "tech-J": {"rating": OUTSIDE, "feedback": ""},
    "tech-K": {"rating": OUTSIDE, "feedback": ""},
    "tech-L": {"rating": OUTSIDE, "feedback": ""},
    "att-H": {"rating": OUTSIDE, "feedback": ""},
}
