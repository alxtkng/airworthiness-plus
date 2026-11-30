"""The Documentation sample of design-system/SampleData.md (Phase 6, REQ-540 to REQ-565).

Added once to the primary sample organisation, through the services the
pages use. The part is taken as done where the organisation already holds
a controlled document, so nothing that is there is changed, and a later
start adds nothing (REQ-218). No person is found by name: each owner is the
one person recorded in that management role, and the Administrator's own
person where there is not exactly one.
"""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.documentation import services
from airworthiness_plus.documentation.models import ControlledDocument, Kind, Route
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person, StaffGroup

COMPLIANCE = "Compliance Monitoring Manager"
ACCOUNTABLE = "Accountable Manager"
MAINTENANCE = "Maintenance Manager"

# Title, type, owner's role, revision in force, effective, next review, route, changes.
DOCUMENTS = (
    ("Safety Policy and Objectives", Kind.SAFETY_POLICY, ACCOUNTABLE, "Issue 3",
     date(2026, 6, 1), date(2027, 6, 1), Route.INTERNAL, ""),
    ("Company Forms", Kind.FORMS, COMPLIANCE, "Issue 12",
     date(2026, 10, 30), date(2027, 10, 30), Route.INTERNAL, "Work Package Cover Sheet"),
    ("Human Factors Training Syllabus", Kind.TRAINING, COMPLIANCE, "Issue 2",
     date(2026, 1, 6), date(2027, 1, 6), Route.INTERNAL, ""),
    ("Hangar Rules and Fire Precautions", Kind.LOCAL_PROCEDURE, MAINTENANCE, "Issue 4",
     date(2026, 3, 12), date(2026, 12, 12), Route.INTERNAL, "Fire Extinguisher Locations"),
)  # fmt: skip

EXPOSITION = "Combined Airworthiness Exposition"


def _owner(role: str, administrator: User) -> Person:
    found = list(
        Person.objects.filter(role=role, staff_group=StaffGroup.MANAGEMENT, left_on__isnull=True)[
            :2
        ]
    )
    if len(found) == 1:
        return found[0]
    return Person.objects.get(user=administrator)


def add(organisation: Organisation, administrator: User) -> int:
    """Add the controlled documents and their revisions once. Return how many documents."""
    with working_for(organisation.id, administrator.id), transaction.atomic():
        Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if ControlledDocument.objects.exists():
            return 0
        # The exposition: Revision 6 from 12 March 2026, Revision 7 from 30 October
        # 2026, both under the organisation's own procedure (CAO.A.105(b)), and
        # Revision 8 in draft. The days each was started and sent are the sample's.
        cae = services.add_document(
            organisation,
            title=EXPOSITION,
            kind=Kind.EXPOSITION,
            owner=_owner(COMPLIANCE, administrator),
            revision="Revision 6",
            effective_on=date(2026, 3, 12),
            next_review_on=date(2027, 3, 12),
            route=Route.OWN_PROCEDURE,
            chapters=["C.3"],
            by=administrator,
        )
        first = services.current_revision(cae)
        assert first is not None  # noqa: S101  just made
        services.record_submission(first, date(2026, 3, 20))
        seventh = services.start_revision(
            cae,
            label="Revision 7",
            changes="",
            route=Route.OWN_PROCEDURE,
            started_on=date(2026, 10, 12),
            chapters=["A.10", "A.12"],
        )
        services.put_in_review(seventh)
        services.issue_revision(
            seventh,
            issued_on=date(2026, 10, 30),
            next_review_on=date(2027, 10, 30),
            by=administrator,
        )
        services.record_submission(seventh, date(2026, 11, 6))
        services.start_revision(
            cae,
            label="Revision 8",
            changes="",
            route=Route.OWN_PROCEDURE,
            started_on=date(2026, 11, 16),
            chapters=["A.4"],
        )
        added = {EXPOSITION: cae}
        for title, kind, role, revision, effective, review, route, changes in DOCUMENTS:
            added[title] = services.add_document(
                organisation,
                title=title,
                kind=kind,
                owner=_owner(role, administrator),
                revision=revision,
                effective_on=effective,
                next_review_on=review,
                route=route,
                changes=changes,
                by=administrator,
            )
        # Company Forms Issue 13, in review: the Receiving Inspection Record.
        thirteenth = services.start_revision(
            added["Company Forms"],
            label="Issue 13",
            changes="Receiving Inspection Record",
            route=Route.INTERNAL,
            started_on=date(2026, 11, 10),
        )
        services.put_in_review(thirteenth)
        return len(added)
