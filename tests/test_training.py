"""Recurrent Training (REQ-580 to REQ-589).

The people and their training are those of design-system/SampleData.md,
Recurrent Training, with its corrections of 29 November 2026. Today in the
sample world is 18 November 2026, and the calendar lead time is 30 days.
"""

import re
from datetime import date

import pytest
from django.db import ProgrammingError, connection, transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.dashboard import services as dashboard
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.people import services as people_services
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample import training as training_sample
from airworthiness_plus.training import services
from airworthiness_plus.training import sql as training_sql
from airworthiness_plus.training.models import (
    Subject,
    TrainingBooking,
    TrainingExemption,
    TrainingRecord,
)
from tests.conftest import as_owner
from tests.support import Sample, page, post, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)
PAGE = "/training/recurrent/"


@pytest.fixture(autouse=True)
def sample_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def trained(sample: Sample) -> Sample:
    training_sample.add(sample.ours, sample.administrator)
    return sample


def person(sample: Sample, name: str) -> Person:
    with working_for(sample.ours.id, sample.reader.id):
        return Person.objects.get(full_name=name)


def table_rows(body: str, heading: str) -> list[list[str]]:
    """Return the cells of each row of the table that follows ``heading``."""
    part = body.split(f">{heading}</h2>", 1)[1].split("</table>", 1)[0]
    found = []
    for row in re.findall(r"<tr>\s*(<td>.*?)</tr>", part, flags=re.S):
        cells = re.findall(r"<td>(.*?)</td>", row, flags=re.S)
        found.append([re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in cells])
    return found


def by_name(body: str) -> dict[str, list[str]]:
    return {row[0]: row for row in table_rows(body, "Recurrent Training by Person")}


# The board, as the sample gives it


def test_the_board_shows_each_person_subject_by_subject(trained: Sample) -> None:
    """REQ-582, REQ-584, REQ-585. The Recurrent Training board's rows, corrected."""
    rows = by_name(page(signed_in(trained.reader), PAGE))
    # Name, Human Factors, Wiring, Fuel Tank Safety, Continuation, Status, then detail.
    assert rows["Sam Patel"][1:6] == [
        "6 December 2026 Due Soon",
        "22 May 2027",
        "22 May 2027",
        "6 December 2026 Due Soon",
        "Due in 18 Days",
    ]
    assert rows["Sam Patel"][-1] == "Booked 1 December 2026"
    assert rows["Sam Patel"][7] == "Last 6 December 2024"
    assert rows["Sam Patel"][9] == "Phase 2 Last 22 May 2025"
    assert rows["[Review Name]"][1:6] == [
        "30 October 2026 Overdue",
        "Not Required for Role",
        "Not Required for Role",
        "Not Required for Role",
        "Overdue",
    ]
    assert rows["Chris Moore"][1:6] == [
        "14 August 2027",
        "14 August 2027",
        "14 August 2027",
        "14 August 2027",
        "Current",
    ]
    assert rows["Ellie Ward"][1:6] == [
        "14 February 2027",
        "3 March 2027",
        "10 November 2027",
        "Not Required for Role",
        "Current",
    ]
    assert rows["Ellie Ward"][7] == "Initial 14 February 2025"
    assert rows["Ellie Ward"][9] == "Phase 1 3 March 2025, Phase 2 10 November 2025"
    assert rows["Lucy Grant"][1:6] == [
        "9 June 2027",
        "Not Required for Role",
        "Not Required for Role",
        "Not Required for Role",
        "Current",
    ]
    assert rows["[Certifying Staff Name]"][3] == "Not Required for Role"
    assert rows["[Certifying Staff Name]"][9] == "ELA1 Aeroplanes, Wooden Structure"
    planner = rows["[Planning and Records Name]"]
    assert planner[1:6] == [
        "1 March 2027",
        "Not Required for Role",
        "Not Required for Role",
        "Not Required for Role",
        "Current",
    ]
    assert planner[7] == "Initial Not Yet Completed"
    assert planner[-1] == "Booked 14 January 2027"
    # Overdue first, then due soon.
    names = list(rows)
    assert names.index("[Review Name]") < names.index("Sam Patel") < names.index("Chris Moore")


def test_a_person_with_no_day_of_joining_and_no_training_is_not_recorded(
    trained: Sample,
) -> None:
    """REQ-583. Nothing is due by a date that cannot be worked out."""
    rows = by_name(page(signed_in(trained.reader), PAGE))
    assert rows["[Contract Engineer]"][1] == "Not Recorded"
    assert rows["[Contract Engineer]"][4] == "Before First Authorisation"
    assert rows["[Contract Engineer]"][5] == "Not Recorded"


def test_booked_sessions_are_grouped_by_day_and_training(trained: Sample) -> None:
    """REQ-586. The Booked Sessions table of the board, with the planner's course."""
    rows = table_rows(page(signed_in(trained.reader), PAGE), "Booked Sessions")
    assert rows == [
        [
            "1 December 2026",
            "Human Factors and Continuation Training",
            "Sam Patel, Certifying Staff",
            "[Training Provider]",
        ],
        [
            "2 December 2026",
            "Human Factors",
            "[Review Name], Airworthiness Review Staff",
            "[Training Provider]",
        ],
        [
            "14 January 2027",
            "Human Factors",
            "[Planning and Records Name], Planning and Records",
            "[Training Provider]",
        ],
    ]


def test_the_cycles_are_shown_with_where_each_came_from(trained: Sample) -> None:
    """REQ-580, REQ-587. Every cycle with its reference; ours are marked as ours."""
    rows = table_rows(page(signed_in(trained.reader), PAGE), "Training Cycles")
    assert rows[0][:3] == ["Human Factors", "Within 6 Months of Joining", "Every 2 Years"]
    assert rows[0][4] == "AMC4 145.A.30(e)"
    assert rows[1][4] == "AMC5 145.A.30(e); 24 Months Set by the Organisation"
    assert rows[2][1] == "Phase 1 Within 6 Months, Phase 2 Within 12 Months"
    assert rows[2][4] == "Appendix IV to AMC5 145.A.30(e), Applicable Part-145 Work"
    assert rows[3][:2] == ["Continuation Training", "Before First Authorisation"]
    assert rows[3][3] == "Certifying Staff"


def test_the_sample_is_added_once(trained: Sample) -> None:
    """REQ-589. A second start adds nothing."""
    assert training_sample.add(trained.ours, trained.administrator) == 0


# Recording


def test_recording_a_completion_works_out_its_renewal_from_the_cycle(sample: Sample) -> None:
    """REQ-581. Human Factors completed 10 November 2026: due 10 November 2028."""
    chris = person(sample, "Chris Moore")
    administrator = signed_in(sample.administrator)
    fields = {
        "person": str(chris.id),
        "subject": Subject.HUMAN_FACTORS,
        "stage": "Recurrent",
        "completed_on": "2026-11-10",
        "evidence_reference": "TR-101",
        "delivered_by": "[Training Provider]",
    }
    assert (
        post(signed_in(sample.reader), "/training/recurrent/record/", **fields).status_code == 403
    )
    assert post(signed_in(sample.lucy), "/training/recurrent/record/", **fields).status_code == 403
    assert post(administrator, "/training/recurrent/record/", **fields).status_code == 302
    with working_for(sample.ours.id, sample.reader.id):
        record = TrainingRecord.objects.get(evidence_reference="TR-101")
    assert record.due_on == date(2028, 11, 10)
    again = post(administrator, "/training/recurrent/record/", **fields)
    assert "Already Recorded" in again.content.decode()
    future = post(
        administrator, "/training/recurrent/record/", **{**fields, "completed_on": "2026-11-19"}
    )
    assert "Completion Cannot Be in the Future" in future.content.decode()
    wrong_stage = post(
        administrator, "/training/recurrent/record/", **{**fields, "stage": "Phase 1"}
    )
    assert "Choose a Stage of Human Factors" in wrong_stage.content.decode()


def test_a_completion_is_never_changed(sample: Sample) -> None:
    """REQ-581, ADR-0002. The database refuses a change to a completion."""
    with working_for(sample.ours.id, sample.administrator.id):
        record = services.record_training(
            person(sample, "Chris Moore"),
            subject=Subject.EWIS,
            stage="Recurrent",
            completed_on=date(2026, 1, 5),
            evidence_reference="TR-102",
        )
        with pytest.raises(ProgrammingError, match="permission denied"), transaction.atomic():
            TrainingRecord.objects.filter(pk=record.pk).update(evidence_reference="Changed")


def test_a_changed_cycle_applies_from_then_and_keeps_earlier_dates(sample: Sample) -> None:
    """REQ-580. Every 12 months from now; the earlier completion keeps its 24 months."""
    chris = person(sample, "Chris Moore")
    with working_for(sample.ours.id, sample.administrator.id):
        before = services.record_training(
            chris,
            subject=Subject.HUMAN_FACTORS,
            stage="Recurrent",
            completed_on=date(2025, 8, 14),
            evidence_reference="TR-103",
        )
    path = f"/training/cycles/{Subject.HUMAN_FACTORS}/"
    fields = {"first_due_months": "3", "interval_months": "12", "required_for": "Certifying Staff"}
    assert post(signed_in(sample.lucy), path, **fields).status_code == 403
    assert post(signed_in(sample.administrator), path, **fields).status_code == 302
    with working_for(sample.ours.id, sample.administrator.id):
        after = services.record_training(
            chris,
            subject=Subject.HUMAN_FACTORS,
            stage="Recurrent",
            completed_on=date(2026, 11, 1),
            evidence_reference="TR-104",
        )
        before.refresh_from_db()
    assert before.due_on == date(2027, 8, 14)
    assert after.due_on == date(2027, 11, 1)
    rows = table_rows(page(signed_in(sample.reader), PAGE), "Training Cycles")
    assert rows[0][:4] == [
        "Human Factors",
        "Within 3 Months of Joining",
        "Every 1 Year",
        "Certifying Staff",
    ]
    assert "Set by the Organisation" in rows[0][4]
    continuation = post(
        signed_in(sample.administrator),
        f"/training/cycles/{Subject.CONTINUATION}/",
        first_due_months="6",
        interval_months="24",
        required_for="Certifying Staff",
    )
    assert "Due Before First Authorisation" in continuation.content.decode()
    assert post(signed_in(sample.administrator), "/training/cycles/unknown/").status_code == 404


def test_not_required_for_role_is_recorded_with_its_reason_and_can_end(sample: Sample) -> None:
    """REQ-585. Recorded with the reason; required again from the day it ends."""
    sam = person(sample, "Sam Patel")
    administrator = signed_in(sample.administrator)
    fields = {"person": str(sam.id), "subject": Subject.EWIS, "reason": "Wooden Aircraft Only"}
    assert (
        post(signed_in(sample.planner), "/training/recurrent/not-required/", **fields).status_code
        == 403
    )
    assert post(administrator, "/training/recurrent/not-required/", **fields).status_code == 302
    again = post(administrator, "/training/recurrent/not-required/", **fields)
    assert "Already Recorded as Not Required" in again.content.decode()
    assert by_name(page(administrator, PAGE))["Sam Patel"][2] == "Not Required for Role"
    with working_for(sample.ours.id, sample.reader.id):
        exemption = TrainingExemption.objects.get(person=sam)
    end = f"/training/recurrent/not-required/{exemption.id}/end/"
    assert post(signed_in(sample.stranger), end).status_code in (403, 404)
    assert post(administrator, end).status_code == 302
    with working_for(sample.ours.id, sample.reader.id):
        exemption.refresh_from_db()
        assert exemption.ended_on == TODAY
        assert Event.objects.filter(record_id=exemption.id).count() == 2
    assert by_name(page(administrator, PAGE))["Sam Patel"][2] == "Not Recorded"


def test_planning_and_records_may_book_training(sample: Sample) -> None:
    """REQ-586. Booked for each person named; the past is refused."""
    sam, chris = person(sample, "Sam Patel"), person(sample, "Chris Moore")
    planner = signed_in(sample.planner)
    path = "/training/recurrent/book/"
    response = planner.post(
        path,
        {
            "people": [str(sam.id), str(chris.id)],
            "subjects": [Subject.HUMAN_FACTORS],
            "booked_for": "2026-12-10",
            "delivered_by": "[Training Provider]",
        },
        secure=True,
    )
    assert response.status_code == 302
    with working_for(sample.ours.id, sample.reader.id):
        assert TrainingBooking.objects.filter(booked_for=date(2026, 12, 10)).count() == 2
    past = post(
        planner,
        path,
        people=str(sam.id),
        subjects=Subject.HUMAN_FACTORS,
        booked_for="2026-11-17",
        delivered_by="[Training Provider]",
    )
    assert "A Booking Cannot Be in the Past" in past.content.decode()
    assert post(signed_in(sample.reader), path).status_code == 403


def test_another_organisation_sees_none_of_it(trained: Sample) -> None:
    """REQ-003. The other organisation's page lists only its own people."""
    body = page(signed_in(trained.stranger), PAGE)
    assert "Sam Patel" not in body and "[Training Provider]" not in body


def test_the_forms_are_offered_only_to_who_may_use_them(trained: Sample) -> None:
    """REQ-205 rule, finding 8 of 24 November 2026: no link for an action not permitted."""
    reader = page(signed_in(trained.reader), PAGE)
    assert "/training/recurrent/record/" not in reader and "/training/cycles/" not in reader
    planner = page(signed_in(trained.planner), PAGE)
    assert "/training/recurrent/book/" in planner and "/training/recurrent/record/" not in planner
    administrator = page(signed_in(trained.administrator), PAGE)
    assert "/training/recurrent/record/" in administrator and "/training/cycles/" in administrator


# What uses the record


def test_the_dashboard_lists_training_due_and_overdue(trained: Sample) -> None:
    """REQ-588. The Home board's People rows: the review staff overdue, Sam Patel due soon."""
    with working_for(trained.ours.id, trained.reader.id):
        panel = dashboard.people(trained.ours, TODAY)
    found = {(row.subject, row.item, row.status) for row in panel.rows}
    assert ("[Review Name]", "Human Factors Training Overdue", "Overdue") in found
    assert ("Sam Patel", "Human Factors Training Due", "Due Soon") in found
    assert ("Sam Patel", "Continuation Training Training Due", "Due Soon") not in found
    assert ("Sam Patel", "Continuation Training Due", "Due Soon") in found
    sam = next(row for row in panel.rows if row.item == "Human Factors Training Due")
    assert sam.detail == "Booked 1 December 2026, AMC4 145.A.30(e)"
    assert sam.remaining == "18 Days"


def test_another_module_reads_a_persons_training_from_one_place(trained: Sample) -> None:
    """REQ-581. ``person_training`` returns every record of the person, newest first."""
    with working_for(trained.ours.id, trained.reader.id):
        records = services.person_training(person(trained, "Ellie Ward"))
    assert [(r.subject, r.stage) for r in records][:2] == [
        (Subject.FUEL_TANK_SAFETY, "Phase 2"),
        (Subject.EWIS, "Initial"),
    ]


def test_phase_2_records_are_carried_over_once(sample: Sample) -> None:
    """REQ-581. Migration training 0002 copies a Phase 2 record of a board subject."""
    with working_for(sample.ours.id, sample.administrator.id):
        people_services.record_recurrent_training(
            person(sample, "Chris Moore"),
            subject="fuel tank safety",
            evidence_reference="TR-200",
            completed_on=date(2025, 8, 14),
            due_on=date(2027, 8, 14),
        )
        people_services.record_recurrent_training(
            person(sample, "Chris Moore"),
            subject="Company Procedures",
            evidence_reference="TR-201",
            completed_on=date(2025, 8, 14),
            due_on=None,
        )
    with as_owner(), connection.cursor() as cursor:
        cursor.execute(training_sql.COPY)
        cursor.execute(training_sql.COPY)
    with working_for(sample.ours.id, sample.reader.id):
        copied = TrainingRecord.objects.filter(evidence_reference="TR-200")
        assert [(r.subject, r.stage, r.due_on) for r in copied] == [
            (Subject.FUEL_TANK_SAFETY, "Recurrent", date(2027, 8, 14))
        ]
        assert not TrainingRecord.objects.filter(evidence_reference="TR-201").exists()
    detail = page(signed_in(sample.reader), f"/staff/{person(sample, 'Chris Moore').id}/")
    assert "Earlier Training Evidence" in detail and "Company Procedures" in detail


def test_human_factors_without_a_first_due_interval_has_a_readable_cycle(sample: Sample) -> None:
    with working_for(sample.ours.id, sample.administrator.id):
        services.set_cycle(
            sample.ours,
            subject=Subject.HUMAN_FACTORS,
            first_due_months=None,
            interval_months=None,
            required_for=[],
        )
        setting = services.settings_of(sample.ours)[Subject.HUMAN_FACTORS]
        assert setting.first_due_text == "No First Due Interval Set"
