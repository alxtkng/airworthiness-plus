"""Host and team release responsibility, CAP 2375 3.18 and 145.A.47(d)."""

import pytest
from django.db import DatabaseError, transaction

from airworthiness_plus.approval_procedures.models import ExternalTeam
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType
from airworthiness_plus.people.models import Person
from tests.support import Sample, get, post, signed_in

pytestmark = pytest.mark.django_db
PATH = "/planning/external-teams/"


def test_record_the_agreement_under_the_correct_approval(sample: Sample) -> None:
    with working_for(sample.ours.id, sample.lucy.id):
        client = signed_in(sample.lucy)
        assert get(client, PATH).status_code == 403
        approvals.record(sample.ours, approval=ApprovalType.PART_145, reference="UK.145.[Host]")
        data = {
            "team": "[Team]",
            "facility": "[Host Hangar]",
            "scope": "[Inspection Work Order]",
            "engaged_by": "Continuing Airworthiness Organisation or Person",
            "release_basis": "External Team Approval",
            "external_approval": "",
            "hazards": "[Concurrent Work Hazard]",
            "controls": "[Agreed Controls]",
            "arrangements": "[Support, Supervision and Release Arrangements]",
            "dated": "2026-11-12",
            "by": str(Person.objects.get(user=sample.lucy).pk),
        }
        assert get(signed_in(sample.reader), PATH + "record/").status_code == 403
        assert post(client, PATH + "record/", **data).status_code == 200
        assert not ExternalTeam.objects.exists()
        data["external_approval"] = "UK.145.[Team]"
        response = post(client, PATH + "record/", **data)
        assert response.status_code == 302
        row = ExternalTeam.objects.get()
        assert row.approval_reference == "UK.145.[Host]"
        assert row.by_name == "Lucy Grant"
        assert b"UK.145.[Team]" in get(client, f"{PATH}{row.pk}/").content
        assert b"[Team]" in get(client, PATH).content
        data["release_basis"] = "Host Organisation Approval"
        data["engaged_by"] = "Host Organisation"
        assert post(client, PATH + "record/", **data).status_code == 200
        data["external_approval"] = ""
        assert post(client, PATH + "record/", **data).status_code == 302
        with pytest.raises(DatabaseError), transaction.atomic():
            ExternalTeam.objects.filter(pk=row.pk).update(controls="Changed")
    with working_for(sample.other.id, sample.stranger.id):
        approvals.record(sample.other, approval=ApprovalType.PART_145, reference="UK.145.[Other]")
        assert get(signed_in(sample.stranger), f"{PATH}{row.pk}/").status_code == 404
