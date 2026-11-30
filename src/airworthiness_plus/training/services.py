"""Recurrent training: cycles, completions, exemptions and bookings (REQ-580 to REQ-589).

Every write here runs with the organisation and the user set by the caller
(ADR-0002), so a record can only ever be read or written for its own
organisation. Nothing is deleted: an exemption ends and a booking is
cancelled, with each change in the history.
"""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.interface import formatting
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person, RecurrentTraining, StaffGroup
from airworthiness_plus.training.models import (
    Subject,
    TrainingBooking,
    TrainingCycle,
    TrainingExemption,
    TrainingRecord,
)
from airworthiness_rules import training as rules
from airworthiness_rules.dates import days_between
from airworthiness_rules.programme import Flag

ALL_GROUPS = tuple(StaffGroup.values)
# The Recurrent Training board: who each subject is required for, by default.
# The board shows Electrical Wiring Interconnection System and Fuel Tank Safety
# for certifying staff and the mechanic, Continuation Training for certifying
# staff only, and Human Factors for everyone it lists. Ours, as decision 6.
DEFAULT_REQUIRED_FOR: dict[str, tuple[str, ...]] = {
    Subject.HUMAN_FACTORS: ALL_GROUPS,
    Subject.EWIS: (StaffGroup.CERTIFYING, StaffGroup.OTHER),
    Subject.FUEL_TANK_SAFETY: (StaffGroup.CERTIFYING, StaffGroup.OTHER),
    Subject.CONTINUATION: (StaffGroup.CERTIFYING,),
}
# Where each default was taken from, shown in the Training Cycles table.
FIRST_DUE_TEXT = {
    Subject.HUMAN_FACTORS: "Within {months} Months of Joining",
    Subject.EWIS: "Initial Course",
    Subject.FUEL_TANK_SAFETY: "Phase 1 Within {months} Months, Phase 2 Within {second} Months",
    Subject.CONTINUATION: "Before First Authorisation",
}


class RefusedError(Exception):
    """A training record that cannot be made, with the reason in the interface's words."""


@dataclass(frozen=True)
class Setting:
    """One subject's cycle as the organisation keeps it."""

    cycle: rules.Cycle
    required_for: tuple[str, ...]
    changed: bool

    @property
    def subject(self) -> str:
        return self.cycle.key

    @property
    def first_due_text(self) -> str:
        months = self.cycle.stages[0].months_from_joining
        if self.subject == Subject.FUEL_TANK_SAFETY:
            first, second = self.cycle.stages
            return (
                f"Phase 1 Within {first.months_from_joining} Months, "
                f"Phase 2 Within {second.months_from_joining} Months"
                if first.months_from_joining is not None
                else f"Phase 1 Initial Course, Phase 2 Within {second.months_from_joining} Months"
            )
        if months is None:
            return FIRST_DUE_TEXT[Subject(self.subject)]
        return f"Within {months} Months of Joining"

    @property
    def then_text(self) -> str:
        months = self.cycle.interval_months
        if months is None:
            return "No Renewal Set"
        if months % 12 == 0:
            years = months // 12
            return f"Every {years} Year{'s' if years != 1 else ''}"
        return f"Every {months} Months"

    @property
    def required_text(self) -> str:
        return ", ".join(group for group in StaffGroup.values if group in self.required_for)


def settings_of(organisation: Organisation) -> dict[str, Setting]:
    """Return every subject's cycle: the default, or the organisation's own where set."""
    own = {row.subject: row for row in TrainingCycle.objects.filter(organisation=organisation)}
    found = {}
    for cycle in rules.CYCLES:
        row = own.get(cycle.key)
        if row is None:
            found[cycle.key] = Setting(cycle, DEFAULT_REQUIRED_FOR[cycle.key], changed=False)
        else:
            changed = cycle.with_first_due(row.first_due_months).with_interval(row.interval_months)
            found[cycle.key] = Setting(changed, tuple(row.required_for), changed=True)
    return found


@transaction.atomic
def set_cycle(
    organisation: Organisation,
    *,
    subject: str,
    first_due_months: int | None,
    interval_months: int | None,
    required_for: Sequence[str],
) -> TrainingCycle:
    """Keep the organisation's own cycle for one subject (REQ-580).

    A renewal date already given to a completion is kept: the new cycle
    applies to what is recorded from now on.
    """
    if subject not in Subject.values:
        raise RefusedError("Choose a Training Subject")
    if subject == Subject.CONTINUATION and first_due_months is not None:
        raise RefusedError("Continuation Training Is Due Before First Authorisation")
    unknown = set(required_for) - set(StaffGroup.values)
    if unknown:
        raise RefusedError("Choose Staff Groups From the List")
    if first_due_months is not None and not 0 <= first_due_months <= 120:
        raise RefusedError("First Due Is at Most 120 Months After Joining")
    if interval_months is not None and not 1 <= interval_months <= 120:
        raise RefusedError("Renewal Is Every 1 to 120 Months")
    if subject == Subject.FUEL_TANK_SAFETY and first_due_months is not None:
        second = rules.FUEL_TANK_SAFETY.stages[1].months_from_joining
        if second is not None and first_due_months > second:
            raise RefusedError("Phase 1 Is Due Before Phase 2")
    groups = [group for group in StaffGroup.values if group in set(required_for)]
    row, _ = TrainingCycle.objects.select_for_update().get_or_create(
        organisation=organisation,
        subject=subject,
        defaults={
            "first_due_months": first_due_months,
            "interval_months": interval_months,
            "required_for": groups,
        },
    )
    row.first_due_months = first_due_months
    row.interval_months = interval_months
    row.required_for = groups
    row.save()
    return row


@transaction.atomic
def record_training(
    person: Person,
    *,
    subject: str,
    stage: str,
    completed_on: date,
    evidence_reference: str,
    delivered_by: str = "",
    due_on: date | None = None,
) -> TrainingRecord:
    """Record a completed session from the organisation's evidence (REQ-581).

    The renewal date is worked out from the organisation's cycle when it is
    recorded, unless the evidence gives its own, and is kept with the
    record. Nothing earlier is changed.
    """
    person = Person.objects.select_for_update().get(pk=person.pk)
    setting = settings_of(_organisation(person)).get(subject)
    if setting is None:
        raise RefusedError("Choose a Training Subject")
    if stage not in setting.cycle.stage_names:
        raise RefusedError(f"Choose a Stage of {setting.cycle.title}")
    evidence_reference, delivered_by = evidence_reference.strip(), delivered_by.strip()
    if not evidence_reference:
        raise RefusedError("Give the Evidence Reference")
    if completed_on > aircraft_services.today():
        raise RefusedError("Completion Cannot Be in the Future")
    if person.left_on is not None and completed_on > person.left_on:
        raise RefusedError("Completion Cannot Be After the Person Left")
    if due_on is not None and due_on <= completed_on:
        raise RefusedError("Renewal Must Be Due After Completion")
    if TrainingRecord.objects.filter(
        person=person, subject=subject, stage=stage, completed_on=completed_on
    ).exists():
        raise RefusedError("This Training Completion Is Already Recorded")
    if due_on is None:
        due_on = rules.renewal_due(setting.cycle, stage, completed_on)
    return TrainingRecord.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        subject=subject,
        stage=stage,
        completed_on=completed_on,
        evidence_reference=evidence_reference,
        delivered_by=delivered_by,
        due_on=due_on,
    )


@transaction.atomic
def record_not_required(person: Person, *, subject: str, reason: str) -> TrainingExemption:
    """Record that a subject is not required for a person's role, with the reason (REQ-585)."""
    person = Person.objects.select_for_update().get(pk=person.pk)
    reason = reason.strip()
    if subject not in Subject.values:
        raise RefusedError("Choose a Training Subject")
    if not reason:
        raise RefusedError("Give the Reason")
    if TrainingExemption.objects.filter(
        person=person, subject=subject, ended_on__isnull=True
    ).exists():
        raise RefusedError("Already Recorded as Not Required")
    return TrainingExemption.objects.create(
        organisation_id=person.organisation_id,
        person=person,
        subject=subject,
        reason=reason,
        recorded_on=aircraft_services.today(),
    )


@transaction.atomic
def end_not_required(exemption: TrainingExemption) -> TrainingExemption:
    """Record that the subject is required again from today (REQ-585)."""
    exemption = TrainingExemption.objects.select_for_update().get(pk=exemption.pk)
    if exemption.ended_on is not None:
        raise RefusedError("Already Required Again")
    exemption.ended_on = aircraft_services.today()
    exemption.save(update_fields=["ended_on"])
    return exemption


@transaction.atomic
def book_training(
    organisation: Organisation,
    *,
    people: Iterable[Person],
    subjects: Sequence[str],
    booked_for: date,
    delivered_by: str,
) -> list[TrainingBooking]:
    """Book a session for each person named (REQ-586)."""
    chosen = [subject for subject in Subject.values if subject in set(subjects)]
    delivered_by = delivered_by.strip()
    named = list(people)
    if not chosen:
        raise RefusedError("Choose the Training")
    if not named:
        raise RefusedError("Choose the People")
    if not delivered_by:
        raise RefusedError("Give Who Delivers It")
    if booked_for < aircraft_services.today():
        raise RefusedError("A Booking Cannot Be in the Past")
    made = []
    for person in named:
        if person.organisation_id != organisation.pk or person.left_on is not None:
            raise RefusedError("Choose People Who Have Not Left")
        made.append(
            TrainingBooking.objects.create(
                organisation=organisation,
                person=person,
                subjects=chosen,
                booked_for=booked_for,
                delivered_by=delivered_by,
            )
        )
    return made


@transaction.atomic
def cancel_booking(booking: TrainingBooking) -> TrainingBooking:
    """Cancel a booking; it stays in the record (REQ-586)."""
    booking = TrainingBooking.objects.select_for_update().get(pk=booking.pk)
    if booking.cancelled_on is not None:
        raise RefusedError("Already Cancelled")
    booking.cancelled_on = aircraft_services.today()
    booking.save(update_fields=["cancelled_on"])
    return booking


def _organisation(person: Person) -> Organisation:
    return Organisation.objects.get(pk=person.organisation_id)


# Reading


@dataclass(frozen=True)
class Cell:
    """One subject for one person: the due date or why there is none, and how it was found."""

    subject: str
    text: str
    sub: str
    flag: Flag
    required: bool
    due_on: date | None
    stage: str


@dataclass(frozen=True)
class PersonLine:
    """One person's row of the Recurrent Training board."""

    person: Person
    cells: tuple[Cell, ...]
    status: str
    status_mark: str
    status_sub: str


ORDER = [Flag.NONE, Flag.DUE_SOON, Flag.DUE, Flag.OVERDUE]


def _history_text(cycle: rules.Cycle, records: Sequence[TrainingRecord]) -> str:
    """Write how the date was found: Last 6 December 2024, Initial 14 February 2025."""
    if not records:
        return ""
    if cycle.key == Subject.FUEL_TANK_SAFETY:
        phases = [r for r in records if r.stage in ("Phase 1", "Phase 2")]
        recurrent = [r for r in records if r.stage == rules.RECURRENT]
        if recurrent:
            return f"Phase 2 Last {formatting.long_date(recurrent[0].completed_on)}"
        parts = sorted(phases, key=lambda r: r.stage)
        return ", ".join(f"{r.stage} {formatting.long_date(r.completed_on)}" for r in parts)
    latest = records[0]
    word = "Initial" if latest.stage != rules.RECURRENT else "Last"
    return f"{word} {formatting.long_date(latest.completed_on)}"


def _cell(
    setting: Setting,
    person: Person,
    records: Sequence[TrainingRecord],
    exemption: TrainingExemption | None,
    today: date,
    lead_days: int,
) -> Cell:
    cycle = setting.cycle
    if exemption is not None:
        return Cell(
            cycle.key, "Not Required for Role", exemption.reason, Flag.NONE, False, None, ""
        )
    if person.staff_group not in setting.required_for and not records:
        return Cell(cycle.key, "Not Required for Role", "", Flag.NONE, False, None, "")
    completions = [rules.Completion(r.stage, r.completed_on, r.due_on) for r in records]
    following = rules.next_due(cycle, joined=person.joined_on, completions=completions)
    history = _history_text(cycle, records)
    if following.on is None:
        if following.stage == rules.RECURRENT:
            text = "No Renewal Set"
        elif records:
            text = f"{following.stage} Not Yet Completed"
        elif following.stage == "Before First Authorisation":
            text = "Before First Authorisation"
        else:
            text = "Not Recorded"
        return Cell(cycle.key, text, history, Flag.NONE, True, None, following.stage)
    flag = rules.training_flag(today, following.on, lead_days)
    sub = history or f"{following.stage} Not Yet Completed"
    return Cell(
        cycle.key,
        formatting.long_date(following.on),
        sub,
        flag,
        True,
        following.on,
        following.stage,
    )


def _status(cells: Sequence[Cell], today: date) -> tuple[str, str]:
    worst = max((cell.flag for cell in cells), key=ORDER.index, default=Flag.NONE)
    if worst is Flag.OVERDUE:
        return "Overdue", "stop"
    if worst is Flag.DUE:
        return "Due Today", "due"
    if worst is Flag.DUE_SOON:
        soonest = min(c.due_on for c in cells if c.flag is Flag.DUE_SOON and c.due_on)
        days = days_between(today, soonest)
        return f"Due in {days} Day{'s' if days != 1 else ''}", "due"
    if any(c.required and c.due_on is None and c.text == "Not Recorded" for c in cells):
        return "Not Recorded", ""
    return "Current", "ok"


def _booking_text(bookings: Sequence[TrainingBooking]) -> str:
    if not bookings:
        return ""
    return f"Booked {formatting.long_date(bookings[0].booked_for)}"


def recurrent_training(organisation: Organisation, today: date) -> list[PersonLine]:
    """Return every current person's training, subject by subject (REQ-582 to REQ-585)."""
    settings = settings_of(organisation)
    people = list(Person.objects.filter(organisation=organisation, left_on__isnull=True))
    records: dict[tuple[uuid.UUID, str], list[TrainingRecord]] = {}
    for record in TrainingRecord.objects.filter(organisation=organisation):
        records.setdefault((record.person_id, record.subject), []).append(record)
    exemptions = {
        (e.person_id, e.subject): e
        for e in TrainingExemption.objects.filter(organisation=organisation, ended_on__isnull=True)
    }
    bookings: dict[uuid.UUID, list[TrainingBooking]] = {}
    for booking in upcoming_bookings(organisation, today):
        bookings.setdefault(booking.person_id, []).append(booking)
    lead = int(organisation.due_soon_days)
    lines = []
    for person in people:
        cells = tuple(
            _cell(
                setting,
                person,
                records.get((person.pk, key), []),
                exemptions.get((person.pk, key)),
                today,
                lead,
            )
            for key, setting in settings.items()
        )
        status, mark = _status(cells, today)
        lines.append(
            PersonLine(person, cells, status, mark, _booking_text(bookings.get(person.pk, [])))
        )
    lines.sort(key=lambda line: (-_rank(line), line.person.full_name))
    return lines


def _rank(line: PersonLine) -> int:
    return max((ORDER.index(cell.flag) for cell in line.cells), default=0)


def upcoming_bookings(organisation: Organisation, today: date) -> list[TrainingBooking]:
    """Return the bookings from today on that are not cancelled."""
    return list(
        TrainingBooking.objects.filter(
            organisation=organisation,
            booked_for__gte=today,
            cancelled_on__isnull=True,
            person__left_on__isnull=True,
        ).select_related("person")
    )


@dataclass(frozen=True)
class Session:
    """One booked session as the Booked Sessions table groups it: a day, the training and who."""

    booked_for: date
    subjects: tuple[str, ...]
    delivered_by: str
    people: tuple[Person, ...]

    @property
    def training(self) -> str:
        return " and ".join(Subject(subject).label for subject in self.subjects)


def booked_sessions(organisation: Organisation, today: date) -> list[Session]:
    """Return upcoming bookings, one row for each day, training and provider (REQ-586)."""
    grouped: dict[tuple[date, tuple[str, ...], str], list[Person]] = {}
    for booking in upcoming_bookings(organisation, today):
        key = (booking.booked_for, tuple(booking.subjects), booking.delivered_by)
        grouped.setdefault(key, []).append(booking.person)
    return [
        Session(day, subjects, provider, tuple(sorted(people, key=lambda p: p.full_name)))
        for (day, subjects, provider), people in sorted(grouped.items())
    ]


@dataclass(frozen=True)
class Latest:
    """The latest completion of a subject, as the Staff page lists it."""

    title: str
    completed_on: date
    due_on: date | None


def latest_for_staff(organisation: Organisation) -> dict[uuid.UUID, list[Latest]]:
    """Return each current person's latest completion in each subject (REQ-299, REQ-581)."""
    found: dict[uuid.UUID, list[Latest]] = {}
    seen: set[tuple[uuid.UUID, str]] = set()
    for record in TrainingRecord.objects.filter(
        organisation=organisation, person__left_on__isnull=True
    ):
        key = (record.person_id, record.subject)
        if key not in seen:
            seen.add(key)
            found.setdefault(record.person_id, []).append(
                Latest(Subject(record.subject).label, record.completed_on, record.due_on)
            )
    return found


def person_training(person: Person) -> list[TrainingRecord]:
    """Return every training record of one person, newest first.

    The one place another module reads a person's training from, such as
    the Aircraft Maintenance Licence pages.
    """
    return list(TrainingRecord.objects.filter(person=person))


def earlier_evidence(person: Person) -> list[RecurrentTraining]:
    """Return the Phase 2 records of a person whose subject is not one of the board's.

    Those that are were carried into the training record by migration
    training 0002; these stay where they were and are shown as they are.
    """
    titles = [cycle.title.lower() for cycle in rules.CYCLES]
    return [
        record
        for record in RecurrentTraining.objects.filter(person=person)
        if record.subject.strip().lower() not in titles
    ]


@dataclass(frozen=True)
class Due:
    """Training overdue or due soon, for the Dashboard's People panel (REQ-588)."""

    person: Person
    title: str
    due_on: date
    flag: Flag
    booked: str


def due_for_dashboard(organisation: Organisation, today: date) -> list[Due]:
    """Return each subject that is overdue, due or due soon, with the person."""
    titles = {cycle.key: cycle.title for cycle in rules.CYCLES}
    found = []
    for line in recurrent_training(organisation, today):
        for cell in line.cells:
            if cell.flag is not Flag.NONE and cell.due_on is not None:
                found.append(
                    Due(line.person, titles[cell.subject], cell.due_on, cell.flag, line.status_sub)
                )
    return found
