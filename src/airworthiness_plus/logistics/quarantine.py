"""Record items in quarantine, the decision on each and what was done (REQ-460 to REQ-463).

ML.A.504 says when a component is unserviceable or unsalvageable and what may become of
it. CAO.A.030(b) keeps unserviceable items apart, in secure storage with access restricted.
AMC1 CAO.A.030(m) asks for the roles of those who decide, the choice between maintaining,
storing or mutilating, and the traceability of the decision; (n) asks for a secure area for
unsalvageable items and a named person responsible for their final disposal.
"""

from dataclasses import dataclass
from datetime import date

from django.db import connection, transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.logistics.models import (
    Destination,
    LocationKind,
    Receipt,
    StoreLocation,
)
from airworthiness_plus.logistics.quarantine_models import (
    ALLOWED,
    STATUS_ORDER,
    UNSALVAGEABLE_REASONS,
    QuarantineClass,
    QuarantineCompletion,
    QuarantineDecision,
    QuarantineDecisionKind,
    QuarantineDuty,
    QuarantineItem,
    QuarantineReason,
    QuarantineResponsibility,
    QuarantineResponsibilityEnd,
)
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person


class RefusedError(ValueError):
    """What was sent does not agree with the quarantine record."""


# The responsibility a decision needs, by the class of the item.
DECIDES = {
    QuarantineClass.UNSERVICEABLE: QuarantineDuty.DECIDE,
    QuarantineClass.UNSALVAGEABLE: QuarantineDuty.DISPOSE,
}

WAITING = {
    QuarantineDecisionKind.MAINTAIN: "Awaiting Despatch",
    QuarantineDecisionKind.STORE: "Held in Secure Area",
    QuarantineDecisionKind.MUTILATE: "Awaiting Mutilation",
    QuarantineDecisionKind.OWNER: "Awaiting Transfer",
    QuarantineDecisionKind.TRAINING: "Awaiting Transfer",
    QuarantineDecisionKind.RETURN: "Awaiting Return",
}
DONE = {
    QuarantineDecisionKind.MAINTAIN: "Despatched for Maintenance",
    QuarantineDecisionKind.MUTILATE: "Mutilated",
    QuarantineDecisionKind.OWNER: "Custody Transferred to the Owner",
    QuarantineDecisionKind.TRAINING: "Transferred for Training or Research",
    QuarantineDecisionKind.RETURN: "Returned to Supplier",
}


def classification_of(reason: str) -> QuarantineClass:
    """Return the class ML.A.504 gives an item for the reason it is in quarantine."""
    if reason in UNSALVAGEABLE_REASONS:
        return QuarantineClass.UNSALVAGEABLE
    return QuarantineClass.UNSERVICEABLE


def _not_future(day: date, what: str) -> None:
    if day > aircraft_services.today():
        raise RefusedError(f"{what} Cannot Be in the Future")


def _person_on(person: Person, organisation: Organisation, day: date) -> None:
    if person.organisation_id != organisation.id:
        raise RefusedError("Choose a Person of This Organisation")
    if (person.joined_on and person.joined_on > day) or (person.left_on and person.left_on < day):
        raise RefusedError(f"{person.full_name} Was Not With the Organisation on That Day")


# Responsibilities


def holding(organisation: Organisation, duty: str, day: date) -> list[QuarantineResponsibility]:
    """Return the appointments of ``duty`` in force on ``day``."""
    found = []
    for one in (
        QuarantineResponsibility.objects.filter(
            organisation=organisation, duty=duty, starts_on__lte=day
        )
        .select_related("person", "end")
        .order_by("person_name", "starts_on")
    ):
        end = getattr(one, "end", None)
        if end is None or end.ends_on >= day:
            found.append(one)
    return found


def held_by(person: Person, duty: str, day: date) -> QuarantineResponsibility | None:
    """Return the appointment by which ``person`` holds ``duty`` on ``day``, if any."""
    organisation = Organisation.objects.get(pk=person.organisation_id)
    for one in holding(organisation, duty, day):
        if one.person_id == person.pk:
            return one
    return None


@transaction.atomic
def appoint(
    organisation: Organisation,
    *,
    person: Person,
    duty: str,
    starts_on: date,
    procedure: str,
    evidence: str,
) -> QuarantineResponsibility:
    """Name a person for a quarantine responsibility from a day (AMC1 CAO.A.030(m)(1), (n))."""
    _not_future(starts_on, "The First Day")
    _person_on(person, organisation, starts_on)
    if duty not in QuarantineDuty.values:
        raise RefusedError("Choose a Responsibility")
    if held_by(person, duty, starts_on):
        raise RefusedError(f"{person.full_name} Already Holds This Responsibility on That Day")
    return QuarantineResponsibility.objects.create(
        organisation=organisation,
        person=person,
        person_name=person.full_name,
        duty=duty,
        starts_on=starts_on,
        procedure=procedure.strip(),
        evidence=evidence.strip(),
    )


@transaction.atomic
def end_responsibility(
    responsibility: QuarantineResponsibility, *, ends_on: date, reason: str
) -> QuarantineResponsibilityEnd:
    """Record the last day a person held a responsibility. Recorded once."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT logistics_lock_stock('quarantine', %s)", [responsibility.pk])
    responsibility = QuarantineResponsibility.objects.get(pk=responsibility.pk)
    if QuarantineResponsibilityEnd.objects.filter(responsibility=responsibility).exists():
        raise RefusedError("The End of This Responsibility Is Already Recorded")
    _not_future(ends_on, "The Last Day")
    if ends_on < responsibility.starts_on:
        raise RefusedError("The Last Day Cannot Be Before the First")
    return QuarantineResponsibilityEnd.objects.create(
        organisation_id=responsibility.organisation_id,
        responsibility=responsibility,
        ends_on=ends_on,
        reason=reason.strip(),
    )


# Items


@transaction.atomic
def quarantine(
    organisation: Organisation,
    *,
    item: str,
    identity: str,
    reason: str,
    detail: str,
    source: str,
    quarantined_on: date,
    location: StoreLocation,
    tag: str,
    receipt: Receipt | None = None,
    aircraft: Aircraft | None = None,
) -> QuarantineItem:
    """Record an item in quarantine, its class taken from its reason (ML.A.504(a), (c))."""
    _not_future(quarantined_on, "The Day It Went Into Quarantine")
    if reason not in QuarantineReason.values:
        raise RefusedError("Choose the Reason of ML.A.504")
    if (
        location.organisation_id != organisation.id
        or location.kind != LocationKind.QUARANTINE
        or not location.secure
        or not location.active
        or not location.holds_components
    ):
        # CAO.A.030(b); AMC1 CAO.A.030(k), (n); M.A.504(a); 145.A.42(c)(i).
        raise RefusedError("Choose a Secure Quarantine Location That Holds Components")
    if receipt is not None:
        disposition = getattr(receipt, "disposition", None)
        if disposition is None or disposition.outcome != Destination.QUARANTINE:
            raise RefusedError("Only a Receipt That Goods In Quarantined Can Be Linked")
        if QuarantineItem.objects.filter(receipt=receipt).exists():
            raise RefusedError("This Receipt Is Already in the Quarantine Register")
        if quarantined_on < disposition.disposition_on:
            raise RefusedError("The Item Cannot Be in Quarantine Before Goods In Moved It There")
    return QuarantineItem.objects.create(
        organisation=organisation,
        item=item.strip(),
        identity=identity.strip(),
        classification=classification_of(reason),
        reason=reason,
        detail=detail.strip(),
        source=source.strip(),
        quarantined_on=quarantined_on,
        location=location,
        location_name=location.name,
        tag=tag.strip(),
        receipt=receipt,
        aircraft=aircraft,
    )


def current_decision(item: QuarantineItem) -> QuarantineDecision | None:
    """Return the decision that stands: the latest by its day, then as recorded."""
    return item.decisions.order_by("-decided_on", "-recorded_at", "-id").first()


def _lock(item: QuarantineItem) -> QuarantineItem:
    # The application may not update these rows, so the item is locked by its key.
    with connection.cursor() as cursor:
        cursor.execute("SELECT logistics_lock_stock('quarantine', %s)", [item.pk])
    return QuarantineItem.objects.get(pk=item.pk)


@transaction.atomic
def decide(
    item: QuarantineItem,
    *,
    decision: str,
    decided_on: date,
    decided_by: Person,
    basis: str,
    reentry_basis: str = "",
) -> QuarantineDecision:
    """Record a decision on an item by the person who holds the responsibility for it."""
    item = _lock(item)
    if QuarantineCompletion.objects.filter(item=item).exists():
        raise RefusedError("What Was Decided Has Been Done. The Item Is No Longer in Quarantine")
    kind = QuarantineClass(item.classification)
    if decision not in ALLOWED[kind]:
        raise RefusedError(f"{decision} Is Not a Decision for an {kind.label} Item")
    _not_future(decided_on, "The Decision")
    if decided_on < item.quarantined_on:
        raise RefusedError("The Decision Cannot Be Before the Item Went Into Quarantine")
    latest = current_decision(item)
    if latest is not None and decided_on < latest.decided_on:
        raise RefusedError("A Decision Cannot Be Dated Before the Decision That Stands")
    reentry_basis = reentry_basis.strip()
    if kind == QuarantineClass.UNSALVAGEABLE and decision == QuarantineDecisionKind.MAINTAIN:
        if not reentry_basis:
            # ML.A.504(c); M.A.504(b); 145.A.42(c)(ii).
            raise RefusedError(
                "An Unsalvageable Item Is Maintained Only on an Extended Life Limit or an "
                "Approved Repair. Give Its Reference"
            )
    elif reentry_basis:
        raise RefusedError(
            "An Extended Life Limit or Approved Repair Is Given Only to Maintain an "
            "Unsalvageable Item"
        )
    organisation = Organisation.objects.get(pk=item.organisation_id)
    _person_on(decided_by, organisation, decided_on)
    duty = DECIDES[kind]
    appointment = held_by(decided_by, duty, decided_on)
    if appointment is None:
        raise RefusedError(
            f"{decided_by.full_name} Is Not Named for {duty.label} on That Day. "
            "Name the Person on the Quarantine and Scrap Page First"
        )
    return QuarantineDecision.objects.create(
        organisation=organisation,
        item=item,
        decision=decision,
        decided_on=decided_on,
        decided_by=decided_by,
        decided_by_name=decided_by.full_name,
        decided_by_licence=decided_by.licence,
        responsibility=appointment,
        basis=basis.strip(),
        reentry_basis=reentry_basis,
    )


@transaction.atomic
def complete(
    item: QuarantineItem,
    *,
    completed_on: date,
    done: str,
    evidence: str,
    recipient: str = "",
    record_reference: str = "",
) -> QuarantineCompletion:
    """Record what was done to carry out the decision that stands. Recorded once."""
    item = _lock(item)
    if QuarantineCompletion.objects.filter(item=item).exists():
        raise RefusedError("What Was Done Is Already Recorded")
    decision = current_decision(item)
    if decision is None:
        raise RefusedError("Record the Decision First")
    if decision.decision == QuarantineDecisionKind.STORE:
        raise RefusedError("An Item Decided to Be Stored Stays in Quarantine Until a New Decision")
    _not_future(completed_on, "The Day It Was Done")
    if completed_on < decision.decided_on:
        raise RefusedError("It Cannot Be Done Before It Was Decided")
    recipient = recipient.strip()
    record_reference = record_reference.strip()
    needs_recipient = {
        QuarantineDecisionKind.MAINTAIN: "Name the Maintenance Organisation It Was Sent To",
        QuarantineDecisionKind.OWNER: "Name the Owner Custody Was Transferred To",
        QuarantineDecisionKind.TRAINING: "Name the Organisation for Training or Research",
        QuarantineDecisionKind.RETURN: "Name the Supplier It Was Returned To",
    }
    if (message := needs_recipient.get(QuarantineDecisionKind(decision.decision))) and (
        not recipient
    ):
        raise RefusedError(message)
    if decision.decision == QuarantineDecisionKind.OWNER and not record_reference:
        # ML.A.504(b)(2): the transfer is documented in the records of ML.A.305.
        raise RefusedError(
            "Give the Entry in the Aircraft Continuing Airworthiness Records That Documents "
            "the Transfer"
        )
    return QuarantineCompletion.objects.create(
        organisation_id=item.organisation_id,
        item=item,
        decision=decision,
        completed_on=completed_on,
        done=done.strip(),
        recipient=recipient,
        record_reference=record_reference,
        evidence=evidence.strip(),
    )


def status(item: QuarantineItem) -> str:
    """Return what the item is waiting for, or what became of it."""
    completion = getattr(item, "completion", None)
    if completion is not None:
        return DONE[QuarantineDecisionKind(completion.decision.decision)]
    decision = current_decision(item)
    if decision is None:
        return "Awaiting Decision"
    return WAITING[QuarantineDecisionKind(decision.decision)]


@dataclass(frozen=True)
class Line:
    item: QuarantineItem
    decision: QuarantineDecision | None
    completion: QuarantineCompletion | None
    status: str

    @property
    def open(self) -> bool:
        return self.completion is None


def _order(line: Line) -> tuple[int, int, date, str]:
    waiting = STATUS_ORDER.index(line.status) if line.status in STATUS_ORDER else len(STATUS_ORDER)
    return (0 if line.open else 1, waiting, line.item.quarantined_on, line.item.item)


def register(organisation: Organisation) -> dict[str, list[Line]]:
    """Return every item by class: what is still in quarantine first, worst first."""
    lines: dict[str, list[Line]] = {kind.value: [] for kind in QuarantineClass}
    items = QuarantineItem.objects.filter(organisation=organisation).select_related(
        "completion", "completion__decision", "location"
    )
    for item in items:
        completion = getattr(item, "completion", None)
        decision = current_decision(item)
        lines[item.classification].append(Line(item, decision, completion, status(item)))
    for kind in lines:
        lines[kind].sort(key=_order)
    return lines


def returned_to_suppliers(organisation: Organisation) -> list[Receipt]:
    """Return what Goods In returned to the supplier, newest first (the Receiving board)."""
    return list(
        Receipt.objects.filter(
            organisation=organisation, disposition__outcome=Destination.RETURN
        ).select_related("disposition")
    )


def responsibilities(organisation: Organisation, day: date) -> list[QuarantineResponsibility]:
    """Return every appointment, those in force first, by responsibility."""
    found = list(
        QuarantineResponsibility.objects.filter(organisation=organisation).select_related(
            "end", "person"
        )
    )
    duties = list(QuarantineDuty.values)

    def ended(one: QuarantineResponsibility) -> bool:
        end = getattr(one, "end", None)
        return end is not None and end.ends_on < day

    found.sort(key=lambda one: (ended(one), duties.index(one.duty), one.person_name))
    return found


def in_force(responsibility: QuarantineResponsibility, day: date) -> bool:
    end = getattr(responsibility, "end", None)
    return responsibility.starts_on <= day and (end is None or end.ends_on >= day)
