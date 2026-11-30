"""Data inaccuracy reports, Part-145 exposition 2.27, worked by hand (REQ-741 to REQ-744).

145.A.45(c): inaccurate, incomplete or ambiguous maintenance data found by maintenance
personnel is recorded as part of the internal safety reporting scheme of 145.A.202 and
notified to the author of the data. AMC1 145.A.45(c) point 1: the record of the
communication is kept until the author has clarified the issue, for example by amending
the data. CAP 2375 2.27: feedback to staff and the effect on the task in progress.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from django.db import DatabaseError, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.approval_procedures import services
from airworthiness_plus.approval_procedures.models import (
    DataInaccuracy,
    DataInaccuracyFollowUp,
)
from airworthiness_plus.history.session import working_for
from airworthiness_plus.maintenance_data.models import DataSet, Kind, Revision
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import Approval, ApprovalType
from airworthiness_plus.people.models import Person
from tests.support import Sample, get, post, sidebar_of, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)
REPORTS = "/maintenance-data/inaccuracies/"


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def manual(sample: Sample) -> DataSet:
    with working_for(sample.ours.id, sample.lucy.id):
        data = DataSet.objects.create(
            organisation=sample.ours,
            title="Piper PA-28 Series Maintenance Manual",
            author="[Type Certificate Holder]",
            kind=Kind.INSTRUCTIONS,
        )
        Revision.objects.create(
            organisation=sample.ours,
            data_set=data,
            revision="[Revision 12]",
            revision_date=date(2026, 6, 1),
        )
        return data


@pytest.fixture
def holding_145(sample: Sample, manual: DataSet) -> Iterator[Sample]:
    """The sample organisation, holding Part-145 as well as Part-CAO."""
    with working_for(sample.ours.id, sample.administrator.id):
        approvals.record(sample.ours, approval=ApprovalType.PART_145, reference="UK.145.[Number]")
    with working_for(sample.ours.id, sample.lucy.id):
        yield sample


def lucy(sample: Sample) -> str:
    return str(Person.objects.get(user=sample.lucy).id)


def report(sample: Sample, manual: DataSet, **values: str) -> HttpResponse:
    values = {
        "data_set": str(manual.id),
        "revision": "[Revision 12]",
        "location": "Chapter 27, Stabilator Trim Cable Tension",
        "problem": "Inaccurate",
        "description": "The torque value on the work card differed from the manual",
        "effect": "Task stopped until the value was confirmed by the author",
        "found_on": "2026-11-12",
        "found_by": lucy(sample),
        "safety_report": "SR-2026-015",
    } | values
    return post(signed_in(sample.planner), f"{REPORTS}report/", **values)


def follow_up(sample: Sample, found: DataInaccuracy, **values: str) -> HttpResponse:
    values = {
        "kind": "Notified to the Author",
        "dated": "2026-11-13",
        "by": lucy(sample),
        "detail": "[Type Certificate Holder] technical support, by email, [Query Reference]",
    } | values
    return post(signed_in(sample.planner), f"{REPORTS}{found.id}/follow-up/", **values)


def test_only_an_organisation_holding_part_145_is_offered_the_reports(
    sample: Sample, manual: DataSet
) -> None:
    """REQ-744. 145.A.45(c) is a Part-145 point. A Part-CAO alone is shown no item and
    is refused the page; with Part-145 recorded it is shown both."""
    with working_for(sample.ours.id, sample.lucy.id):
        body = get(signed_in(sample.reader), "/").content.decode()
        assert "Data Inaccuracy Reports" not in sidebar_of(body)
        assert get(signed_in(sample.reader), REPORTS).status_code == 403
        assert report(sample, manual).status_code == 403
    with working_for(sample.ours.id, sample.administrator.id):
        approvals.record(sample.ours, approval=ApprovalType.PART_145, reference="UK.145.[Number]")
    with working_for(sample.ours.id, sample.lucy.id):
        body = get(signed_in(sample.reader), "/").content.decode()
        assert "Data Inaccuracy Reports" in sidebar_of(body)
        assert get(signed_in(sample.reader), REPORTS).status_code == 200


def test_a_report_keeps_what_was_found_where_and_its_safety_report(
    holding_145: Sample, manual: DataSet
) -> None:
    """REQ-741. 145.A.45(c); CAP 2375 2.27. The first report of 2026 is DI-2026-001."""
    sample = holding_145
    assert report(sample, manual, found_on="2026-11-19").status_code == 200
    assert report(sample, manual, safety_report="").status_code == 200
    assert DataInaccuracy.objects.count() == 0
    assert report(sample, manual).status_code == 302
    found = DataInaccuracy.objects.get()
    assert (found.reference, found.found_by_name, found.approval_reference) == (
        "DI-2026-001",
        "Lucy Grant",
        "UK.145.[Number]",
    )
    assert services.inaccuracy_status(found) == "Author Not Yet Told"
    assert report(sample, manual, found_on="2026-11-14").status_code == 302
    assert DataInaccuracy.objects.filter(reference="DI-2026-002").exists()
    page = get(signed_in(sample.reader), REPORTS).content.decode()
    assert "DI-2026-001" in page and "Author Not Yet Told" in page
    assert "SR-2026-015" in page and "[Type Certificate Holder]" in page
    assert "Report a Data Inaccuracy" not in page
    one = get(signed_in(sample.reader), f"{REPORTS}{found.id}/").content.decode()
    assert "Task stopped until the value was confirmed by the author" in one
    assert "Part-145, UK.145.[Number]" in one
    assert "Record a Follow-Up" not in one


def test_the_author_is_told_then_clarifies_and_staff_are_told(
    holding_145: Sample, manual: DataSet
) -> None:
    """REQ-742. AMC1 145.A.45(c) point 1: tell the author, keep the record until the
    author clarifies. CAP 2375 2.27: feedback to staff. Each step once, in order."""
    sample = holding_145
    report(sample, manual)
    found = DataInaccuracy.objects.get()
    early = follow_up(sample, found, kind="Clarified by the Author", dated="2026-11-16")
    assert b"Record That the Author Was Told Before the Clarification" in early.content
    before = follow_up(sample, found, dated="2026-11-11")
    assert b"Cannot Be Before the Data Was Found Wrong" in before.content
    assert follow_up(sample, found).status_code == 302
    assert services.inaccuracy_status(found) == "Awaiting the Author"
    again = follow_up(sample, found, dated="2026-11-14")
    assert b"Notified to the Author Is Already Recorded" in again.content
    clarified = {"kind": "Clarified by the Author", "detail": "Amended in [Revision 13]"}
    untold = follow_up(sample, found, **clarified, dated="2026-11-17")
    assert b"Say How Staff Were Told of the Clarification" in untold.content
    sooner = follow_up(sample, found, **clarified, dated="2026-11-12", staff_told="Briefed")
    assert b"Clarify Before Being Told" in sooner.content
    told = "Notice to certifying staff, [Notice Reference]"
    assert follow_up(sample, found, **clarified, dated="2026-11-17", staff_told=told).status_code
    assert services.inaccuracy_status(found) == "Clarified by the Author"
    assert DataInaccuracyFollowUp.objects.filter(report=found).count() == 2
    page = get(signed_in(sample.reader), f"{REPORTS}{found.id}/").content.decode()
    assert "Amended in [Revision 13]" in page and told in page
    assert (
        "Record a Follow-Up"
        not in get(signed_in(sample.planner), f"{REPORTS}{found.id}/").content.decode()
    )


def test_who_may_report_and_who_may_follow_up(holding_145: Sample, manual: DataSet) -> None:
    """REQ-741, REQ-742, REQ-006. Review staff may report; follow-up is for the Continuing
    Airworthiness Manager and Planning and Records; Read Only and the Administrator neither."""
    sample = holding_145
    values = {"found_by": lucy(sample)}
    for user, status in (
        (sample.reviewer, 200),
        (sample.reader, 403),
        (sample.administrator, 403),
    ):
        assert get(signed_in(user), f"{REPORTS}report/").status_code == status, user
    report(sample, manual, **values)
    found = DataInaccuracy.objects.get()
    for user, status in ((sample.reviewer, 403), (sample.lucy, 200), (sample.reader, 403)):
        assert get(signed_in(user), f"{REPORTS}{found.id}/follow-up/").status_code == status


def test_another_organisation_sees_none_of_it(holding_145: Sample, manual: DataSet) -> None:
    """REQ-002, REQ-744. Another organisation is shown nothing and finds no report."""
    sample = holding_145
    report(sample, manual)
    found = DataInaccuracy.objects.get()
    with working_for(sample.other.id, sample.stranger.id):
        approvals.record(sample.other, approval=ApprovalType.PART_145, reference="UK.145.[Other]")
        assert DataInaccuracy.objects.count() == 0
        assert get(signed_in(sample.stranger), f"{REPORTS}{found.id}/").status_code == 404
        assert "DI-2026-001" not in get(signed_in(sample.stranger), REPORTS).content.decode()


def test_the_database_keeps_the_rules(holding_145: Sample, manual: DataSet) -> None:
    """REQ-741, REQ-742. Whoever asks: no change, no report under the Part-CAO approval,
    no clarification before the author is told, and the names are the database's."""
    sample = holding_145
    report(sample, manual)
    found = DataInaccuracy.objects.get()
    with pytest.raises(DatabaseError), transaction.atomic():
        DataInaccuracy.objects.filter(pk=found.pk).update(description="Changed")
    cao = Approval.objects.get(approval=ApprovalType.PART_CAO)
    person = Person.objects.get(user=sample.lucy)
    with pytest.raises(DatabaseError), transaction.atomic():
        DataInaccuracy.objects.create(
            organisation=sample.ours,
            approval=cao,
            approval_reference="UK.CAO.[Number]",
            reference="DI-2026-009",
            data_set=manual,
            revision="[Revision 12]",
            location="Chapter 5",
            problem="Ambiguous",
            description="Unclear",
            effect="None",
            found_on=TODAY,
            found_by=person,
            found_by_name="Someone Else",
            safety_report="SR-2026-016",
        )
    with pytest.raises(DatabaseError), transaction.atomic():
        DataInaccuracyFollowUp.objects.create(
            organisation=sample.ours,
            report=found,
            kind="Clarified by the Author",
            dated=TODAY,
            by=person,
            by_name="Lucy Grant",
            detail="Amended",
            staff_told="Briefed",
        )
    step = DataInaccuracyFollowUp.objects.create(
        organisation=sample.ours,
        report=found,
        kind="Notified to the Author",
        dated=TODAY,
        by=person,
        by_name="Someone Else",
        detail="By email",
    )
    step.refresh_from_db()
    assert step.by_name == "Lucy Grant"


def test_the_pages_have_their_structure(holding_145: Sample, manual: DataSet) -> None:
    """REQ-393, REQ-394, REQ-396, REQ-402. One main landmark, one first heading, labels
    for every field and column headings with their scope, on every page and form."""
    from tests.test_accessibility import Structure

    sample = holding_145
    report(sample, manual)
    found = DataInaccuracy.objects.get()
    client = signed_in(sample.lucy)
    for path in (
        REPORTS,
        f"{REPORTS}report/",
        f"{REPORTS}{found.id}/",
        f"{REPORTS}{found.id}/follow-up/",
    ):
        structure = Structure()
        structure.feed(get(client, path).content.decode())
        assert structure.problems() == [], path
