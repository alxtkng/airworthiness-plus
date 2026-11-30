"""List the parts the exposition allows, record each fabrication and its inspection.

CAO.A.020(c), 145.A.42(b)(iii), CAO.A.070(a); AMC1 145.A.42(b)(iii). The Part-CAO rule has
no AMC of its own; the Civil Aviation Authority's example exposition, C.8, follows the
Part-145 AMC, and the system applies it to both (Decisions.md, Phase 4.5).
"""

from dataclasses import dataclass
from datetime import date

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.fabrication.models import (
    DataSource,
    FabricatedPart,
    FabricationInspection,
    FabricationScope,
    InspectionOutcome,
)
from airworthiness_plus.logistics.services import maintenance_approvals
from airworthiness_plus.organisations.models import Approval, Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.planning.models import WorkPackage


class RefusedError(ValueError):
    """What was sent does not agree with the regulation or the records."""


def _not_future(day: date, what: str) -> None:
    if day > aircraft_services.today():
        raise RefusedError(f"{what} Cannot Be in the Future")


def _approval_on(organisation: Organisation, kind: str, day: date) -> tuple[Approval, str]:
    for approval in maintenance_approvals(organisation, day):
        if approval.approval == kind and (reference := approval.reference_on(day)):
            return approval, reference
    raise RefusedError(f"The Organisation Held No {kind} Maintenance Approval on This Day")


def _person_on(person: Person, organisation: Organisation, day: date) -> None:
    if person.organisation_id != organisation.id:
        raise RefusedError("Choose a Person of This Organisation")
    if (person.joined_on and person.joined_on > day) or (person.left_on and person.left_on < day):
        raise RefusedError(f"{person.full_name} Was Not With the Organisation on That Day")


@transaction.atomic
def list_scope(
    organisation: Organisation,
    *,
    approval: str,
    kind: str,
    exposition_reference: str,
    listed_on: date,
) -> FabricationScope:
    """Record a kind of part the exposition lets the organisation fabricate."""
    _not_future(listed_on, "The Day It Was Listed")
    term, reference = _approval_on(organisation, approval, listed_on)
    return FabricationScope.objects.create(
        organisation=organisation,
        approval=term,
        approval_reference=reference,
        kind=kind.strip(),
        exposition_reference=exposition_reference.strip(),
        listed_on=listed_on,
    )


@transaction.atomic
def fabricate(
    organisation: Organisation,
    *,
    scope: FabricationScope,
    part_number: str,
    description: str,
    quantity: int,
    data_reference: str,
    data_source: str,
    material: str,
    processes: str,
    processes_held: bool,
    marking: str,
    fabricated_on: date,
    fabricated_by: Person,
    record_reference: str,
    package: WorkPackage | None = None,
) -> FabricatedPart:
    """Record parts fabricated to approved data within the listed scope (CAO.A.020(c))."""
    if scope.organisation_id != organisation.id:
        raise RefusedError("Choose a Kind of Part Listed for This Organisation")
    _not_future(fabricated_on, "The Fabrication")
    if fabricated_on < scope.listed_on:
        raise RefusedError("The Kind of Part Was Not Yet Listed in the Exposition on That Day")
    if not any(
        approval.pk == scope.approval_id
        for approval in maintenance_approvals(organisation, fabricated_on)
    ):
        raise RefusedError("The Approval the Kind of Part Is Listed Under Was Not Held That Day")
    if data_source not in DataSource.values:
        # AMC1 145.A.42(b)(iii)(c).
        raise RefusedError("Choose Who Approved the Data")
    if not processes_held:
        # AMC1 145.A.42(b)(iii)(f): a process the organisation lacks means it cannot make it.
        raise RefusedError(
            "The Part Is Not Fabricated Where a Process or Inspection the Data Requires Is "
            "Not Available Within the Organisation"
        )
    if package is not None and package.organisation_id != organisation.id:
        raise RefusedError("Choose a Work Package of This Organisation")
    _person_on(fabricated_by, organisation, fabricated_on)
    return FabricatedPart.objects.create(
        organisation=organisation,
        scope=scope,
        part_number=part_number.strip(),
        description=description.strip(),
        quantity=quantity,
        data_reference=data_reference.strip(),
        data_source=data_source,
        material=material.strip(),
        processes=processes.strip(),
        processes_held=processes_held,
        marking=marking.strip(),
        package=package,
        fabricated_on=fabricated_on,
        fabricated_by=fabricated_by,
        fabricated_by_name=fabricated_by.full_name,
        record_reference=record_reference.strip(),
    )


@transaction.atomic
def inspect(
    part: FabricatedPart, *, inspected_on: date, inspector: Person, outcome: str, statement: str
) -> FabricationInspection:
    """Record the inspection that states whether the part conforms. Recorded once."""
    if FabricationInspection.objects.filter(part=part).exists():
        raise RefusedError("The Part Has Already Been Inspected")
    _not_future(inspected_on, "The Inspection")
    if inspected_on < part.fabricated_on:
        raise RefusedError("A Part Cannot Be Inspected Before It Was Fabricated")
    if inspector.pk == part.fabricated_by_id:
        # AMC1 145.A.42(b)(iii)(i): separately, and preferably independently. Ours: always.
        raise RefusedError("The Part Is Inspected by Someone Other Than Whoever Fabricated It")
    organisation = Organisation.objects.get(pk=part.organisation_id)
    _person_on(inspector, organisation, inspected_on)
    if outcome not in InspectionOutcome.values:
        raise RefusedError("Choose the Outcome")
    return FabricationInspection.objects.create(
        organisation=organisation,
        part=part,
        inspected_on=inspected_on,
        inspector=inspector,
        inspector_name=inspector.full_name,
        outcome=outcome,
        statement=statement.strip(),
    )


def status(part: FabricatedPart) -> str:
    inspection = getattr(part, "inspection", None)
    if inspection is None:
        return "Awaiting Inspection"
    if inspection.outcome == InspectionOutcome.CONFORMS:
        return "Fit for Use Within the Organisation"
    return "Rejected"


@dataclass(frozen=True)
class Line:
    part: FabricatedPart
    status: str


def register(organisation: Organisation) -> list[Line]:
    order = {"Awaiting Inspection": 0, "Rejected": 1, "Fit for Use Within the Organisation": 2}
    lines = [
        Line(part, status(part))
        for part in FabricatedPart.objects.filter(organisation=organisation).select_related(
            "scope", "inspection", "package"
        )
    ]
    lines.sort(key=lambda line: (order[line.status], line.part.part_number))
    return lines
