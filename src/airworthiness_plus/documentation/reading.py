"""Issue notices, snapshot reading assignments and record a person's own acknowledgement."""

from collections.abc import Iterable
from datetime import date

from django.db import transaction
from django.db.models.functions import Now

from airworthiness_plus.accounts.models import User
from airworthiness_plus.documentation import services
from airworthiness_plus.documentation.models import (
    Audience,
    ControlledDocument,
    DocumentRevision,
    Kind,
    Notice,
    NoticeKind,
    Reading,
    ReadingRecipient,
    Stage,
)
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person


@transaction.atomic
def issue_notice(
    organisation: Organisation,
    *,
    kind: str,
    subject: str,
    body: str,
    issued_on: date,
    unverified_attribution: str = "",
) -> Notice:
    if kind not in NoticeKind.values or not subject.strip() or not body.strip():
        raise services.RefusedError("Give the Notice Type, Subject and Text")
    if issued_on > services.today():
        raise services.RefusedError("A Notice Cannot Be Issued in the Future")
    Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
    sequence = (
        Notice.objects.filter(organisation=organisation, issued_on__year=issued_on.year).count() + 1
    )
    return Notice.objects.create(
        organisation=organisation,
        reference=f"N-{issued_on.year}-{sequence:03d}",
        kind=kind,
        subject=subject.strip(),
        body=body.strip(),
        unverified_attribution=unverified_attribution,
        issued_on=issued_on,
    )


@transaction.atomic
def assign(
    organisation: Organisation,
    *,
    revision: DocumentRevision | None,
    notice: Notice | None,
    audience: str,
    people: Iterable[Person],
    part: str,
    due_on: date | None,
) -> Reading:
    if (revision is None) == (notice is None):
        raise services.RefusedError("Choose One Issued Revision or One Notice")
    if revision and (revision.organisation_id != organisation.id or revision.stage != Stage.ISSUED):
        raise services.RefusedError("Choose an Issued Revision of This Organisation")
    if notice and notice.organisation_id != organisation.id:
        raise services.RefusedError("Choose a Notice of This Organisation")
    is_exposition = revision is not None and revision.document.kind == Kind.EXPOSITION
    if part and (not is_exposition or part not in ("A", "B", "C", "D", "E")):
        raise services.RefusedError("Choose a Part of the Exposition")
    if audience not in Audience.values or (audience == Audience.STARTER) != (due_on is None):
        raise services.RefusedError("Give the Due Date for Assigned Reading")
    if audience == Audience.STARTER and (not is_exposition or part):
        raise services.RefusedError("A New Starter Reads the Full Exposition")
    if is_exposition and not part and audience == Audience.SELECTED:
        raise services.RefusedError("Assign the Full Exposition to All Staff or a New Starter")
    eligible = Person.objects.filter(organisation=organisation, left_on__isnull=True)
    chosen = {person.pk for person in people}
    recipients = list(eligible if audience == Audience.ALL else eligible.filter(pk__in=chosen))
    if (
        not recipients
        or (audience != Audience.ALL and len(recipients) != len(chosen))
        or (audience == Audience.STARTER and len(recipients) != 1)
    ):
        raise services.RefusedError("Choose Current Staff of This Organisation")
    reading = Reading.objects.create(
        organisation=organisation,
        revision=revision,
        notice=notice,
        part=part,
        audience=audience,
        due_on=due_on,
    )
    ReadingRecipient.objects.bulk_create(
        [
            ReadingRecipient(organisation=organisation, reading=reading, person=person)
            for person in recipients
        ]
    )
    return reading


def assign_starter(person: Person) -> None:
    if person.left_on is not None:
        return
    document = ControlledDocument.objects.filter(
        organisation_id=person.organisation_id, kind=Kind.EXPOSITION
    ).first()
    if document:
        revision = services.current_revision(document)
        if revision:
            assign(
                person.organisation,
                revision=revision,
                notice=None,
                audience=Audience.STARTER,
                people=[person],
                part="",
                due_on=None,
            )


@transaction.atomic
def acknowledge(receipt: ReadingRecipient, user: User) -> None:
    # The conditional update serialises repeat clicks; the database also checks the sign-in.
    ReadingRecipient.objects.filter(
        pk=receipt.pk,
        person__user=user,
        person__left_on__isnull=True,
        acknowledged_at__isnull=True,
        previous_evidence="",
    ).update(acknowledged_by=user, acknowledged_at=Now())
