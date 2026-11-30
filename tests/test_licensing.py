"""Basic Examinations and the Experience Logbook (REQ-710 to REQ-719).

The records are those of design-system/SampleData.md, Licence Training: Ellie
Ward working toward Part-66 B1.2, her module examinations, her employment and
her CAP 741 maintenance experience, with Sam Patel and Chris Moore as task
supervisors. Today in the sample world is 18 November 2026. The time limits
themselves are worked by hand in ``test_golden_licensing.py``.
"""

import csv
import io
from contextlib import AbstractContextManager
from datetime import date

import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.licensing import services
from airworthiness_plus.licensing.models import (
    ActivityType,
    CategoryHeld,
    EmploymentPeriod,
    ExaminationAttempt,
    Examiner,
    ExperienceEntry,
    LicenceAim,
)
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample import licensing as sample_licensing
from airworthiness_rules.licensing import Category, Route
from tests.support import TODAY, Sample, get, page, post, signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def sample_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def trained(sample: Sample) -> Sample:
    """The sample with its licence training, added as the test site adds it."""
    assert sample_licensing.add(sample.ours, sample.administrator) == 27
    return sample


def named(sample: Sample, name: str) -> Person:
    with working_for(sample.ours.id, sample.reader.id):
        return Person.objects.get(full_name=name)


def as_planner(sample: Sample) -> AbstractContextManager[None]:
    return working_for(sample.ours.id, sample.planner.id)


# Aims and categories held (REQ-710, REQ-711)


def test_an_aim_is_recorded_once_and_its_route_can_change(trained: Sample) -> None:
    """REQ-710. 66.A.30(a): the route changes the months; the history keeps the first."""
    ellie = named(trained, "Ellie Ward")
    with as_planner(trained):
        aim = services.record_aim(ellie, category=Category.B1_2, route=Route.BASIC_COURSE)
        assert LicenceAim.objects.filter(person=ellie).count() == 1
        assert aim.route == Route.BASIC_COURSE
        assert [event.action for event in Event.of(aim)] == ["Created", "Changed"]


def test_no_aim_is_recorded_for_a_person_who_has_left(sample: Sample) -> None:
    """REQ-710. A former person works toward nothing here."""
    former = named(sample, "[Former Review Name]")
    with as_planner(sample), pytest.raises(services.RefusedError, match="Has Left"):
        services.record_aim(former, category=Category.B1_2, route=Route.NONE)


def test_a_category_held_is_not_held_from_a_day_to_come_nor_recorded_twice(
    trained: Sample,
) -> None:
    """REQ-711. Sam Patel holds B1.2 from 9 September 2019 (SampleData.md, Made Up)."""
    sam = named(trained, "Sam Patel")
    with as_planner(trained):
        with pytest.raises(services.RefusedError, match="Already Recorded"):
            services.record_category_held(
                sam, category="B1.2", licence_number="UK.66.[Number]", held_since=date(2020, 1, 1)
            )
        with pytest.raises(services.RefusedError, match="Still to Come"):
            services.record_category_held(
                sam, category="B2", licence_number="UK.66.[Number]", held_since=date(2026, 11, 19)
            )
        assert services.licence_text(sam) == "B1.2, UK.66.[Number]"


# Basic examinations (REQ-712, REQ-713)


def attempt(sample: Sample, module: str, on: date, **values: object) -> ExaminationAttempt:
    ellie = named(sample, "Ellie Ward")
    with as_planner(sample):
        return services.record_attempt(
            ellie,
            category=Category.B1_2,
            module=module,
            sat_on=on,
            examiner=Examiner.PART_147,
            examining_organisation="[Part-147 Organisation], UK.147.[Number]",
            **values,  # type: ignore[arg-type]
        )


def test_a_module_of_another_category_or_an_essay_without_essays_is_refused(
    trained: Sample,
) -> None:
    """REQ-700, REQ-712. Appendix I: 11A is not a B1.2 module. Appendix II 1.4: 16 has no essay."""
    with pytest.raises(services.RefusedError, match=r"Not a Module of B1\.2"):
        attempt(trained, "11A", date(2026, 11, 2), multi_choice_mark=80)
    with pytest.raises(services.RefusedError, match="Has No Essay"):
        attempt(trained, "17A", date(2026, 11, 2), multi_choice_mark=80, essay_mark=80)


def test_a_retake_within_the_wait_is_refused_with_its_reason(trained: Sample) -> None:
    """REQ-703, REQ-712. 11B failed 14 October 2026: not again before 12 January 2027.

    The booking of 25 November 2026 after retraining is allowed (13 November).
    Another booking on 1 December 2026 without retraining is refused.
    """
    with pytest.raises(services.RefusedError, match="90 Days"):
        attempt(trained, "11B", date(2026, 12, 1))
    attempt(trained, "11B", date(2027, 1, 12))


def test_a_result_is_not_recorded_for_a_day_to_come(trained: Sample) -> None:
    """REQ-712. 17A is booked for 9 December 2026; today is 18 November 2026."""
    with working_for(trained.ours.id, trained.planner.id):
        booked = ExaminationAttempt.objects.get(module="17A")
        assert booked.booked
        with pytest.raises(services.RefusedError, match="Still to Come"):
            services.record_result(booked, multi_choice_mark=80, essay_mark=None)


def test_a_booked_result_is_recorded_once_and_then_kept_by_the_database(
    trained: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-712. On 25 November 2026 the 11B retake is passed at 80%; the result stays."""
    monkeypatch.setattr(aircraft_services, "today", lambda: date(2026, 11, 25))
    with working_for(trained.ours.id, trained.planner.id):
        booked = ExaminationAttempt.objects.get(module="11B", sat_on=date(2026, 11, 25))
        services.record_result(booked, multi_choice_mark=80, essay_mark=None)
        with pytest.raises(services.RefusedError, match="Already Recorded"):
            services.record_result(booked, multi_choice_mark=90, essay_mark=None)
        with pytest.raises(DatabaseError, match="not changed"), transaction.atomic():
            ExaminationAttempt.objects.filter(pk=booked.pk).update(multi_choice_mark=95)
        sections = services.examination_sections(date(2026, 11, 25))
    line = next(line for line in sections[0].lines if line.module == "11B")
    assert line.status == "Passed"
    assert line.usable_until_text == "25 November 2036"
    assert sections[0].passed == 12


def test_basic_examinations_shows_ellie_ward_as_the_board(trained: Sample) -> None:
    """REQ-713. 11 of 13 passed; Module 1 usable to 12 October 2033; 11B failed and rebooked."""
    body = page(signed_in(trained.reader), "/training/licence/")
    assert "Ellie Ward, Toward Part-66 B1.2" in body
    assert "11 of 13 Modules Passed" in body
    assert "12 October 2033" in body
    assert "Piston Aeroplane Aerodynamics, Structures and Systems" in body
    assert "Civil Aviation Authority" in body
    assert "Attempt 1 of 3 in Its Set, Again From 12 January 2027" in body
    assert "or 13 November 2026 After Part-147 Retraining" in body
    assert "Booked" in body
    assert "Used for Licence Issue, No Time Limit" in body
    # Read Only is shown no way to record anything.
    assert "Record an Examination" not in body
    assert "Record the Result" not in body
    planner = page(signed_in(trained.planner), "/training/licence/")
    assert "Record an Examination" in planner


def test_the_essay_and_multi_choice_marks_are_shown_as_recorded(trained: Sample) -> None:
    """REQ-702. Module 7A: multi-choice 86%, essay 80% (SampleData.md)."""
    with working_for(trained.ours.id, trained.reader.id):
        section = services.examination_sections()[0]
    line = next(line for line in section.lines if line.module == "7A")
    assert line.result_text == "Multi-Choice 86%, Essay 80%"
    assert line.working is not None
    assert line.working.source == "66.A.25(d); Appendix II to Part-66, 1.9, 1.12"


def test_recording_an_examination_on_the_page(trained: Sample) -> None:
    """REQ-712. Planning and Records books 17A again after a later day; a refusal is shown."""
    client = signed_in(trained.planner)
    ellie = named(trained, "Ellie Ward")
    response = post(
        client,
        "/training/licence/examinations/add/",
        person=str(ellie.pk),
        category="B1.2",
        module="11B",
        sat_on="2026-12-01",
        examiner="Part-147 Organisation",
        examining_organisation="[Part-147 Organisation], UK.147.[Number]",
    )
    assert response.status_code == 200
    assert "A Failed Module Is Not Sat Again for 90 Days" in response.content.decode()
    response = post(
        client,
        "/training/licence/examinations/add/",
        person=str(ellie.pk),
        category="B1.2",
        module="2",
        sat_on="2026-11-02",
        examiner="Civil Aviation Authority",
        multi_choice_mark="90",
    )
    assert "This Module Is Already Passed" in response.content.decode()


# Employment, entries and countersignature (REQ-714 to REQ-716)


def test_only_confirmed_employment_counts(trained: Sample) -> None:
    """REQ-714. CAP 741 Section 1.3: confirmed by a senior member of the employer."""
    ellie = named(trained, "Ellie Ward")
    with as_planner(trained):
        period = services.record_employment(
            ellie,
            employer="[Weekend Employer]",
            position="Volunteer",
            duties="Aero Club Maintenance",
            aircraft_types="Piston Aeroplanes",
            first_day=date(2016, 1, 1),
            last_day=date(2017, 12, 31),
            on_operating_aircraft=True,
            recent_for=[],
        )
        before = services.experience_sections()[0].assessed
        assert before is not None and before.months == 31
        with pytest.raises(services.RefusedError, match="Their Position and the Day"):
            services.confirm_employment(
                period, confirmed_by="[Club Engineer]", confirmed_by_position="", confirmed_on=TODAY
            )
        services.confirm_employment(
            period,
            confirmed_by="[Club Engineer]",
            confirmed_by_position="Chief Engineer",
            confirmed_on=date(2018, 1, 5),
        )
        after = services.experience_sections()[0].assessed
    # 66.A.30(f): from 18 November 2016, so 13 complete months of 2016 and 2017 count.
    assert after is not None
    assert (after.months, after.left_out) == (31 + 13, 11)
    assert after.meets_duration


def test_a_confirmed_period_keeps_everything_but_its_last_day(trained: Sample) -> None:
    """REQ-714. The database refuses a change to a confirmed period, except its last day."""
    with working_for(trained.ours.id, trained.planner.id):
        current = EmploymentPeriod.objects.get(employer="[Your Organisation]")
        with pytest.raises(DatabaseError, match="not changed"), transaction.atomic():
            EmploymentPeriod.objects.filter(pk=current.pk).update(position="Engineer")
        with pytest.raises(services.RefusedError, match="Not After Today"):
            services.end_employment(current, last_day=date(2026, 11, 19))
        services.end_employment(current, last_day=date(2026, 11, 13))
        with pytest.raises(services.RefusedError, match="Already Has"):
            services.end_employment(current, last_day=date(2026, 11, 14))
        assessed = services.experience_sections()[0].assessed
    assert assessed is not None and assessed.months == 9 + 22


@pytest.mark.parametrize(
    ("supervisor", "reason"),
    [
        ("Ellie Ward", "May Not Certify Their Own Entries"),
        ("Lucy Grant", "Is Not Recorded as Certifying Staff"),
        ("[Contract Engineer]", "No Part-66 Category Is Recorded"),
    ],
)
def test_the_task_supervisor_is_licensed_certifying_staff_and_never_the_holder(
    trained: Sample, supervisor: str, reason: str
) -> None:
    """REQ-715. CAP 741, Section 1.1: the task supervisor, never the logbook holder."""
    with as_planner(trained), pytest.raises(services.RefusedError, match=reason):
        services.record_entry(
            named(trained, "Ellie Ward"),
            done_on=date(2026, 11, 16),
            aircraft_registration="G-BXYZ",
            aircraft_type="Cessna/Reims-Cessna 172/F172 Series (Lycoming)",
            ata_chapter=12,
            job_number="[Job Card]",
            task_detail="Tyre Pressures Checked",
            activity_type=ActivityType.SERVICING,
            supervisor=named(trained, supervisor),
        )


def test_the_holder_never_supervises_their_own_entry_in_the_database(trained: Sample) -> None:
    """REQ-715. The database refuses it too, whoever asks."""
    with working_for(trained.ours.id, trained.planner.id):
        entry = ExperienceEntry.objects.filter(countersigned_on__isnull=True).get()
        with transaction.atomic(), pytest.raises(IntegrityError):
            ExperienceEntry.objects.create(
                organisation_id=entry.organisation_id,
                person=entry.person,
                done_on=entry.done_on,
                aircraft_registration="G-BXYZ",
                aircraft_type="[Type]",
                ata_chapter=12,
                job_number="[Job Card]",
                task_detail="[Task]",
                activity_type=ActivityType.SERVICING,
                supervisor=entry.person,
                supervisor_name="Ellie Ward",
                supervisor_licence="",
            )


def test_a_countersignature_is_confirmed_given_once_and_then_kept(trained: Sample) -> None:
    """REQ-716. CAP 741: the supervisor who personally supervised the task signs once."""
    with working_for(trained.ours.id, trained.planner.id):
        entry = ExperienceEntry.objects.get(countersigned_on__isnull=True)
        assert (entry.supervisor_name, entry.supervisor_licence) == (
            "Sam Patel",
            "B1.2, UK.66.[Number]",
        )
        with pytest.raises(services.RefusedError, match="Personally Supervised"):
            services.countersign(entry, countersigned_on=TODAY, supervision_confirmed=False)
        with pytest.raises(services.RefusedError, match="On or After the Task"):
            services.countersign(
                entry, countersigned_on=date(2026, 11, 16), supervision_confirmed=True
            )
        services.countersign(entry, countersigned_on=TODAY, supervision_confirmed=True)
        with pytest.raises(services.RefusedError, match="Already Countersigned"):
            services.countersign(entry, countersigned_on=TODAY, supervision_confirmed=True)
        with pytest.raises(DatabaseError, match="not changed"), transaction.atomic():
            ExperienceEntry.objects.filter(pk=entry.pk).update(task_detail="Something Else")
        with pytest.raises(DatabaseError, match="not changed"), transaction.atomic():
            ExperienceEntry.objects.filter(pk=entry.pk).update(countersigned_on=None)


def test_an_entry_cannot_be_changed_before_its_countersignature_either(trained: Sample) -> None:
    """REQ-716. What the holder wrote is what the supervisor countersigns."""
    with working_for(trained.ours.id, trained.planner.id):
        entry = ExperienceEntry.objects.get(countersigned_on__isnull=True)
        with pytest.raises(DatabaseError, match="not changed"), transaction.atomic():
            ExperienceEntry.objects.filter(pk=entry.pk).update(job_number="WP-2026-047")


# The Experience Logbook page and the export (REQ-717, REQ-718)


def test_the_experience_logbook_shows_ellie_ward_as_the_board(trained: Sample) -> None:
    """REQ-717. 31 of 36 months, met on 6 April 2027 if she carries on; 1 entry to sign."""
    body = page(signed_in(trained.reader), "/training/licence/logbook/")
    assert "Ellie Ward, Basic Experience Toward Part-66 B1.2" in body
    assert "31 of 36 Months, No Previous Relevant Technical Training" in body
    assert "Met on 6 April 2027 if the Current Employment Continues" in body
    assert "31 Months Within 7 Years, 12 in the Last 12 Months, Met" in body
    assert "From 1 April 2024, Counted From 18 November 2016" in body
    assert "<dt>Awaiting Countersignature</dt><dd>1 Entry</dd>" in body
    assert "Stabilator Trim Cable Replaced" in body
    assert "Awaiting Countersignature" in body
    assert "Add an Entry" not in body
    assert "Record the Countersignature" not in body
    planner = page(signed_in(trained.planner), "/training/licence/logbook/")
    assert "Add an Entry" in planner
    assert "Record the Countersignature" in planner


def test_the_export_follows_cap_741_collated_by_ata_chapter(trained: Sample) -> None:
    """REQ-718. Section 1.2, 1.3, then 3.1 by ATA chapter; the entry not yet signed is left out."""
    ellie = named(trained, "Ellie Ward")
    body = page(signed_in(trained.reader), f"/training/licence/logbook/{ellie.pk}/application/")
    order = [
        "Section 1.2, Record of Training",
        "Section 1.3, Employment Record",
        "Section 3.1, Signatories",
        "Section 3.1, Maintenance Experience",
        "ATA Chapter 05, Robin DR 400 series (Lycoming)",
        "ATA Chapter 28, Cessna/Reims-Cessna 172/F172 Series (Lycoming)",
        "ATA Chapter 32, Cessna/Reims-Cessna 172/F172 Series (Lycoming)",
        "ATA Chapter 61, Robin DR 400 series (Lycoming)",
        "ATA Chapter 74, Cessna/Reims-Cessna 152/F152 Series (Lycoming)",
        "ATA Chapter 85, Piper PA-28 Series (Lycoming)",
    ]
    places = [body.index(text) for text in order]
    assert places == sorted(places)
    assert "Part-66 B1.2 Module 1, Mathematics" in body
    assert "1 Entry Awaiting Countersignature Is Not Included" in body
    assert "Stabilator Trim Cable Replaced" not in body
    assert "Download the Entries as a CSV File" not in body


def test_the_csv_holds_the_countersigned_entries_and_needs_export(trained: Sample) -> None:
    """REQ-718. Read Only may not export (REQ-006); the values are neutralised (REQ-134)."""
    ellie = named(trained, "Ellie Ward")
    path = f"/training/licence/logbook/{ellie.pk}/application.csv"
    assert get(signed_in(trained.reader), path).status_code == 403
    response = get(signed_in(trained.planner), path)
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.content.decode())))
    assert rows[0][:3] == ["ATA Chapter", "Aircraft Type", "Activity Type"]
    assert [row[0] for row in rows[1:]] == ["05", "28", "32", "61", "74", "85"]
    assert rows[1][7:] == ["Chris Moore", "B1.2, UK.66.[Number]", "2026-11-02"]


# Roles and organisations (REQ-719)

WRITES = [
    "/training/licence/aims/add/",
    "/training/licence/categories-held/add/",
    "/training/licence/examinations/add/",
    "/training/licence/logbook/employment/add/",
    "/training/licence/logbook/entries/add/",
]


@pytest.mark.parametrize("path", WRITES)
def test_only_the_administrator_and_planning_and_records_record_licence_evidence(
    trained: Sample, path: str
) -> None:
    """REQ-719. Roles and Permissions: Record Licence Training Evidence."""
    for user in (trained.reader, trained.lucy, trained.reviewer):
        assert get(signed_in(user), path).status_code == 403, user.full_name
    for user in (trained.planner, trained.administrator):
        assert get(signed_in(user), path).status_code == 200, user.full_name


def test_a_row_action_is_refused_to_a_role_and_to_another_organisation(trained: Sample) -> None:
    """REQ-719, REQ-003. Countersigning needs the action; another organisation finds nothing."""
    with working_for(trained.ours.id, trained.reader.id):
        entry = ExperienceEntry.objects.get(countersigned_on__isnull=True)
    path = f"/training/licence/logbook/entries/{entry.pk}/countersign/"
    fields = {"countersigned_on": "2026-11-18", "supervision_confirmed": "on"}
    assert post(signed_in(trained.reader), path, **fields).status_code == 403
    assert post(signed_in(trained.stranger), path, **fields).status_code in (403, 404)
    assert post(signed_in(trained.planner), path, **fields).status_code == 302
    with working_for(trained.ours.id, trained.reader.id):
        entry.refresh_from_db()
    assert entry.countersigned_on == TODAY


def test_another_organisation_sees_none_of_the_licence_records(trained: Sample) -> None:
    """REQ-003. Row-level security: the stranger's pages are empty."""
    with working_for(trained.other.id, trained.stranger.id):
        assert not CategoryHeld.objects.exists()
        assert not ExperienceEntry.objects.exists()
    body = page(signed_in(trained.stranger), "/training/licence/")
    assert "Ellie Ward" not in body
    assert "No Licence Aims or Examinations Recorded" in body


def test_the_sample_is_added_once(trained: Sample) -> None:
    """REQ-730. A second start adds nothing."""
    assert sample_licensing.add(trained.ours, trained.administrator) == 0


def test_the_licence_tables_refuse_deletion(trained: Sample) -> None:
    """REQ-131. Nothing is deleted, whoever asks."""
    with working_for(trained.ours.id, trained.planner.id):
        for table in ("licensing_examinationattempt", "licensing_experienceentry"):
            with (
                pytest.raises(
                    DatabaseError, match=r"permission denied|never changed in place or deleted"
                ),
                transaction.atomic(),
                connection.cursor() as cursor,
            ):
                cursor.execute(f"DELETE FROM {table}")  # noqa: S608
