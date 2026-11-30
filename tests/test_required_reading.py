"""The Notices and Required Reading boards, including assignment and acknowledgement boundaries."""

from datetime import date

import pytest
from django.apps import apps
from django.db import DatabaseError, transaction

from airworthiness_plus.aircraft import services as aircraft
from airworthiness_plus.documentation.models import DocumentRevision
from airworthiness_plus.history.session import working_for
from airworthiness_plus.people import services as people
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample import documentation
from tests.support import TODAY, Sample, get, make_sample, page, post, signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def sample(monkeypatch: pytest.MonkeyPatch) -> Sample:
    monkeypatch.setattr(aircraft, "today", lambda: TODAY)
    result = make_sample()
    documentation.add(result.ours, result.administrator)
    return result


def test_an_issued_notice_is_a_stable_record(sample: Sample) -> None:
    client = signed_in(sample.lucy)
    response = post(
        client,
        "/notices/issue/",
        kind="Safety Notice",
        subject="Inspection Update",
        body="See the revised inspection procedure.",
        issued_on="2026-11-18",
    )
    assert response.status_code == 302
    address = response.headers["Location"]
    assert "Inspection Update" in page(signed_in(sample.reader), address)
    assert "See the revised inspection procedure." in page(client, address)
    assert get(signed_in(sample.stranger), address).status_code == 404
    assert post(signed_in(sample.reader), "/notices/issue/").status_code == 403
    notice = apps.get_model("documentation", "Notice")
    with working_for(sample.ours.id, sample.lucy.id):
        issued = notice.objects.get(subject="Inspection Update")
        assert issued.reference.startswith("N-2026-")
        with pytest.raises(DatabaseError), transaction.atomic():
            notice.objects.filter(pk=issued.pk).update(subject="Changed")


def test_reading_is_tied_to_one_issued_source_and_acknowledged_by_its_recipient(
    sample: Sample,
) -> None:
    client = signed_in(sample.lucy)
    with working_for(sample.ours.id, sample.lucy.id):
        reader = Person.objects.get(user=sample.reader)
        revision = DocumentRevision.objects.get(label="Revision 7")
        draft = DocumentRevision.objects.get(label="Revision 8")
    values = dict(audience="Selected Staff", people=str(reader.id), part="B", due_on="2026-11-13")
    assert (
        post(client, "/required-reading/assign/", revision=str(draft.id), **values).status_code
        == 200
    )
    made = post(client, "/required-reading/assign/", revision=str(revision.id), **values)
    assert made.status_code == 302
    reading = apps.get_model("documentation", "Reading")
    with working_for(sample.ours.id, sample.lucy.id):
        assignment = reading.objects.get(part="B", revision=revision)
        receipt = assignment.recipients.get(person=reader)
    address = f"/required-reading/{receipt.id}/acknowledge/"
    assert post(client, address, person=str(reader.id)).status_code == 404
    assert post(signed_in(sample.stranger), address).status_code == 404
    recipient = signed_in(sample.reader)
    assert "5 Days Overdue" in page(recipient, "/required-reading/")
    assert post(recipient, address).status_code == 302
    assert post(recipient, address).status_code == 302
    with working_for(sample.ours.id, sample.lucy.id):
        receipt.refresh_from_db()
        assert receipt.acknowledged_by_id == sample.reader.id
        assert receipt.acknowledged_at is not None
    assert "Complete" in page(recipient, "/required-reading/")


def test_new_starter_receives_the_current_exposition_once(sample: Sample) -> None:
    with working_for(sample.ours.id, sample.lucy.id):
        starter = people.add_person(
            organisation=sample.ours, full_name="Sample New Starter", joined_on=date(2026, 11, 18)
        )
        reading = apps.get_model("documentation", "Reading")
        assigned = reading.objects.get(recipients__person=starter, audience="New Starter")
        assert assigned.revision.label == "Revision 7"
        assert assigned.due_on is None


def test_retained_sample_reading_keeps_the_board_counts_and_its_earlier_evidence(
    sample: Sample,
) -> None:
    from airworthiness_plus.sample import reading as sample_reading

    assert sample_reading.add(sample.ours, sample.administrator) == 4
    assert sample_reading.add(sample.ours, sample.administrator) == 0
    body = page(signed_in(sample.lucy), "/required-reading/")
    assert "11 of 12" in body and "7 of 12" in body and "5 of 5" in body
    assert "Before Authorisation Is Issued" in body
    assert "5 Days Overdue" in body
    notices = page(signed_in(sample.reader), "/notices/")
    assert "N-2026-004" in notices and "7 of 12" in notices and "5 of 5" in notices
