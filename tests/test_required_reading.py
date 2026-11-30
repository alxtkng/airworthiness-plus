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
    response = signed_in(sample.lucy).get("/required-reading/", secure=True)
    counts = {}
    for line in response.context["lines"]:
        entry = line["entry"]
        source = entry.notice.reference if entry.notice_id else entry.revision.document.title
        counts[source, entry.audience] = (line["done"], line["total"], len(line["pending"]))
    assert counts == {
        ("Combined Airworthiness Exposition", "All Staff"): (11, 12, 1),
        ("N-2026-004", "All Staff"): (7, 12, 5),
        ("Combined Airworthiness Exposition", "New Starter"): (0, 1, 1),
        ("Company Forms", "Selected Staff"): (5, 5, 0),
        ("N-2026-003", "All Staff"): (12, 12, 0),
        ("N-2026-002", "Selected Staff"): (5, 5, 0),
        ("N-2026-001", "All Staff"): (12, 12, 0),
    }
    assert (
        response.context["items"],
        response.context["overdue"],
        response.context["awaiting"],
    ) == (2, 1, 5)
    body = response.content.decode()
    assert "11 of 12" in body and "7 of 12" in body and "5 of 5" in body
    assert "Before Authorisation Is Issued" in body
    assert "5 Days Overdue" in body
    notices = page(signed_in(sample.reader), "/notices/")
    assert "N-2026-004" in notices and "7 of 12" in notices and "5 of 5" in notices


def test_march_notice_keeps_its_date_and_marks_june_attribution_unverified(sample: Sample) -> None:
    from airworthiness_plus.documentation.models import Notice
    from airworthiness_plus.sample import reading as sample_reading

    sample_reading.add(sample.ours, sample.administrator)
    with working_for(sample.ours.pk, sample.reader.pk):
        notice = Notice.objects.get(reference="N-2026-001")
        assert notice.issued_on == date(2026, 3, 3)
    reader = signed_in(sample.reader)
    detail = page(reader, f"/notices/{notice.pk}/")
    assert "Source Attribution Unverified" in detail
    assert "3 June 2026" in detail and "OR-2026-001" in detail
    assert "From OR-2026-001" not in detail
    assert "From OR-2026-001" not in page(reader, "/notices/")


def test_earlier_sample_notice_keeps_issued_fields_and_gains_attribution_note(
    sample: Sample,
) -> None:
    from importlib import import_module

    from django.db import connection

    from airworthiness_plus.documentation.models import Notice
    from tests.conftest import as_owner

    issued = {
        "reference": "N-2026-001",
        "kind": "Safety Notice",
        "issued_on": date(2026, 3, 3),
        "subject": "Fuel Drain Checks, From OR-2026-001 G-BXYZ",
        "body": "Sample notice. The retained register gives the subject and date of issue.",
    }
    for org, user in ((sample.ours, sample.lucy), (sample.other, sample.stranger)):
        with working_for(org.pk, user.pk):
            Notice.objects.create(organisation=org, **issued)
    migration = import_module(
        "airworthiness_plus.documentation.migrations.0003_notice_source_attribution"
    )
    with as_owner(), connection.cursor() as cursor:
        cursor.execute(migration.QUALIFY_SAMPLE)
        cursor.execute(migration.QUALIFY_SAMPLE)
    with working_for(sample.ours.pk, sample.lucy.pk):
        old = Notice.objects.get(reference="N-2026-001")
        assert old.subject == issued["subject"] and old.body == issued["body"]
        assert old.issued_on == issued["issued_on"] and "3 June 2026" in old.unverified_attribution
    with working_for(sample.other.pk, sample.stranger.pk):
        assert Notice.objects.get(reference="N-2026-001").unverified_attribution == ""
