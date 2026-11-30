"""The authority's decision and the validity of a concession, CAP 2375 3.16."""

from datetime import date

import pytest
from django.db import DatabaseError, transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.approval_procedures.models import Concession, ConcessionStep
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType
from airworthiness_plus.people.models import Person
from tests.support import Sample, get, post, signed_in

pytestmark = pytest.mark.django_db
PATH = "/management/concessions/"


def test_only_authority_evidence_makes_a_concession_effective(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: date(2026, 11, 18))
    with working_for(sample.ours.id, sample.lucy.id):
        client = signed_in(sample.lucy)
        assert get(client, PATH).status_code == 403
        approvals.record(sample.ours, approval=ApprovalType.PART_145, reference="UK.145.[Host]")
        person = Person.objects.get(user=sample.lucy)
        values = dict(
            title="[Records Procedure]",
            procedure="[Exposition Paragraph]",
            justification="[Site Works]",
            conditions="[Compensating Control]",
            valid_from="2026-11-14",
            valid_to="2026-11-19",
            dated="2026-11-12",
            by=str(person.pk),
            compliance="[Applicable Requirements Checked]",
        )
        assert (
            post(client, PATH + "record/", **(values | {"valid_to": "2026-11-13"})).status_code
            == 200
        )
        assert not Concession.objects.exists()
        assert get(signed_in(sample.reader), PATH + "record/").status_code == 403
        assert post(client, PATH + "record/", **values).status_code == 302
        case = Concession.objects.get()
        detail = f"{PATH}{case.pk}/"
        step = detail + "progress/"
        assert get(signed_in(sample.planner), step).status_code == 403
        data = dict(by=str(person.pk), dated="2026-11-15", evidence="[Decision Reference]")
        assert (
            post(client, step, kind="Approved by the Civil Aviation Authority", **data).status_code
            == 200
        )
        with pytest.raises(DatabaseError), transaction.atomic():
            ConcessionStep.objects.create(
                organisation=sample.ours,
                case=case,
                approval=case.approval,
                by=person,
                dated=date(2026, 11, 15),
                evidence="[Out of Order]",
                kind="Approved by the Civil Aviation Authority",
            )
        assert post(client, step, kind="Internally Validated", **data).status_code == 302
        assert b"Awaiting the Civil Aviation Authority" in get(client, detail).content
        assert (
            post(
                client,
                step,
                kind="Approved by the Civil Aviation Authority",
                **(data | {"dated": "2026-11-14"}),
            ).status_code
            == 200
        )
        assert (
            post(
                client,
                step,
                kind="Approved by the Civil Aviation Authority",
                **data,
                granted_from="2026-11-14",
                granted_to="2026-11-19",
                granted_conditions="[Required Controls]",
            ).status_code
            == 302
        )
        assert b"Effective" in get(client, detail).content
        monkeypatch.setattr(aircraft_services, "today", lambda: date(2026, 11, 20))
        assert b"Expired" in get(client, detail).content
        assert post(client, step, kind="Follow-Up Completed", **data).status_code == 302
        assert get(client, detail).content.count(b"[Decision Reference]") == 3
    with working_for(sample.other.id, sample.stranger.id):
        approvals.record(sample.other, approval=ApprovalType.PART_145, reference="UK.145.[Other]")
        assert get(signed_in(sample.stranger), detail).status_code == 404


def test_authority_terms_can_narrow_the_requested_validity(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A qualified approval only covers the dates and conditions the authority granted."""
    monkeypatch.setattr(aircraft_services, "today", lambda: date(2026, 11, 18))
    with working_for(sample.ours.id, sample.lucy.id):
        approvals.record(sample.ours, approval=ApprovalType.PART_145, reference="UK.145.[Host]")
        person = Person.objects.get(user=sample.lucy)
        client = signed_in(sample.lucy)
        assert (
            post(
                client,
                PATH + "record/",
                title="[Conditional Concession]",
                procedure="[Procedure]",
                justification="[Reason]",
                conditions="[Requested Controls]",
                compliance="[Review]",
                valid_from="2026-11-12",
                valid_to="2026-11-30",
                dated="2026-11-10",
                by=str(person.pk),
            ).status_code
            == 302
        )
        case = Concession.objects.get()
        detail = f"{PATH}{case.pk}/"
        values = dict(by=str(person.pk), dated="2026-11-11", evidence="[Written Decision]")
        assert (
            post(client, detail + "progress/", kind="Internally Validated", **values).status_code
            == 302
        )
        assert (
            post(
                client,
                detail + "progress/",
                kind="Approved by the Civil Aviation Authority",
                **values,
            ).status_code
            == 200
        )
        assert (
            post(
                client,
                detail + "progress/",
                kind="Approved by the Civil Aviation Authority",
                **values,
                granted_from="2026-11-12",
                granted_to="2026-11-17",
                granted_conditions="[Daily Compliance Review]",
            ).status_code
            == 302
        )
        page = get(client, detail).content
        assert b"Expired" in page and b"[Daily Compliance Review]" in page
