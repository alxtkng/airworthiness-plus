"""Record minimum equipment lists, notify them, and link deferrals made under them.

NCO.GEN.155(a), (b); AMC1 NCO.GEN.155(b), (c)(2), (d)(1), (g)(2); ML.A.301(b); ML.A.403(b)(2),
(c). The list belongs to the aircraft's operator; the organisation keeps its record as part
of continuing airworthiness management (CAO.A.075(a); AMC1 CAO.A.025 D.2).
"""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.defects.models import Basis, Decision, Defect
from airworthiness_plus.equipment_lists.models import (
    EquipmentItem,
    EquipmentList,
    ListDeferral,
    ListNotice,
)
from airworthiness_plus.organisations.models import Organisation
from airworthiness_rules.dates import days_between
from airworthiness_rules.intervals import Limit, Unit
from airworthiness_rules.programme import Thresholds, limit_flag

# AMC1 NCO.GEN.155(b): 90 days from the effective date of the change to the master list.
NOTIFY_DAYS = 90


class RefusedError(ValueError):
    """What was sent does not agree with the regulation or the records."""


def _not_future(day: date, what: str) -> None:
    if day > aircraft_services.today():
        raise RefusedError(f"{what} Cannot Be in the Future")


@transaction.atomic
def record_list(
    organisation: Organisation,
    *,
    aircraft: Aircraft,
    reference: str,
    revision: str,
    master_list: str,
    effective_on: date,
    master_change_on: date | None = None,
) -> EquipmentList:
    """Record a revision of an aircraft's minimum equipment list (NCO.GEN.155(a))."""
    if aircraft.organisation_id != organisation.id:
        raise RefusedError("Choose an Aircraft of This Organisation")
    _not_future(effective_on, "The Effective Day")
    if master_change_on is not None and master_change_on > effective_on:
        raise RefusedError("The Master List Change Cannot Be After the List It Led To")
    if EquipmentList.objects.filter(
        aircraft=aircraft, reference__iexact=reference.strip(), revision__iexact=revision.strip()
    ).exists():
        raise RefusedError("This Revision of the List Is Already Recorded")
    return EquipmentList.objects.create(
        organisation=organisation,
        aircraft=aircraft,
        reference=reference.strip(),
        revision=revision.strip(),
        master_list=master_list.strip(),
        effective_on=effective_on,
        master_change_on=master_change_on,
    )


def in_force(aircraft: Aircraft, day: date) -> EquipmentList | None:
    """Return the revision in force on ``day``: the latest effective on or before it."""
    return (
        EquipmentList.objects.filter(aircraft=aircraft, effective_on__lte=day)
        .order_by("-effective_on", "-recorded_at")
        .first()
    )


@transaction.atomic
def record_notice(equipment_list: EquipmentList, *, notified_on: date, evidence: str) -> ListNotice:
    """Record that the list was notified to the Civil Aviation Authority (NCO.GEN.155(b))."""
    if ListNotice.objects.filter(equipment_list=equipment_list).exists():
        raise RefusedError("The Notice of This Revision Is Already Recorded")
    _not_future(notified_on, "The Notice")
    floor = equipment_list.master_change_on or equipment_list.effective_on
    if notified_on < min(floor, equipment_list.effective_on):
        raise RefusedError("The List Cannot Be Notified Before It Existed")
    return ListNotice.objects.create(
        organisation_id=equipment_list.organisation_id,
        equipment_list=equipment_list,
        notified_on=notified_on,
        evidence=evidence.strip(),
    )


@dataclass(frozen=True)
class Notice:
    notified_on: date | None
    due_on: date | None
    days: int | None
    flag: str


def notice(equipment_list: EquipmentList, today: date, lead_days: int) -> Notice:
    """When the revision is to be notified: 90 days from the master list's change."""
    done = ListNotice.objects.filter(equipment_list=equipment_list).first()
    if done is not None:
        return Notice(done.notified_on, None, None, "")
    if equipment_list.master_change_on is None:
        # NCO.GEN.155(b) gives no period for a list not led by a master list change.
        return Notice(None, None, None, "To Assess")
    due = equipment_list.master_change_on + timedelta(days=NOTIFY_DAYS)
    remaining = days_between(today, due)
    flag = limit_flag(Limit(Unit.CALENDAR, due, remaining), Thresholds(days=lead_days))
    return Notice(None, due, remaining, flag.value)


@transaction.atomic
def add_item(
    equipment_list: EquipmentList,
    *,
    chapter: int,
    number: str,
    title: str,
    required: int,
    interval: str,
    installed: int | None = None,
    interval_days: int | None = None,
    maintenance_procedure: str = "",
    operational_procedure: str = "",
) -> EquipmentItem:
    """Add an item to a revision of the list, with its interval and procedures."""
    if installed is not None and required > installed:
        raise RefusedError("More Cannot Be Required for Dispatch Than Are Installed")
    if EquipmentItem.objects.filter(
        equipment_list=equipment_list, number__iexact=number.strip()
    ).exists():
        raise RefusedError("This Item Is Already in the List")
    return EquipmentItem.objects.create(
        organisation_id=equipment_list.organisation_id,
        equipment_list=equipment_list,
        chapter=chapter,
        number=number.strip(),
        title=title.strip(),
        installed=installed,
        required=required,
        interval_days=interval_days,
        interval=interval.strip(),
        maintenance_procedure=maintenance_procedure.strip(),
        operational_procedure=operational_procedure.strip(),
    )


def latest_limit(defect: Defect, item: EquipmentItem) -> date | None:
    """The last day the item's interval allows, counted from the defect's first identification
    (ML.A.403(c)), or nothing if the list states no number of days."""
    if item.interval_days is None:
        return None
    return defect.found_on + timedelta(days=item.interval_days)


@transaction.atomic
def link_deferral(
    defect: Defect,
    *,
    item: EquipmentItem,
    evidence: str,
    procedure_done_on: date | None = None,
) -> ListDeferral:
    """Record that a deferral under ML.A.403(b)(2) was made under an item of the list in force."""
    if ListDeferral.objects.filter(defect=defect).exists():
        raise RefusedError("This Deferral Is Already Linked to the List")
    if defect.decision != Decision.DEFERRED or defect.basis != Basis.PILOT_LIST:
        raise RefusedError(
            "Only a Defect Deferred by the Pilot-in-Command Using the Minimum Equipment List "
            "Is Linked, ML.A.403(b)(2)"
        )
    equipment_list = item.equipment_list
    if equipment_list.aircraft_id != defect.aircraft_id:
        raise RefusedError("The Item Is Not in a List of This Aircraft")
    if in_force(defect.aircraft, defect.decided_on) != equipment_list:
        raise RefusedError("The Item Is Not in the Revision in Force on the Day of the Deferral")
    if item.chapter != defect.chapter:
        raise RefusedError("The Item Is Not of the Defect's ATA Chapter")
    latest = latest_limit(defect, item)
    if latest is not None and defect.limit_on is not None and defect.limit_on > latest:
        # AMC1 NCO.GEN.155(d)(1): the list's interval is the limit.
        raise RefusedError(
            f"The Defect's Limit Is After the Item's Rectification Interval Allows, "
            f"{latest.day} {latest:%B %Y}"
        )
    if item.maintenance_procedure:
        # AMC1 NCO.GEN.155(g)(2): before operating with the item inoperative.
        if procedure_done_on is None:
            raise RefusedError("Give the Day the Item's Maintenance Procedure Was Done")
        if procedure_done_on > defect.decided_on or procedure_done_on < defect.found_on:
            raise RefusedError(
                "The Maintenance Procedure Is Done Between Finding the Defect and Deferring It"
            )
    elif procedure_done_on is not None:
        raise RefusedError("The Item Has No Maintenance Procedure")
    return ListDeferral.objects.create(
        organisation_id=defect.organisation_id,
        defect=defect,
        item=item,
        procedure_done_on=procedure_done_on,
        evidence=evidence.strip(),
    )
