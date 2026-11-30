"""Signed-in test-site lookup and the organisation's own outgoing correspondence."""

from datetime import date
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.http import Http404, HttpRequest
from django.http.request import split_domain_port

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial import directory
from airworthiness_plus.commercial.models import DirectoryEnquiry
from airworthiness_plus.commercial.services import RefusedError
from airworthiness_plus.organisations.models import Organisation


def available(request: HttpRequest) -> bool:
    domain, _ = split_domain_port(request.get_host())
    return bool(settings.MARKETPLACE_TEST_SITE and domain in {"localhost", "127.0.0.1", "[::1]"})


def local_only(request: HttpRequest) -> None:
    if not available(request):
        raise Http404


def find(key: str) -> directory.Entity:
    for entity in directory.catalogue()["entities"]:
        if entity["key"] == key:
            return entity
    raise Http404


@transaction.atomic
def prepare(
    organisation: Organisation,
    entity: directory.Entity,
    *,
    subject: str,
    message: str,
    aircraft: Aircraft | None,
    submission: UUID,
) -> DirectoryEnquiry:
    Organisation.objects.select_for_update().only("id").get(pk=organisation.pk)
    if aircraft and aircraft.organisation_id != organisation.pk:
        raise RefusedError("Choose an Aircraft of This Organisation")
    enquiry, created = DirectoryEnquiry.objects.get_or_create(
        organisation=organisation,
        submission=submission,
        defaults={
            "entity_key": UUID(entity["key"]),
            "recipient": entity["name"],
            "source_date": directory.catalogue()["date"],
            "aircraft": aircraft,
            "registration": aircraft.registration if aircraft else "",
            "subject": subject.strip(),
            "message": message.strip(),
        },
    )
    if not created and (enquiry.entity_key, enquiry.aircraft, enquiry.subject, enquiry.message) != (
        UUID(entity["key"]),
        aircraft,
        subject.strip(),
        message.strip(),
    ):
        raise RefusedError("This Submission Reference Was Used for Another Enquiry")
    return enquiry


@transaction.atomic
def sent(enquiry: DirectoryEnquiry, *, sent_on: date, reference: str) -> None:
    enquiry = DirectoryEnquiry.objects.select_for_update().get(pk=enquiry.pk)
    if enquiry.sent_on is not None:
        if (enquiry.sent_on, enquiry.reference) == (sent_on, reference.strip()):
            return
        raise RefusedError("This Enquiry Was Already Recorded as Sent")
    if not reference.strip() or sent_on > aircraft_services.today():
        raise RefusedError("Give the Correspondence Reference and a Date on or Before Today")
    enquiry.sent_on, enquiry.reference = sent_on, reference.strip()
    enquiry.save(update_fields=["sent_on", "reference"])
