"""What can be done with the licence route records (REQ-710 to REQ-719). Views check the role.

Every figure is worked out by ``airworthiness_rules.licensing``; this module
reads the records, checks what is asked against them and writes them.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.interface.formatting import long_date
from airworthiness_plus.interface.working import Working
from airworthiness_plus.licensing.models import (
    ActivityType,
    AircraftGroup,
    CategoryHeld,
    DesignationRole,
    EmploymentPeriod,
    ExaminationAttempt,
    Examiner,
    ExperienceEntry,
    FinalAssessment,
    LicenceAim,
    ProgrammeKind,
    TaskProgramme,
    TaskRecord,
    TrainingDesignation,
    TrainingRules,
    TypeCourse,
    TypeExamination,
)
from airworthiness_plus.people.models import Person, StaffGroup
from airworthiness_rules import licensing as rules
from airworthiness_rules.dates import add_days
from airworthiness_rules.licensing import Category, Route


class RefusedError(ValueError):
    """What was asked for does not agree with the records or the rules."""


def today() -> date:
    """Return today in the United Kingdom, as every page counts from it."""
    return aircraft_services.today()


def _locked(person: Person) -> Person:
    return Person.objects.select_for_update().get(pk=person.pk)


# Aims and categories held (REQ-710, REQ-711)


@transaction.atomic
def record_aim(person: Person, *, category: Category, route: Route) -> LicenceAim:
    """Record that a person works toward a category, by a route of 66.A.30(a).

    Recorded again for the same category, the route is changed; the history
    keeps the route before.
    """
    person = _locked(person)
    if person.left_on is not None:
        raise RefusedError("This Person Has Left the Organisation")
    aim = LicenceAim.objects.filter(person=person, category=category).first()
    if aim is None:
        return LicenceAim.objects.create(
            organisation_id=person.organisation_id, person=person, category=category, route=route
        )
    aim.route = route
    aim.save(update_fields=["route"])
    return aim


@transaction.atomic
def record_category_held(
    person: Person, *, category: str, licence_number: str, held_since: date
) -> CategoryHeld:
    """Record a category of a Part-66 licence a person holds."""
    person = _locked(person)
    licence_number = licence_number.strip()
    if not licence_number:
        raise RefusedError("Give the Licence Number")
    if held_since > today():
        raise RefusedError("A Category Held Cannot Be Held From a Day Still to Come")
    if CategoryHeld.objects.filter(person=person, category=category).exists():
        raise RefusedError("This Category Is Already Recorded for This Person")
    return CategoryHeld.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        category=category,
        licence_number=licence_number,
        held_since=held_since,
    )


def licence_text(person: Person, on: date | None = None) -> str:
    """Write the categories a person holds, as on ``on``: B1.2, UK.66.[Number]."""
    held = [
        one
        for one in CategoryHeld.objects.filter(person=person)
        if on is None or one.held_since <= on
    ]
    numbers: dict[str, list[str]] = defaultdict(list)
    for one in held:
        numbers[one.licence_number].append(one.category)
    return "; ".join(f"{', '.join(categories)}, {number}" for number, categories in numbers.items())


# Basic examinations (REQ-712, REQ-713)


def _sittings(attempts: Iterable[ExaminationAttempt]) -> list[rules.Sitting]:
    return [
        rules.Sitting(
            attempt.sat_on,
            multi_choice=attempt.multi_choice_mark,
            essay=attempt.essay_mark,
            after_retraining=attempt.after_retraining,
        )
        for attempt in attempts
        if not attempt.booked
    ]


def _check_marks(module: str, multi_choice: int | None, essay: int | None) -> None:
    if essay is not None and not rules.essay_required(module):
        raise RefusedError(f"Module {module} Has No Essay Questions")
    for mark in (multi_choice, essay):
        if mark is not None and not 0 <= mark <= 100:
            raise RefusedError("A Mark Is a Percentage From 0 to 100")


def _check_day(
    earlier: Iterable[ExaminationAttempt], on: date, *, after_retraining: bool, module: str
) -> None:
    try:
        rules.check_day(_sittings(earlier), on, after_retraining=after_retraining, module=module)
    except rules.AttemptRefusedError as error:
        raise RefusedError(str(error)) from error


@transaction.atomic
def record_attempt(
    person: Person,
    *,
    category: Category,
    module: str,
    sat_on: date,
    examiner: Examiner,
    examining_organisation: str = "",
    after_retraining: bool = False,
    multi_choice_mark: int | None = None,
    essay_mark: int | None = None,
    certificate_reference: str = "",
) -> ExaminationAttempt:
    """Record an attempt at a module, with its result, or book one with none (REQ-712)."""
    person = _locked(person)
    if module not in rules.modules_for(category):
        raise RefusedError(f"Module {module} Is Not a Module of {category}")
    examining_organisation = examining_organisation.strip()
    if examiner == Examiner.PART_147 and not examining_organisation:
        raise RefusedError("Give the Part-147 Organisation and Its Approval")
    if examiner == Examiner.AUTHORITY:
        examining_organisation = ""
    _check_marks(module, multi_choice_mark, essay_mark)
    sat = multi_choice_mark is not None or essay_mark is not None
    if sat and sat_on > today():
        raise RefusedError("A Result Cannot Be Recorded for a Day Still to Come")
    earlier = ExaminationAttempt.objects.filter(person=person, category=category, module=module)
    if earlier.filter(sat_on=sat_on).exists():
        raise RefusedError("An Attempt at This Module Is Already Recorded on This Day")
    _check_day(earlier, sat_on, after_retraining=after_retraining, module=module)
    return ExaminationAttempt.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        category=category,
        module=module,
        sat_on=sat_on,
        examiner=examiner,
        examining_organisation=examining_organisation,
        after_retraining=after_retraining,
        multi_choice_mark=multi_choice_mark,
        essay_mark=essay_mark,
        certificate_reference=certificate_reference.strip(),
    )


@transaction.atomic
def record_result(
    attempt: ExaminationAttempt,
    *,
    multi_choice_mark: int | None,
    essay_mark: int | None,
    certificate_reference: str = "",
) -> ExaminationAttempt:
    """Record the result of a booked attempt once its day has come (REQ-712)."""
    _locked(attempt.person)
    attempt = ExaminationAttempt.objects.select_for_update().get(pk=attempt.pk)
    if not attempt.booked:
        raise RefusedError("The Result of This Attempt Is Already Recorded")
    if multi_choice_mark is None and essay_mark is None:
        raise RefusedError("Give the Mark of at Least One Part")
    if attempt.sat_on > today():
        raise RefusedError("A Result Cannot Be Recorded for a Day Still to Come")
    _check_marks(attempt.module, multi_choice_mark, essay_mark)
    earlier = ExaminationAttempt.objects.filter(
        person=attempt.person, category=attempt.category, module=attempt.module
    ).exclude(pk=attempt.pk)
    _check_day(
        earlier, attempt.sat_on, after_retraining=attempt.after_retraining, module=attempt.module
    )
    attempt.multi_choice_mark = multi_choice_mark
    attempt.essay_mark = essay_mark
    attempt.certificate_reference = certificate_reference.strip()
    attempt.save(update_fields=["multi_choice_mark", "essay_mark", "certificate_reference"])
    return attempt


@dataclass(frozen=True)
class ModuleLine:
    """One module of one category for one person, as the Basic Examinations page shows it."""

    module: str
    subject: str
    attempts: tuple[ExaminationAttempt, ...]
    result: rules.ModuleResult
    used_for_licence: bool
    today: date

    @property
    def essay(self) -> bool:
        return rules.essay_required(self.module)

    @property
    def latest(self) -> ExaminationAttempt | None:
        return self.attempts[-1] if self.attempts else None

    @property
    def booking(self) -> ExaminationAttempt | None:
        later = [one for one in self.attempts if one.booked]
        return later[-1] if later else None

    @property
    def certificate(self) -> str:
        for attempt in reversed(self.attempts):
            if attempt.certificate_reference:
                return attempt.certificate_reference
        return ""

    @property
    def usable_until_text(self) -> str:
        if not self.result.passed or self.result.counts_from is None:
            return ""
        if self.used_for_licence:
            return "Used for Licence Issue, No Time Limit"
        return long_date(rules.module_usable_until(self.result.counts_from))

    @property
    def status(self) -> str:
        if self.result.passed:
            if not self.used_for_licence and not rules.usable_on(
                self.result, self.today, used_for_issued_licence=False
            ):
                return "Passed, No Longer Usable"
            return "Passed"
        if self.booking is not None:
            if self.booking.sat_on <= self.today:
                return "Result Not Recorded"
            return "Booked"
        if self.result.retake_from is not None:
            return "Failed"
        return "Not Sat"

    @property
    def result_text(self) -> str:
        """The marks of the passing parts, or of the latest attempt."""
        sat = [one for one in self.attempts if not one.booked]
        if not sat:
            return ""
        marks = []
        for label, part in (("Multi-Choice", "multi_choice_mark"), ("Essay", "essay_mark")):
            values = [getattr(one, part) for one in sat if getattr(one, part) is not None]
            if values:
                passing = [value for value in values if value >= rules.PASS_MARK]
                marks.append(f"{label} {(passing or values)[-1]}%")
        return ", ".join(marks)

    @property
    def next_text(self) -> str:
        """When the module may be sat again, as Appendix II 1.11 and 1.13 give it."""
        result = self.result
        if result.passed or result.retake_from is None:
            return ""
        if result.attempts_in_set == 0:
            return f"Next Set of Attempts From {long_date(result.retake_from)}"
        text = (
            f"Attempt {result.attempts_in_set} of {rules.ATTEMPTS_IN_A_SET} in Its Set, "
            f"Again From {long_date(result.retake_from)}"
        )
        if result.retake_after_retraining_from is not None:
            text += (
                f", or {long_date(result.retake_after_retraining_from)} After Part-147 Retraining"
            )
        return text

    @property
    def working(self) -> Working | None:
        result = self.result
        if not result.passed or result.counts_from is None:
            return None
        if self.used_for_licence:
            return Working(
                "How Long the Pass Can Be Used",
                "No Time Limit",
                "A module passed as part of a category already issued is not limited",
                (("Passed", long_date(result.counts_from)),),
                "Appendix II to Part-66, 1.12",
            )
        return Working(
            "How Long the Pass Can Be Used",
            long_date(rules.module_usable_until(result.counts_from)),
            "Passed within 10 years before the application, from the earlier part passed",
            (
                ("Counted From", long_date(result.counts_from)),
                ("Passed", long_date(result.passed_on or result.counts_from)),
                ("Years", str(rules.MODULE_YEARS)),
            ),
            "66.A.25(d); Appendix II to Part-66, 1.9, 1.12",
        )


@dataclass(frozen=True)
class ExaminationSection:
    """One person working toward one category, module by module."""

    person: Person
    category: Category
    lines: tuple[ModuleLine, ...]

    @property
    def passed(self) -> int:
        return sum(line.result.passed for line in self.lines)


def _used_for_licence(
    held: Sequence[CategoryHeld], category: str, counts_from: date | None
) -> bool:
    return counts_from is not None and any(
        one.category == category and one.held_since >= counts_from for one in held
    )


def examination_sections(today: date | None = None) -> list[ExaminationSection]:
    """Every category a person works toward, or has sat a module of (REQ-713)."""
    today = today or aircraft_services.today()
    attempts: dict[tuple[object, str], list[ExaminationAttempt]] = defaultdict(list)
    people: dict[object, Person] = {}
    for attempt in ExaminationAttempt.objects.select_related("person").order_by("sat_on", "id"):
        attempts[(attempt.person_id, attempt.category)].append(attempt)
        people[attempt.person_id] = attempt.person
    keys = set(attempts)
    for aim in LicenceAim.objects.select_related("person"):
        keys.add((aim.person_id, aim.category))
        people[aim.person_id] = aim.person
    held: dict[object, list[CategoryHeld]] = defaultdict(list)
    for one in CategoryHeld.objects.all():
        held[one.person_id].append(one)
    sections = []
    for person_id, category in sorted(
        keys, key=lambda key: (people[key[0]].full_name, str(key[1]))
    ):
        lines = []
        for module in rules.modules_for(Category(category)):
            own = tuple(one for one in attempts[(person_id, category)] if one.module == module)
            result = rules.module_result(_sittings(own), module=module)
            lines.append(
                ModuleLine(
                    module,
                    rules.SUBJECTS[module],
                    own,
                    result,
                    _used_for_licence(held[person_id], category, result.counts_from),
                    today,
                )
            )
        sections.append(ExaminationSection(people[person_id], Category(category), tuple(lines)))
    return sections


# Basic experience (REQ-714 to REQ-718)


@transaction.atomic
def record_employment(
    person: Person,
    *,
    employer: str,
    position: str,
    duties: str,
    aircraft_types: str,
    first_day: date,
    last_day: date | None,
    on_operating_aircraft: bool,
    recent_for: Sequence[str],
    confirmed_by: str = "",
    confirmed_by_position: str = "",
    confirmed_on: date | None = None,
) -> EmploymentPeriod:
    """Record one employer of the CAP 741 Employment Record (REQ-714)."""
    person = _locked(person)
    now = today()
    if first_day > now or (last_day is not None and last_day > now):
        raise RefusedError("Employment Is Recorded Up to Today, Not Beyond")
    if last_day is not None and last_day < first_day:
        raise RefusedError("The Last Day Is On or After the First")
    period = EmploymentPeriod(
        organisation_id=person.organisation_id,
        person=person,
        employer=employer.strip(),
        position=position.strip(),
        duties=duties.strip(),
        aircraft_types=aircraft_types.strip(),
        first_day=first_day,
        last_day=last_day,
        on_operating_aircraft=on_operating_aircraft,
        recent_for=sorted(set(recent_for)),
    )
    _confirm(period, confirmed_by, confirmed_by_position, confirmed_on, now)
    period.save()
    return period


def _confirm(
    period: EmploymentPeriod,
    confirmed_by: str,
    position: str,
    confirmed_on: date | None,
    today: date,
) -> None:
    confirmed_by, position = confirmed_by.strip(), position.strip()
    if not (confirmed_by or position or confirmed_on):
        return
    if not (confirmed_by and position and confirmed_on):
        raise RefusedError("Give Who Confirmed the Employment, Their Position and the Day")
    if confirmed_on < period.first_day or confirmed_on > today:
        raise RefusedError("The Employment Is Confirmed After It Began and Not After Today")
    period.confirmed_by, period.confirmed_by_position = confirmed_by, position
    period.confirmed_on = confirmed_on


@transaction.atomic
def confirm_employment(
    period: EmploymentPeriod, *, confirmed_by: str, confirmed_by_position: str, confirmed_on: date
) -> EmploymentPeriod:
    """Record the employer's confirmation of a period, once (REQ-714)."""
    period = EmploymentPeriod.objects.select_for_update().get(pk=period.pk)
    if period.confirmed:
        raise RefusedError("This Employment Is Already Confirmed")
    _confirm(period, confirmed_by, confirmed_by_position, confirmed_on, today())
    period.save(update_fields=["confirmed_by", "confirmed_by_position", "confirmed_on"])
    return period


@transaction.atomic
def end_employment(period: EmploymentPeriod, *, last_day: date) -> EmploymentPeriod:
    """Give the last day of a period that was continuing (REQ-714)."""
    period = EmploymentPeriod.objects.select_for_update().get(pk=period.pk)
    if period.last_day is not None:
        raise RefusedError("This Employment Already Has Its Last Day")
    if last_day < period.first_day or last_day > today():
        raise RefusedError("The Last Day Is On or After the First and Not After Today")
    period.last_day = last_day
    period.save(update_fields=["last_day"])
    return period


def supervisor_refusal(supervisor: Person, holder: Person, on: date) -> str:
    """Return why ``supervisor`` cannot be the task supervisor on ``on``, or nothing.

    CAP 741, Section 1.1: a licensed engineer authorised for the type, who
    personally supervised the task. The system checks what it holds: a
    person of the certifying staff, there on the day, holding a category of
    a Part-66 licence; and never the holder themselves.
    """
    if supervisor.pk == holder.pk:
        return "The Logbook Holder May Not Certify Their Own Entries"
    if supervisor.staff_group != StaffGroup.CERTIFYING:
        return f"{supervisor.full_name} Is Not Recorded as Certifying Staff"
    if supervisor.joined_on is not None and supervisor.joined_on > on:
        return f"{supervisor.full_name} Had Not Joined by {long_date(on)}"
    if supervisor.left_on is not None and supervisor.left_on < on:
        return f"{supervisor.full_name} Had Left by {long_date(on)}"
    if not any(one.held_since <= on for one in CategoryHeld.objects.filter(person=supervisor)):
        return f"No Part-66 Category Is Recorded for {supervisor.full_name} on {long_date(on)}"
    return ""


@transaction.atomic
def record_entry(
    person: Person,
    *,
    done_on: date,
    aircraft_registration: str,
    aircraft_type: str,
    ata_chapter: int,
    job_number: str,
    task_detail: str,
    activity_type: ActivityType,
    supervisor: Person,
) -> ExperienceEntry:
    """Record one task of the logbook, to be countersigned by its supervisor (REQ-715)."""
    person = _locked(person)
    if done_on > today():
        raise RefusedError("A Task Is Recorded Once It Is Done")
    if not 1 <= ata_chapter <= 99:
        raise RefusedError("The ATA Chapter Is From 1 to 99")
    refusal = supervisor_refusal(supervisor, person, done_on)
    if refusal:
        raise RefusedError(refusal)
    return ExperienceEntry.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        done_on=done_on,
        aircraft_registration=aircraft_registration.strip().upper(),
        aircraft_type=aircraft_type.strip(),
        ata_chapter=ata_chapter,
        job_number=job_number.strip(),
        task_detail=task_detail.strip(),
        activity_type=activity_type,
        supervisor=supervisor,
        supervisor_name=supervisor.full_name,
        supervisor_licence=licence_text(supervisor, done_on),
    )


@transaction.atomic
def countersign(
    entry: ExperienceEntry, *, countersigned_on: date, supervision_confirmed: bool
) -> ExperienceEntry:
    """Record the supervisor's countersignature of an entry, once (REQ-716)."""
    entry = ExperienceEntry.objects.select_for_update().get(pk=entry.pk)
    if entry.countersigned_on is not None:
        raise RefusedError("This Entry Is Already Countersigned")
    if not supervision_confirmed:
        raise RefusedError(
            "Confirm the Supervisor Personally Supervised the Task and Signed for It"
        )
    if countersigned_on < entry.done_on or countersigned_on > today():
        raise RefusedError("The Countersignature Is On or After the Task and Not After Today")
    entry.countersigned_on = countersigned_on
    entry.save(update_fields=["countersigned_on"])
    return entry


@dataclass(frozen=True)
class ExperienceSection:
    """One person's basic experience toward one category, as of today (REQ-717)."""

    person: Person
    aim: LicenceAim | None
    assessed: rules.Experience | None
    complete_on: date | None
    entries: tuple[ExperienceEntry, ...]
    employment: tuple[EmploymentPeriod, ...]
    today: date
    awaiting: tuple[ExperienceEntry, ...] = field(default=())

    @property
    def unconfirmed(self) -> tuple[EmploymentPeriod, ...]:
        return tuple(period for period in self.employment if not period.confirmed)

    @property
    def working(self) -> Working | None:
        if self.assessed is None or self.aim is None:
            return None
        found = self.assessed
        return Working(
            "How the Experience Was Counted",
            f"{found.months} of {found.required_months} Months",
            "Complete calendar months of confirmed employment on operating aircraft, "
            "overlaps once, within the 10 years before",
            (
                ("Counted to", long_date(add_days(self.today, -1))),
                ("Counted From", long_date(found.window_from)),
                ("Route", self.aim.route),
                ("Left Out, Older Than 10 Years", f"{found.left_out} Months"),
                ("Recent, Within 7 Years", f"{found.recent_months} Months"),
                ("Recent, Within 12 Months", f"{found.recent_in_last_year} Months"),
            ),
            "66.A.30(a), (d), (f); AMC 66.A.30(d)",
        )


def _recent_periods(person: Person, category: str, today: date) -> list[rules.Period]:
    found = []
    for period in EmploymentPeriod.objects.filter(person=person):
        if not (period.confirmed and period.on_operating_aircraft):
            continue
        last = period.last_day or add_days(today, -1)
        if last < period.first_day:
            continue
        found.append(rules.Period(period.first_day, last, category in period.recent_for))
    return found


def experience_sections(today: date | None = None) -> list[ExperienceSection]:
    """Everyone with an aim, an employment period or a logbook entry (REQ-717)."""
    today = today or aircraft_services.today()
    people = {
        person.pk: person
        for person in Person.objects.filter(
            pk__in=set(LicenceAim.objects.values_list("person_id", flat=True))
            | set(EmploymentPeriod.objects.values_list("person_id", flat=True))
            | set(ExperienceEntry.objects.values_list("person_id", flat=True))
        )
    }
    sections = []
    for person in sorted(people.values(), key=lambda one: (one.full_name, one.pk)):
        entries = tuple(ExperienceEntry.objects.filter(person=person).select_related("supervisor"))
        employment = tuple(EmploymentPeriod.objects.filter(person=person))
        aims: list[LicenceAim | None] = [*LicenceAim.objects.filter(person=person)] or [None]
        for aim in aims:
            assessed = complete_on = None
            if aim is not None:
                category, route = Category(aim.category), Route(aim.route)
                periods = _recent_periods(person, aim.category, today)
                assessed = rules.experience(
                    periods, category=category, route=route, application_on=today
                )
                ongoing = [
                    period
                    for period in employment
                    if period.last_day is None and period.confirmed and period.on_operating_aircraft
                ]
                if ongoing and not assessed.meets_duration:
                    first = min(period.first_day for period in ongoing)
                    others = [p for p in periods if p.first != first]
                    complete_on = rules.experience_complete_on(
                        others, category=category, route=route, ongoing_from=first
                    )
            sections.append(
                ExperienceSection(
                    person,
                    aim,
                    assessed,
                    complete_on,
                    entries,
                    employment,
                    today,
                    tuple(entry for entry in entries if entry.countersigned_on is None),
                )
            )
    return sections


@dataclass(frozen=True)
class Signatory:
    """One supervisor of the CAP 741 signatory page."""

    name: str
    licence: str


@dataclass(frozen=True)
class ChapterPage:
    """One CAP 741 Section 3.1 page: one ATA chapter and one aircraft type."""

    chapter: int
    aircraft_type: str
    entries: tuple[ExperienceEntry, ...]

    @property
    def chapter_text(self) -> str:
        return f"{self.chapter:02d}"


@dataclass(frozen=True)
class TrainingLine:
    """One line of the CAP 741 Record of Training, Section 1.2."""

    training: str
    organisation: str
    first: date
    last: date
    result: str


@dataclass(frozen=True)
class ApplicationLogbook:
    """The logbook in the order of CAP 741, for a licence application (REQ-718)."""

    person: Person
    training: tuple[TrainingLine, ...]
    employment: tuple[EmploymentPeriod, ...]
    signatories: tuple[Signatory, ...]
    pages: tuple[ChapterPage, ...]
    awaiting: int


def application_logbook(person: Person) -> ApplicationLogbook:
    """Put a person's records in the order of CAP 741 (REQ-718).

    Section 1.2, Record of Training, from the modules passed; Section 1.3,
    Employment Record; Section 3.1, the signatory page and the maintenance
    experience, one page for each ATA chapter and aircraft type, collated
    by ATA chapter, as the Civil Aviation Authority asks for a basic licence.
    Only countersigned entries are put on the pages.
    """
    training = []
    for section in examination_sections():
        if section.person.pk != person.pk:
            continue
        for line in section.lines:
            if not line.result.passed or line.result.passed_on is None:
                continue
            sat = [one for one in line.attempts if not one.booked]
            training.append(
                TrainingLine(
                    f"Part-66 {section.category} Module {line.module}, {line.subject}",
                    sat[-1].examining_organisation or str(Examiner.AUTHORITY),
                    sat[0].sat_on,
                    line.result.passed_on,
                    f"Passed, {line.result_text}",
                )
            )
    for course in TypeCourse.objects.filter(person=person, certificate_on__isnull=False):
        if course.certificate_on is not None:
            training.append(
                TrainingLine(
                    course.type_rating,
                    course.provider,
                    course.theory_starts_on,
                    course.certificate_on,
                    f"Certificate of Recognition {course.certificate_reference}",
                )
            )
    entries = [
        entry
        for entry in ExperienceEntry.objects.filter(person=person)
        if entry.countersigned_on is not None
    ]
    grouped: dict[tuple[int, str], list[ExperienceEntry]] = defaultdict(list)
    for entry in entries:
        grouped[(entry.ata_chapter, entry.aircraft_type)].append(entry)
    pages = tuple(
        ChapterPage(chapter, aircraft_type, tuple(sorted(found, key=lambda e: (e.done_on, e.pk))))
        for (chapter, aircraft_type), found in sorted(grouped.items())
    )
    signatories = sorted(
        {Signatory(entry.supervisor_name, entry.supervisor_licence) for entry in entries},
        key=lambda one: one.name,
    )
    return ApplicationLogbook(
        person,
        tuple(sorted(training, key=lambda line: line.last)),
        tuple(
            sorted(
                EmploymentPeriod.objects.filter(person=person), key=lambda period: period.first_day
            )
        ),
        tuple(signatories),
        pages,
        ExperienceEntry.objects.filter(person=person, countersigned_on__isnull=True).count(),
    )


# Type training (REQ-720 to REQ-723)

ATTENDANCE_FLOOR = 90  # AMC to point 3.1(d) of Appendix III, (j)


def _check_course(course: TypeCourse, now: date) -> None:
    """Refuse a type course whose elements are out of order or cannot be so."""
    for day in (
        course.examination_on,
        course.practical_assessed_on,
        course.certificate_on,
    ):
        if day is not None and day > now:
            raise RefusedError("A Result Is Recorded Once Its Day Has Come")
    if course.theory_ends_on < course.theory_starts_on:
        raise RefusedError("The Theory Ends On or After Its First Day")
    if course.examination_on is not None and course.examination_on < course.theory_ends_on:
        raise RefusedError("The Examination Follows the Theory")
    if course.practical_starts_on is not None:
        if course.practical_starts_on < course.theory_starts_on:
            raise RefusedError(
                "The Practical Element Is Not Before the Theory "
                "(AMC to Section 1 of Appendix III, 2)"
            )
        if course.practical_ends_on is not None and course.practical_ends_on < (
            course.practical_starts_on
        ):
            raise RefusedError("The Practical Element Ends On or After Its First Day")
    elif course.practical_ends_on is not None or course.practical_assessed_on is not None:
        raise RefusedError("Give the First Day of the Practical Element")
    if course.practical_assessed_on and (
        course.practical_ends_on is None or course.practical_assessed_on < course.practical_ends_on
    ):
        raise RefusedError("The Practical Assessment Follows the Practical Training")
    if course.certificate_on and any(
        day and course.certificate_on < day
        for day in (course.examination_on, course.practical_assessed_on)
    ):
        raise RefusedError("The Certificate Follows the Examination and Any Practical Assessment")
    if course.examination_mark is not None and course.examination_on is None:
        raise RefusedError("Give the Day of the Examination With Its Mark")
    if course.certificate_reference or course.certificate_on:
        _check_certificate(course)


def _check_certificate(course: TypeCourse) -> None:
    if not (course.certificate_reference and course.certificate_on):
        raise RefusedError("Give the Certificate of Recognition and the Day It Was Issued")
    if course.examination_mark is None or course.examination_mark < rules.PASS_MARK:
        raise RefusedError("A Certificate Follows an Examination Passed at 75% or More")
    if course.attendance_percent is None or course.attendance_percent < ATTENDANCE_FLOOR:
        raise RefusedError(
            "No Certificate Is Issued Below the Minimum Attendance of 90% (Appendix III, 3.1(d))"
        )
    if course.category != "C" and not (
        course.practical_assessed_on and course.practical_assessor.strip()
    ):
        raise RefusedError(
            "A Certificate Follows the Practical Assessment by a Designated Assessor"
        )


_COURSE_FIELDS = (
    "attendance_percent",
    "examination_on",
    "examination_mark",
    "practical_starts_on",
    "practical_ends_on",
    "practical_assessed_on",
    "practical_assessor",
    "certificate_reference",
    "certificate_on",
)


@transaction.atomic
def record_type_course(
    person: Person,
    *,
    type_rating: str,
    category: str,
    aircraft_group: str,
    provider: str,
    theory_starts_on: date,
    theory_ends_on: date,
    **results: object,
) -> TypeCourse:
    """Record a type course when it is booked, with any results already known (REQ-720)."""
    person = _locked(person)
    course = TypeCourse(
        organisation_id=person.organisation_id,
        person=person,
        type_rating=type_rating.strip(),
        category=category,
        aircraft_group=aircraft_group,
        provider=provider.strip(),
        theory_starts_on=theory_starts_on,
        theory_ends_on=theory_ends_on,
    )
    for name in _COURSE_FIELDS:
        if name in results:
            value = results[name]
            setattr(course, name, value.strip() if isinstance(value, str) else value)
    _check_course(course, today())
    course.save()
    return course


@transaction.atomic
def record_course_results(course: TypeCourse, **results: object) -> TypeCourse:
    """Add the results of a type course as they come; nothing after its certificate (REQ-720)."""
    course = TypeCourse.objects.select_for_update().get(pk=course.pk)
    if course.certificate_on is not None:
        raise RefusedError("This Course Has Its Certificate and Is Not Changed")
    for name in _COURSE_FIELDS:
        if name in results:
            value = results[name]
            setattr(course, name, value.strip() if isinstance(value, str) else value)
    _check_course(course, today())
    course.save()
    return course


def course_status(course: TypeCourse, on: date) -> str:
    """Where a type course stands on ``on`` (REQ-723)."""
    if course.certificate_on is not None:
        return "Complete"
    if course.theory_starts_on > on:
        return "Booked"
    if course.examination_mark is not None and course.examination_mark < rules.PASS_MARK:
        return "Examination Failed"
    if course.practical_assessed_on is not None:
        return "Practical Assessed"
    if course.practical_starts_on is not None and course.practical_starts_on <= on:
        return "Practical in Progress"
    if course.examination_mark is not None:
        return "Theory Complete"
    return "Theory in Progress"


def _programme_for(course: TypeCourse | TypeExamination, kind: str) -> TaskProgramme | None:
    return (
        TaskProgramme.objects.filter(
            person_id=course.person_id,
            kind=kind,
            type_rating=course.type_rating,
            category=course.category,
        )
        .order_by("-attempt_number")
        .first()
    )


def _first_task(programme: TaskProgramme | None) -> date | None:
    if programme is None:
        return None
    first = programme.tasks.order_by("done_on").first()
    return first.done_on if first is not None else None


@dataclass(frozen=True)
class CourseLine:
    """One type course as Type Training shows it (REQ-723)."""

    course: TypeCourse
    status: str
    apply_by: date | None
    starts: tuple[tuple[str, date], ...]

    @property
    def working(self) -> Working | None:
        if self.apply_by is None:
            return None
        return Working(
            "How the Day to Apply By Was Calculated",
            long_date(self.apply_by),
            "Each element started within the 3 years before the application: "
            "3 years from the earliest start",
            tuple((label, long_date(day)) for label, day in self.starts),
            "Appendix III to Part-66, 1(a)(iv), 1(b)(v), Section 6",
        )


def course_lines(on: date | None = None) -> list[CourseLine]:
    """Every type course, with the day the type rating must be applied for by (REQ-707)."""
    on = on or today()
    lines = []
    for course in TypeCourse.objects.select_related("person"):
        starts: list[tuple[str, date]] = []
        if course.theory_starts_on <= on:
            starts.append(("Theory Started", course.theory_starts_on))
        if course.practical_starts_on is not None and course.practical_starts_on <= on:
            starts.append(("Practical Started", course.practical_starts_on))
        first = _first_task(_programme_for(course, ProgrammeKind.ON_THE_JOB))
        if first is not None:
            starts.append(("On the Job Training Started", first))
        lines.append(
            CourseLine(
                course,
                course_status(course, on),
                rules.apply_by(*(day for _, day in starts)) if starts else None,
                tuple(starts),
            )
        )
    return lines


@transaction.atomic
def record_type_examination(
    person: Person,
    *,
    type_rating: str,
    category: str,
    aircraft_group: str,
    sat_on: date,
    examiner: Examiner,
    examining_organisation: str,
    examiner_independent: bool,
    passed: bool,
    report_reference: str,
) -> TypeExamination:
    """Record a type examination taken in place of type training (REQ-722)."""
    person = _locked(person)
    if aircraft_group not in (AircraftGroup.GROUP_2, AircraftGroup.GROUP_3):
        raise RefusedError("A Type Examination Takes the Place of Type Training for Group 2 or 3")
    if not examiner_independent:
        raise RefusedError(
            "The Examiner Was Not Involved in the Applicant's Training (Appendix III, 5(h)3)"
        )
    if sat_on > today():
        raise RefusedError("A Result Is Recorded Once Its Day Has Come")
    examining_organisation = examining_organisation.strip()
    if examiner == Examiner.PART_147 and not examining_organisation:
        raise RefusedError("Give the Part-147 Organisation and Its Approval")
    if not report_reference.strip():
        raise RefusedError("Give the Examiner's Signed Report (Appendix III, 5(i))")
    type_rating = type_rating.strip()
    attempts = list(
        TypeExamination.objects.filter(person=person, type_rating=type_rating, category=category)
        .order_by("sat_on")
        .values_list("sat_on", "passed")
    )
    if any(day == sat_on for day, _ in attempts):
        raise RefusedError("A Type Examination Is Already Recorded on This Day")
    history: list[tuple[date, bool]] = []
    for day, result in sorted([*attempts, (sat_on, passed)]):
        if history and history[-1][1]:
            raise RefusedError("This Type Examination Is Already Passed")
        next_from = rules.type_examination_next(history)
        if next_from is not None and day < next_from:
            raise RefusedError(
                f"The Next Attempt Is From {long_date(next_from)} (Appendix III, 5(h)1)"
            )
        history.append((day, result))
    return TypeExamination.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        type_rating=type_rating,
        category=category,
        aircraft_group=aircraft_group,
        sat_on=sat_on,
        examiner=examiner,
        examining_organisation="" if examiner == Examiner.AUTHORITY else examining_organisation,
        passed=passed,
        report_reference=report_reference.strip(),
    )


@dataclass(frozen=True)
class TypeExaminationLine:
    """One type rating taken by the type examination route (REQ-722, REQ-723)."""

    examinations: tuple[TypeExamination, ...]
    programme: TaskProgramme | None
    apply_by: date | None
    next_from: date | None

    @property
    def latest(self) -> TypeExamination:
        return self.examinations[-1]

    @property
    def status(self) -> str:
        if any(one.passed for one in self.examinations):
            return "Examination Passed"
        return "Examination Failed"


def type_examination_lines() -> list[TypeExaminationLine]:
    """Every type rating sought by type examination and practical experience (REQ-723)."""
    grouped: dict[tuple[object, str, str], list[TypeExamination]] = defaultdict(list)
    for one in TypeExamination.objects.select_related("person").order_by("sat_on", "id"):
        grouped[(one.person_id, one.type_rating, one.category)].append(one)
    lines = []
    for found in grouped.values():
        programme = _programme_for(found[0], ProgrammeKind.PRACTICAL)
        passed = [one.sat_on for one in found if one.passed]
        starts = [*passed]
        first = _first_task(programme)
        if first is not None:
            starts.append(first)
        lines.append(
            TypeExaminationLine(
                tuple(found),
                programme,
                rules.apply_by(*starts) if passed else None,
                rules.type_examination_next([(one.sat_on, one.passed) for one in found]),
            )
        )
    return sorted(lines, key=lambda line: (line.latest.person.full_name, line.latest.type_rating))


# On the job training (REQ-724 to REQ-729)


def training_rules(organisation_id: uuid.UUID) -> TrainingRules:
    """Return the organisation's rules, or the board's defaults if none are recorded."""
    found = TrainingRules.objects.filter(organisation_id=organisation_id).first()
    return found or TrainingRules(organisation_id=organisation_id)


@transaction.atomic
def set_training_rules(organisation_id: uuid.UUID, **values: object) -> TrainingRules:
    """Change the organisation's rules for on the job training (REQ-729)."""
    found = (
        TrainingRules.objects.select_for_update().filter(organisation_id=organisation_id).first()
    )
    found = found or TrainingRules(organisation_id=organisation_id)
    limits = {
        "mentor_years": ("Mentor Has Held the Category, Years", 0, 20),
        "assessor_years": ("Assessor Has Held the Category, Years", 0, 20),
        "retake_months": ("Months Before a Failed Final Assessment Is Taken Again", 1, 24),
        "failures_before_repeat": ("Failures After Which the Whole Training Is Repeated", 1, 10),
    }
    for name, value in values.items():
        if name in limits and isinstance(value, int):
            label, low, high = limits[name]
            if not low <= value <= high:
                raise RefusedError(f"{label} Is From {low} to {high}")
        setattr(found, name, value)
    found.save()
    return found


@transaction.atomic
def designate(
    person: Person, *, role: str, designated_on: date, reference: str
) -> TrainingDesignation:
    """Record that the organisation designates a person as a mentor or an assessor (REQ-724)."""
    person = _locked(person)
    if person.left_on is not None:
        raise RefusedError("This Person Has Left the Organisation")
    if person.staff_group != StaffGroup.CERTIFYING:
        raise RefusedError(
            "A Mentor or Assessor Holds Certifying or Support Staff Privileges "
            "(AMC to Section 6 of Appendix III, (7))"
        )
    if not reference.strip():
        raise RefusedError("Give the Exposition Reference")
    if TrainingDesignation.objects.filter(person=person, role=role, ended_on__isnull=True).exists():
        raise RefusedError(f"{person.full_name} Is Already Designated as {role}")
    return TrainingDesignation.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        role=role,
        designated_on=designated_on,
        reference=reference.strip(),
    )


@transaction.atomic
def end_designation(designation: TrainingDesignation, *, ended_on: date) -> TrainingDesignation:
    """Record the day a designation ended, once (REQ-724)."""
    designation = TrainingDesignation.objects.select_for_update().get(pk=designation.pk)
    if designation.ended_on is not None:
        raise RefusedError("This Designation Has Already Ended")
    if ended_on < designation.designated_on:
        raise RefusedError("A Designation Ends On or After the Day It Began")
    designation.ended_on = ended_on
    designation.save(update_fields=["ended_on"])
    return designation


def _designated(person: Person, role: str, on: date) -> bool:
    return any(
        one.in_force_on(on) for one in TrainingDesignation.objects.filter(person=person, role=role)
    )


def _held_since(person: Person, category: str) -> date | None:
    held = CategoryHeld.objects.filter(person=person, category=category).first()
    return held.held_since if held is not None else None


def staff_refusal(person: Person, *, role: str, category: str, on: date, years: int) -> str:
    """Return why ``person`` cannot act as mentor or assessor on ``on``, or nothing (REQ-725)."""
    if not _designated(person, role, on):
        return f"{person.full_name} Is Not Designated as {role} on {long_date(on)}"
    since = _held_since(person, category)
    if since is None:
        return f"{person.full_name} Holds No {category} Category"
    if not rules.held_long_enough(since, on, years):
        return (
            f"{person.full_name} Has Held {category} Since {long_date(since)}: "
            f"the Organisation Asks {years} {'Year' if years == 1 else 'Years'}"
        )
    return ""


@transaction.atomic
def start_programme(
    person: Person,
    *,
    kind: str,
    type_rating: str,
    category: str,
    reference: str,
    tasks_required: int,
    location: str,
    mentor: Person | None,
    assessor: Person | None,
) -> TaskProgramme:
    """Start a task programme for one type rating and category (REQ-725)."""
    person = _locked(person)
    now = today()
    if tasks_required < 1:
        raise RefusedError("A Programme Requires at Least One Task")
    if kind == ProgrammeKind.ON_THE_JOB:
        if mentor is None or assessor is None:
            raise RefusedError("On the Job Training Has a Mentor and an Assessor")
        found = training_rules(person.organisation_id)
        for one, role, years in (
            (mentor, DesignationRole.MENTOR, found.mentor_years),
            (assessor, DesignationRole.ASSESSOR, found.assessor_years),
        ):
            if one.pk == person.pk:
                raise RefusedError("The Trainee Is Neither Their Own Mentor Nor Assessor")
            refusal = staff_refusal(one, role=role, category=category, on=now, years=years)
            if refusal:
                raise RefusedError(refusal)
        if mentor.pk == assessor.pk and not found.assessor_may_be_mentor:
            raise RefusedError("The Organisation Asks That the Assessor Is Not the Mentor")
    else:
        mentor = assessor = None
    previous = (
        TaskProgramme.objects.filter(
            person=person, kind=kind, type_rating=type_rating.strip(), category=category
        )
        .order_by("-attempt_number")
        .first()
    )
    if previous is not None and not programme_state(previous).to_repeat:
        raise RefusedError("This Programme Is Already Recorded")
    return TaskProgramme.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        kind=kind,
        type_rating=type_rating.strip(),
        category=category,
        reference=reference.strip(),
        tasks_required=tasks_required,
        attempt_number=previous.attempt_number + 1 if previous else 1,
        location=location.strip(),
        mentor=mentor,
        assessor=assessor,
    )


@transaction.atomic
def record_task(
    programme: TaskProgramme,
    *,
    done_on: date,
    aircraft_registration: str,
    task: str,
    job_card: str,
    supervisor: Person,
    signed_by_trainee: bool = True,
) -> TaskRecord:
    """Record one task, signed by the trainee, for its supervisor to countersign (REQ-726)."""
    programme = TaskProgramme.objects.select_for_update().get(pk=programme.pk)
    if not signed_by_trainee:
        raise RefusedError("Each Task Is Signed Off by the Trainee (Appendix III, Section 6(b))")
    if done_on > today():
        raise RefusedError("A Task Is Recorded Once It Is Done")
    if programme.attempt_number > 1:
        last_failure = (
            FinalAssessment.objects.filter(
                programme__person=programme.person,
                programme__kind=programme.kind,
                programme__type_rating=programme.type_rating,
                programme__category=programme.category,
                programme__attempt_number=programme.attempt_number - 1,
                passed=False,
            )
            .order_by("-assessed_on")
            .first()
        )
        if last_failure and done_on <= last_failure.assessed_on:
            raise RefusedError("Repeat Training Starts After the Previous Assessment")
    if programme_state(programme).to_repeat:
        raise RefusedError("The Whole On the Job Training Is to Be Repeated")
    if programme.assessments.filter(passed=True).exists():
        raise RefusedError("This Programme Is Already Assessed as Passed")
    refusal = supervisor_refusal(supervisor, programme.person, done_on)
    if (
        not refusal
        and programme.kind == ProgrammeKind.ON_THE_JOB
        and not _designated(supervisor, DesignationRole.MENTOR, done_on)
    ):
        refusal = f"{supervisor.full_name} Is Not a Designated Mentor on {long_date(done_on)}"
    if refusal:
        raise RefusedError(refusal)
    return TaskRecord.objects.create(
        organisation_id=programme.organisation_id,
        programme=programme,
        done_on=done_on,
        aircraft_registration=aircraft_registration.strip().upper(),
        task=task.strip(),
        job_card=job_card.strip(),
        supervisor=supervisor,
        supervisor_name=supervisor.full_name,
        supervisor_licence=licence_text(supervisor, done_on),
    )


@transaction.atomic
def countersign_task(
    record: TaskRecord, *, countersigned_on: date, supervision_confirmed: bool
) -> TaskRecord:
    """Record the supervisor's countersignature of a task, once (REQ-726)."""
    record = TaskRecord.objects.select_for_update().get(pk=record.pk)
    if record.countersigned_on is not None:
        raise RefusedError("This Task Is Already Countersigned")
    if not supervision_confirmed:
        raise RefusedError("Confirm the Supervisor Personally Supervised the Task")
    if countersigned_on < record.done_on or countersigned_on > today():
        raise RefusedError("The Countersignature Is On or After the Task and Not After Today")
    record.countersigned_on = countersigned_on
    record.save(update_fields=["countersigned_on"])
    return record


def _theory_start(programme: TaskProgramme) -> date | None:
    course = (
        TypeCourse.objects.filter(
            person_id=programme.person_id,
            type_rating=programme.type_rating,
            category=programme.category,
        )
        .order_by("theory_starts_on")
        .first()
    )
    return course.theory_starts_on if course is not None else None


@transaction.atomic
def recommend(programme: TaskProgramme, *, recommended_on: date) -> TaskProgramme:
    """Record the mentor's recommendation for the final assessment (REQ-727)."""
    programme = TaskProgramme.objects.select_for_update().get(pk=programme.pk)
    if programme.kind != ProgrammeKind.ON_THE_JOB:
        raise RefusedError("Only On the Job Training Has a Mentor Recommendation")
    if recommended_on > today():
        raise RefusedError("A Recommendation Is Recorded Once It Is Given")
    last_failed = programme.assessments.filter(passed=False).order_by("assessed_on").last()
    if programme.recommended_on is not None and (
        last_failed is None or programme.recommended_on > last_failed.assessed_on
    ):
        raise RefusedError("The Mentor Recommendation Is Already Recorded")
    if last_failed is not None and recommended_on <= last_failed.assessed_on:
        raise RefusedError("A New Recommendation Follows the Failed Assessment")
    tasks = list(programme.tasks.all())
    if tasks and recommended_on < max(task.done_on for task in tasks):
        raise RefusedError("The Recommendation Follows the Last Task")
    programme.recommended_on = recommended_on
    programme.save(update_fields=["recommended_on"])
    return programme


@dataclass(frozen=True)
class ProgrammeState:
    """Where one programme stands, as On the Job Training shows it (REQ-728)."""

    programme: TaskProgramme
    tasks: tuple[TaskRecord, ...]
    theory_starts_on: date | None
    assessments: tuple[FinalAssessment, ...]
    rules_held: TrainingRules
    apply_by: date | None

    @property
    def countersigned(self) -> int:
        return sum(1 for task in self.tasks if task.countersigned_on is not None)

    @property
    def awaiting(self) -> int:
        return len(self.tasks) - self.countersigned

    @property
    def before_theory(self) -> int | None:
        if self.theory_starts_on is None:
            return None
        start = self.theory_starts_on
        return sum(1 for task in self.tasks if task.done_on < start)

    @property
    def most_before_theory(self) -> int:
        return rules.most_before_theory(self.programme.tasks_required)

    @property
    def started_on(self) -> date | None:
        return min((task.done_on for task in self.tasks), default=None)

    @property
    def passed(self) -> FinalAssessment | None:
        return next((one for one in self.assessments if one.passed), None)

    @property
    def failures(self) -> tuple[date, ...]:
        return tuple(one.assessed_on for one in self.assessments if not one.passed)

    @property
    def to_repeat(self) -> bool:
        return self.passed is None and len(self.failures) >= self.rules_held.failures_before_repeat

    def next_assessment_from(self, *, additional_training: bool) -> date | None:
        if not self.failures:
            return None
        return rules.next_assessment_from(
            self.failures,
            rules.AssessmentRules(
                self.rules_held.retake_months,
                self.rules_held.earlier_with_training,
                self.rules_held.failures_before_repeat,
            ),
            additional_training=additional_training,
        )

    @property
    def next_assessment(self) -> date | None:
        return self.next_assessment_from(additional_training=False)

    def refusal(self, on: date, *, additional_training: bool) -> str:
        """Return why the final assessment cannot be recorded on ``on``, or nothing."""
        programme = self.programme
        if programme.kind != ProgrammeKind.ON_THE_JOB:
            return "Only On the Job Training Has a Final Assessment"
        if self.passed is not None:
            return "This Training Is Already Assessed as Passed"
        if self.to_repeat:
            return "The Whole On the Job Training Is to Be Repeated"
        if self.countersigned < programme.tasks_required:
            return f"{self.countersigned} of {programme.tasks_required} Tasks Are Countersigned"
        if self.awaiting:
            return f"{self.awaiting} Tasks Await Countersignature"
        if any(task.countersigned_on and task.countersigned_on > on for task in self.tasks):
            return "The Final Assessment Follows the Task Countersignatures"
        if self.theory_starts_on is None:
            return "No Type Course Is Recorded for This Type Rating"
        before = self.before_theory or 0
        if before > self.most_before_theory:
            return (
                f"{before} Tasks Were Done Before the Theory Started: At Most "
                f"{self.most_before_theory} May Be (AMC to Section 6 of Appendix III, (5))"
            )
        if programme.recommended_on is None or programme.recommended_on > on:
            return "The Mentor Recommendation Comes First"
        if self.failures and programme.recommended_on <= max(self.failures):
            return "A New Mentor Recommendation Follows the Failed Assessment"
        next_from = self.next_assessment_from(additional_training=additional_training)
        if next_from is not None and on < next_from:
            return f"The Final Assessment May Be Taken Again From {long_date(next_from)}"
        if self.apply_by is not None and on > self.apply_by:
            return f"The Training Had to Be Applied for by {long_date(self.apply_by)}"
        return ""


def programme_state(programme: TaskProgramme) -> ProgrammeState:
    tasks = tuple(programme.tasks.select_related("supervisor").order_by("-done_on", "id"))
    theory = _theory_start(programme)
    course = (
        TypeCourse.objects.filter(
            person_id=programme.person_id,
            type_rating=programme.type_rating,
            category=programme.category,
        )
        .order_by("theory_starts_on")
        .first()
    )
    starts = [day for day in (theory, course.practical_starts_on if course else None) if day]
    if tasks:
        starts.append(min(task.done_on for task in tasks))
    return ProgrammeState(
        programme,
        tasks,
        theory,
        tuple(programme.assessments.order_by("assessed_on", "id")),
        training_rules(programme.organisation_id),
        rules.apply_by(*starts) if starts else None,
    )


def programme_states() -> list[ProgrammeState]:
    return [
        programme_state(programme)
        for programme in TaskProgramme.objects.select_related("person", "mentor", "assessor")
    ]


@transaction.atomic
def record_final_assessment(
    programme: TaskProgramme,
    *,
    assessed_on: date,
    passed: bool,
    diversity_confirmed: bool,
    candidate_signed: bool,
    additional_training: bool = False,
    note: str = "",
) -> FinalAssessment:
    """Record the final assessment by the programme's assessor (REQ-727)."""
    programme = TaskProgramme.objects.select_for_update().get(pk=programme.pk)
    if assessed_on > today():
        raise RefusedError("An Assessment Is Recorded Once It Is Done")
    if not diversity_confirmed:
        raise RefusedError(
            "Confirm the Diversity and Quantity of Tasks (AMC to Section 6 of Appendix III, (8))"
        )
    if not candidate_signed:
        raise RefusedError("The Assessor and the Candidate Both Sign the Assessment")
    state = programme_state(programme)
    refusal = state.refusal(assessed_on, additional_training=additional_training)
    if refusal:
        raise RefusedError(refusal)
    assessor = programme.assessor
    assert assessor is not None  # noqa: S101  held by the database for on the job training
    found = training_rules(programme.organisation_id)
    refusal = staff_refusal(
        assessor,
        role=DesignationRole.ASSESSOR,
        category=programme.category,
        on=assessed_on,
        years=found.assessor_years,
    )
    if refusal:
        raise RefusedError(refusal)
    return FinalAssessment.objects.create(
        organisation_id=programme.organisation_id,
        programme=programme,
        assessed_on=assessed_on,
        assessor=assessor,
        assessor_name=assessor.full_name,
        passed=passed,
        additional_training=additional_training,
        note=note.strip(),
    )
