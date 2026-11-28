"""The illustrative Stores locations, appointments and postings of the primary sample.

``add`` gives the two locations Goods In named, and posts nothing, so RX-002 stays
Awaiting Stock Posting and the demonstration starts from the approved contract.
``add_postings`` then gives Lucy Grant fictitious Stores appointments, a hangar oil
store, engine oil RX-006 posted as 24 L and bolts RX-007 posted at 50 with a count of
46 left for an authorised adjustment (REQ-358). RX-004 stays a quarantine hold.
"""

from datetime import date, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.history.session import working_for
from airworthiness_plus.logistics import receiving, services, stock_appointments, stores
from airworthiness_plus.logistics.models import (
    CheckKind,
    CheckOutcome,
    Destination,
    DocumentKind,
    ItemClass,
    LocationKind,
    Receipt,
    ShelfLifeBasis,
    ShelfLifeRule,
    StockDuty,
    StockUnit,
    StoreLocation,
)
from airworthiness_plus.organisations.models import ApprovalType, Organisation
from airworthiness_plus.people.models import Person, StaffGroup

# The primary sample's approval reference and day (sample.build), kept here to avoid a cycle.
APPROVAL_REFERENCE = "UK.CAO.[Number]"
DAY = date(2026, 11, 18)

LOCATIONS = (
    ("[Serviceable Stores Bay]", LocationKind.SERVICEABLE, "Dry, Controlled Temperature"),
    ("[Secure Quarantine Store]", LocationKind.QUARANTINE, "Locked, Access Restricted"),
)


def add(organisation: Organisation, actor: User) -> int:
    """Add the two sample locations once, to the primary sample organisation only."""
    if organisation.approval_reference != APPROVAL_REFERENCE:
        return 0
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if not services.maintenance_approvals(organisation, DAY):
            return 0
        count = 0
        for name, kind, conditions in LOCATIONS:
            if StoreLocation.objects.filter(organisation=organisation, name__iexact=name).exists():
                continue
            stores.add_location(
                organisation,
                name=name,
                kind=kind,
                holds_components=True,
                holds_standard_parts=kind == LocationKind.SERVICEABLE,
                holds_materials=kind == LocationKind.SERVICEABLE,
                secure=True,
                storage_conditions=conditions,
            )
            count += 1
        return count


RECEIVED = DAY - timedelta(days=1)
KEEPER = "lucy.grant@your-organisation.example"
AUTHORITY = "Fictitious sample exposition, Stores procedure 2.4, demonstration revision"
OIL_STORE = "Hangar Oil Store"


def submission(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"airworthiness-plus/sample/stores/{key}")


def _accepted(
    organisation: Organisation,
    inspector: Person,
    *,
    line: str,
    item: str,
    classification: ItemClass,
    quantity: int,
    source: str,
    reference: str,
    basis: str,
    manufacturing: str = "",
) -> Receipt:
    arrival = receiving.receive(
        organisation,
        item=item,
        received_on=RECEIVED,
        classification=classification,
        source=source,
        item_reference=reference,
        quantity=quantity,
        delivery_reference=line,
        release_document="Certificate of Conformity With the Delivery",
    )
    for kind in CheckKind:
        receiving.record_check(
            arrival,
            check=kind,
            outcome=CheckOutcome.PASS,
            checked_on=RECEIVED,
            evidence=f"Sample {kind.label} Checked for {line}",
        )
    receiving.dispose(
        arrival,
        approval=ApprovalType.PART_CAO,
        inspector=inspector,
        inspector_authority="[Sample Receiving Inspection Authorisation]",
        inspected_on=RECEIVED,
        disposition_on=RECEIVED,
        outcome=Destination.STORES,
        destination="[Stores]",
        evidence=f"Sample Conformity Evidence Matched to {line}",
        document_kind=DocumentKind.CONFORMITY,
        document_reference=f"[Sample Conformity Folder / {line}]",
        evidence_basis=basis,
        manufacturing_source=manufacturing,
        material_supplier_source=source if manufacturing else "",
    )
    return arrival


def add_postings(organisation: Organisation, administrator: User) -> int:
    """Add the fictitious appointments, an oil store and the RX-006 and RX-007 postings once."""
    with working_for(organisation.pk, administrator.pk), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if organisation.approval_reference != APPROVAL_REFERENCE:
            return 0
        if Receipt.objects.filter(delivery_reference__in=["RX-006", "RX-007"]).exists():
            return 0
        keeper = (
            Person.objects.select_related("user")
            .filter(user__username=KEEPER, user__is_active=True)
            .first()
        )
        inspectors = list(
            Person.objects.filter(full_name="Chris Moore", staff_group=StaffGroup.CERTIFYING)
        )
        approval = next(
            (
                one
                for one in services.maintenance_approvals(organisation, DAY)
                if one.approval == ApprovalType.PART_CAO
            ),
            None,
        )
        user = keeper.user if keeper is not None else None
        if (
            keeper is None
            or user is None
            or approval is None
            or len(inspectors) != 1
            or not all(
                user.may(action)
                for action in (
                    Action.MANAGE_STORE_LOCATIONS,
                    Action.POST_STOCK,
                    Action.COUNT_STOCK,
                    Action.ADJUST_STOCK,
                )
            )
        ):
            return 0
    with working_for(organisation.pk, user.pk), transaction.atomic():
        for duty in StockDuty:
            stock_appointments.appoint(
                user,
                request_id=submission(f"appointment-{duty}"),
                person=keeper,
                approval=approval,
                action=duty,
                starts_on=date(2026, 11, 1),
                ends_on=date(2099, 12, 31),
                evidence="Fictitious example of a signed Stores appointment",
            )
        bay = StoreLocation.objects.filter(name__iexact=LOCATIONS[0][0]).first()
        if bay is None:
            return 0
        oil_store = stores.add_location(
            organisation,
            name=OIL_STORE,
            kind=LocationKind.SERVICEABLE,
            holds_components=False,
            holds_standard_parts=False,
            holds_materials=True,
            secure=False,
            storage_conditions="Bunded cabinet, 5 to 30 °C",
        )
        assert oil_store.pk  # noqa: S101  created for the move between oil stores
        oil = _accepted(
            organisation,
            inspectors[0],
            line="RX-006",
            item="Engine Oil",
            classification=ItemClass.MATERIAL,
            quantity=24,
            source="[Oil Supplier]",
            reference="[Oil Specification], Batch [Oil Batch Number], 24 One-Litre Bottles",
            basis="[Oil Specification]",
            manufacturing="[Oil Manufacturer]",
        )
        bolts = _accepted(
            organisation,
            inspectors[0],
            line="RX-007",
            item="Bolts",
            classification=ItemClass.STANDARD,
            quantity=50,
            source="[Parts Distributor]",
            reference="[Bolt Standard], Batch [Bolt Batch Number]",
            basis="[Bolt Standard]",
        )
        for arrival, values in (
            (
                oil,
                {
                    "unit": StockUnit.LITRE,
                    "specification": "[Oil Specification]",
                    "batch_number": "[Oil Batch Number]",
                    "shelf_life_basis": ShelfLifeBasis.DATED,
                    "shelf_life_to": date(2029, 8, 31),
                    "shelf_life_rule": ShelfLifeRule.THROUGH,
                    "location": bay,
                },
            ),
            (
                bolts,
                {
                    "unit": StockUnit.EACH,
                    "specification": "[Bolt Standard]",
                    "batch_number": "[Bolt Batch Number]",
                    "shelf_life_basis": ShelfLifeBasis.NOT_APPLICABLE,
                    "location": bay,
                },
            ),
        ):
            decision = arrival.disposition
            stores.resolve(
                decision,
                actor=keeper,
                authority=AUTHORITY,
                evidence=f"Fictitious example. Conformity evidence and label for "
                f"{arrival.delivery_reference} checked against the receipt",
                evidence_on=DAY,
                **values,  # type: ignore[arg-type]
            )
            stores.post(decision, actor=keeper, authority=AUTHORITY, posted_on=DAY)
        stores.count(
            bolts.disposition.stock_posting,
            location=bay,
            counted_quantity="46",
            counted_on=DAY,
            counter=keeper,
            evidence="Fictitious example. Drawer counted at 46. Adjustment to be authorised",
        )
    return 2
