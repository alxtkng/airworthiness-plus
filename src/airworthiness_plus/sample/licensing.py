"""The licence training of the sample (design-system/SampleData.md, Licence Training).

Added once, through the services the pages use, to the marked Part-CAO
sample only. An organisation that already holds a licence aim, or lacks the
people of the sample, is left as it is. Every value marked Made Up in
SampleData.md is written here as it is there.
"""

from datetime import date, timedelta

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.session import working_for
from airworthiness_plus.licensing import services
from airworthiness_plus.licensing.models import (
    ActivityType,
    Examiner,
    LicenceAim,
    TaskProgramme,
    TypeCourse,
)
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_rules.licensing import Category, Route

PART_147 = "[Part-147 Organisation], UK.147.[Number]"
LICENCE = "UK.66.[Number]"
PA28 = "Piper PA-28 Series (Lycoming)"
DR400 = "Robin DR 400 series (Lycoming)"
C172 = "Cessna/Reims-Cessna 172/F172 Series (Lycoming)"
C152 = "Cessna/Reims-Cessna 152/F152 Series (Lycoming)"

# Module, day, multi-choice mark, essay mark. SampleData.md, Licence Training.
PASSED: tuple[tuple[str, date, int, int | None], ...] = (
    ("1", date(2023, 10, 12), 88, None),
    ("2", date(2023, 12, 7), 81, None),
    ("3", date(2024, 3, 15), 79, None),
    ("4", date(2024, 5, 20), 84, None),
    ("5", date(2024, 9, 9), 77, None),
    ("6", date(2024, 11, 18), 82, None),
    ("7A", date(2025, 3, 3), 86, 80),
    ("8", date(2025, 6, 12), 90, None),
    ("9A", date(2025, 9, 8), 85, 78),
    ("10", date(2025, 12, 1), 80, 82),
    ("16", date(2026, 5, 14), 83, None),
)

# Day, registration, type, chapter, task, job, activity, supervisor, countersigned.
ENTRIES: tuple[tuple[date, str, str, int, str, str, ActivityType, str, bool], ...] = (
    (date(2026, 3, 9), "G-EJKL", C152, 74, "Magneto Timing Check", "[Job Card]",
     ActivityType.TEST, "Chris Moore", True),
    (date(2026, 4, 21), "G-ABCD", PA28, 85, "Cylinder Compression Check", "[Job Card]",
     ActivityType.TEST, "Chris Moore", True),
    (date(2026, 5, 12), "G-BXYZ", C172, 32, "Main Wheel Brake Linings Replaced, Brakes Bled",
     "[Job Card]", ActivityType.REMOVAL, "Sam Patel", True),
    (date(2026, 6, 3), "G-BXYZ", C172, 28, "Fuel Contamination, Water Drain Check and Tank Flush",
     "[Job Card]", ActivityType.SERVICING, "Sam Patel", True),
    (date(2026, 11, 2), "G-CDEF", DR400, 5, "100-Hour Check", "WP-2026-043",
     ActivityType.TEST, "Chris Moore", True),
    (date(2026, 11, 4), "G-CDEF", DR400, 61, "Propeller Spinner Replaced", "WP-2026-043",
     ActivityType.REMOVAL, "Chris Moore", True),
    (date(2026, 11, 17), "G-DGHI", PA28, 27, "Stabilator Trim Cable Replaced", "WP-2026-046",
     ActivityType.REMOVAL, "Sam Patel", False),
)  # fmt: skip

HELD = (
    ("Chris Moore", "B1.2", date(2014, 6, 2)),
    ("Sam Patel", "B1.2", date(2019, 9, 9)),
    ("[Certifying Staff Name]", "L2", date(2021, 5, 3)),
)


def _people(*names: str) -> dict[str, Person] | None:
    found = {person.full_name: person for person in Person.objects.filter(full_name__in=names)}
    return found if len(found) == len(names) else None


def add(organisation: Organisation, administrator: User) -> int:
    """Add the licence training of the sample once; return how many records were added."""
    with working_for(organisation.pk, administrator.pk), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if organisation.approval_reference != "UK.CAO.[Number]":
            return 0
        people = _people("Ellie Ward", *(name for name, _, _ in HELD))
        if people is None:
            return 0
        count = 0
        if not LicenceAim.objects.exists():
            count += _add_examinations(people) + _add_logbook(people)
        if not TypeCourse.objects.exists():
            count += _add_courses(people)
        if not TaskProgramme.objects.exists():
            count += _add_task_logbook(people)
        return count


def _add_courses(people: dict[str, Person]) -> int:
    services.record_type_course(
        people["Ellie Ward"],
        type_rating=C172,
        category="B1.2",
        aircraft_group="Group 3",
        provider=PART_147,
        theory_starts_on=date(2026, 3, 9),
        theory_ends_on=date(2026, 3, 20),
        examination_on=date(2026, 3, 20),
        examination_mark=86,
        attendance_percent=100,
        practical_starts_on=date(2026, 4, 13),
        practical_ends_on=date(2026, 4, 24),
        practical_assessed_on=date(2026, 4, 24),
        practical_assessor="[Designated Assessor]",
        certificate_reference="[Reference]",
        certificate_on=date(2026, 4, 24),
    )
    services.record_type_course(
        people["Chris Moore"],
        type_rating="Grob G115/120 Series (Lycoming)",
        category="B1.2",
        aircraft_group="Group 3",
        provider=PART_147,
        theory_starts_on=date(2027, 1, 18),
        theory_ends_on=date(2027, 1, 22),
        practical_starts_on=date(2027, 1, 25),
        practical_ends_on=date(2027, 1, 29),
    )
    return 2


def _add_examinations(people: dict[str, Person]) -> int:
    ellie = people["Ellie Ward"]
    count = 0
    for name, category, since in HELD:
        services.record_category_held(
            people[name], category=category, licence_number=LICENCE, held_since=since
        )
        count += 1
    services.record_aim(ellie, category=Category.B1_2, route=Route.NONE)
    count += 1
    for module, on, multi_choice, essay in PASSED:
        authority = module == "10"
        services.record_attempt(
            ellie,
            category=Category.B1_2,
            module=module,
            sat_on=on,
            examiner=Examiner.AUTHORITY if authority else Examiner.PART_147,
            examining_organisation="" if authority else PART_147,
            multi_choice_mark=multi_choice,
            essay_mark=essay,
            certificate_reference="[Reference]",
        )
        count += 1
    for module, on, mark, retrained in (
        ("11B", date(2026, 10, 14), 71, False),
        ("11B", date(2026, 11, 25), None, True),
        ("17A", date(2026, 12, 9), None, False),
    ):
        services.record_attempt(
            ellie,
            category=Category.B1_2,
            module=module,
            sat_on=on,
            examiner=Examiner.PART_147,
            examining_organisation=PART_147,
            after_retraining=retrained,
            multi_choice_mark=mark,
        )
        count += 1
    return count


def _add_logbook(people: dict[str, Person]) -> int:
    ellie = people["Ellie Ward"]
    services.record_employment(
        ellie,
        employer="[Previous Employer]",
        position="Mechanic",
        duties="Light Aircraft Maintenance",
        aircraft_types="Piston Aeroplanes",
        first_day=date(2024, 4, 1),
        last_day=date(2024, 12, 31),
        on_operating_aircraft=True,
        recent_for=[Category.B1_2.value],
        confirmed_by="[Previous Employer Manager]",
        confirmed_by_position="Chief Engineer",
        confirmed_on=date(2024, 12, 31),
    )
    services.record_employment(
        ellie,
        employer="[Your Organisation]",
        position="Mechanic",
        duties="Scheduled Checks and Defect Rectification",
        aircraft_types=f"{PA28}; {C172}; {C152}; {DR400}",
        first_day=date(2025, 1, 6),
        last_day=None,
        on_operating_aircraft=True,
        recent_for=[Category.B1_2.value],
        confirmed_by="[Maintenance Manager]",
        confirmed_by_position="Maintenance Manager",
        confirmed_on=date(2026, 11, 3),
    )
    for on, registration, kind, chapter, task, job, activity, supervisor, signed in ENTRIES:
        entry = services.record_entry(
            ellie,
            done_on=on,
            aircraft_registration=registration,
            aircraft_type=kind,
            ata_chapter=chapter,
            job_number=job,
            task_detail=task,
            activity_type=activity,
            supervisor=people[supervisor],
        )
        if signed:
            services.countersign(entry, countersigned_on=on, supervision_confirmed=True)
    return 2 + len(ENTRIES)


def _add_task_logbook(people: dict[str, Person]) -> int:
    mentor = people["Sam Patel"]
    assessor = people["Chris Moore"]
    for person, role in ((mentor, "Mentor"), (assessor, "Assessor")):
        services.designate(
            person, role=role, designated_on=date(2026, 3, 2), reference="[Exposition Reference]"
        )
    programme = services.start_programme(
        people["Ellie Ward"],
        kind="On the Job Training",
        type_rating=C172,
        category="B1.2",
        reference="On the Job Training Programme, Issue 1",
        tasks_required=40,
        location="[Your Organisation], [Base]",
        mentor=mentor,
        assessor=assessor,
    )
    tasks = [
        (date(2026, 4, 7), "Engine Oil and Filter Changed"),
        (date(2026, 6, 16), "Flap Rigging Checked"),
        (date(2026, 11, 10), "Fuel Strainer Located and Inspected"),
        (date(2026, 11, 11), "Wheel Brakes Bled"),
        (date(2026, 11, 12), "Elevator Trim Rigged and Checked"),
        (date(2026, 11, 13), "100-Hour Inspection Items Checked"),
    ]
    # The board shows six of the 31 tasks. SampleData identifies the other 25 as made up.
    for index in range(25):
        day = date(2026, 3, 30) + timedelta(days=index * 224 // 24)
        tasks.append((day, f"Illustrative Programme Task {index + 1}"))
    for day, description in sorted(tasks):
        recorded = services.record_task(
            programme,
            done_on=day,
            aircraft_registration="G-BXYZ",
            task=description,
            job_card="[Job Card]",
            supervisor=mentor,
        )
        services.countersign_task(recorded, countersigned_on=day, supervision_confirmed=True)
    return 3 + len(tasks)
