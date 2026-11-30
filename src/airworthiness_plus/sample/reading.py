"""The earlier notice distributions and acknowledgements recorded on the sample boards."""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.documentation import reading
from airworthiness_plus.documentation.models import (
    Audience,
    DocumentRevision,
    Kind,
    Notice,
    NoticeKind,
    Reading,
    ReadingRecipient,
    Stage,
)
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person, StaffGroup

NOTICES = (
    (NoticeKind.SAFETY, "Fuel Drain Checks, G-BXYZ", date(2026, 3, 3)),
    (NoticeKind.QUALITY, "Engine Oil Batch Rejected, [Oil Supplier] Suspended", date(2026, 10, 29)),
    (NoticeKind.QUALITY, "Suspected Unapproved Parts, From OR-2026-003 G-FMNO", date(2026, 11, 8)),
    (NoticeKind.SAFETY, "Trim Cable Inspection, From OR-2026-002 G-DGHI", date(2026, 11, 18)),
)


def _snapshot(
    organisation: Organisation,
    source: Notice | DocumentRevision,
    staff: list[Person],
    outstanding: set[str],
    due: date,
    audience: Audience,
) -> None:
    assignment = Reading.objects.create(
        organisation=organisation,
        revision=source if isinstance(source, DocumentRevision) else None,
        notice=source if isinstance(source, Notice) else None,
        due_on=due,
        audience=audience,
    )
    ReadingRecipient.objects.bulk_create(
        [
            ReadingRecipient(
                organisation=organisation,
                reading=assignment,
                person=person,
                previous_evidence=""
                if person.full_name in outstanding
                else "Sample Required Reading Register",
            )
            for person in staff
        ]
    )


def add(organisation: Organisation, administrator: User) -> int:
    """Import only the recognisable synthetic roster, leaving an altered roster alone."""
    with working_for(organisation.id, administrator.id), transaction.atomic():
        Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if Notice.objects.exists() or Reading.objects.exists():
            return 0
        staff = list(
            Person.objects.filter(left_on__isnull=True).exclude(
                role__in=["", "Planning and Records"]
            )
        )
        contract = [
            p for p in staff if p.full_name == "[Contract Engineer]" and p.licence == "Part-66 B1.2"
        ]
        certifying = [
            p
            for p in staff
            if p.staff_group == StaffGroup.CERTIFYING or p.role == "Mechanic, Trainee"
        ]
        late = {p.full_name for p in staff if p.licence == "Part-66 L2"}
        outstanding = {
            "Sam Patel",
            "[Contract Engineer]",
            "[Independent Auditor]",
            "[Certifying Staff Name]",
            "[Review Name]",
        }
        exposition = DocumentRevision.objects.filter(
            document__kind=Kind.EXPOSITION, label="Revision 7", stage=Stage.ISSUED
        ).first()
        forms = DocumentRevision.objects.filter(
            document__kind=Kind.FORMS, label="Issue 12", stage=Stage.ISSUED
        ).first()
        if (
            len(staff) != 12
            or len({p.full_name for p in staff}) != 12
            or len(certifying) != 5
            or len(contract) != 1
            or len(late) != 1
            or not outstanding <= {p.full_name for p in staff}
            or exposition is None
            or forms is None
        ):
            return 0
        notices = [
            reading.issue_notice(
                organisation,
                kind=kind,
                subject=subject,
                body="Sample notice. The retained register gives the subject and date of issue.",
                issued_on=issued,
                unverified_attribution=(
                    "The Notices board names OR-2026-001 as the source. The notice was issued "
                    "on 3 March 2026 and the occurrence was identified on 3 June 2026. "
                    "The source of this notice could not be verified."
                    if issued == date(2026, 3, 3)
                    else ""
                ),
            )
            for kind, subject, issued in NOTICES
        ]
        for source in (notices[0], notices[2]):
            _snapshot(organisation, source, staff, set(), source.issued_on, Audience.ALL)
        _snapshot(
            organisation, notices[1], certifying, set(), notices[1].issued_on, Audience.SELECTED
        )
        _snapshot(organisation, forms, certifying, set(), date(2026, 11, 13), Audience.SELECTED)
        _snapshot(organisation, notices[3], staff, outstanding, date(2026, 11, 25), Audience.ALL)
        _snapshot(organisation, exposition, staff, late, date(2026, 11, 13), Audience.ALL)
        reading.assign(
            organisation,
            revision=exposition,
            notice=None,
            audience=Audience.STARTER,
            people=contract,
            part="",
            due_on=None,
        )
        return len(notices)
