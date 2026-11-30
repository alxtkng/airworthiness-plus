"""Minimum equipment lists and deferrals under them, worked by hand (REQ-479 to REQ-483).

NCO.GEN.155(a), (b): an MEL for each aircraft, based on the master list, notified to the
Civil Aviation Authority with each amendment. AMC1 NCO.GEN.155(b): after a change to the
master list, notified within 90 days of its effective date; (d)(1) a rectification interval
for each item; (g)(2) the maintenance procedure done before operating with the item
inoperative. ML.A.403(b)(2), (c): the pilot defers using the list, and the limit runs from
first identification.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from django.db import DatabaseError, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.defects import services as defect_services
from airworthiness_plus.defects.models import Basis, Decision, Defect
from airworthiness_plus.equipment_lists import services
from airworthiness_plus.equipment_lists.models import EquipmentItem, EquipmentList, ListDeferral
from airworthiness_plus.history.session import working_for
from tests.support import Sample, add_sample_fleet, get, post, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def fleet(sample: Sample) -> Iterator[dict[str, Aircraft]]:
    fleet = add_sample_fleet(sample)
    with working_for(sample.ours.id, sample.lucy.id):
        yield fleet


def record_list(sample: Sample, aircraft: Aircraft, **values: str) -> EquipmentList:
    values = {
        "aircraft": str(aircraft.id),
        "reference": "[MEL Reference G-BXYZ]",
        "revision": "2",
        "master_list": "[Master List Reference], Revision [Revision]",
        "effective_on": "2026-10-01",
        "master_change_on": "2026-09-01",
    } | values
    response = post(signed_in(sample.lucy), "/defects/equipment-lists/add/", **values)
    assert response.status_code == 302, response.content
    return EquipmentList.objects.get(pk=response["Location"].split("/")[-2])


def add_item(sample: Sample, found: EquipmentList, **values: str) -> HttpResponse:
    values = {
        "chapter": "33",
        "number": "1",
        "title": "Landing Light",
        "installed": "2",
        "required": "1",
        "interval": "Category C",
        "interval_days": "10",
        "operational_procedure": "Day Only",
    } | values
    return post(signed_in(sample.lucy), f"/defects/equipment-lists/{found.id}/items/", **values)


def defect(
    aircraft: Aircraft,
    *,
    limit: date,
    found_on: date = date(2026, 11, 10),
    title: str = "Left Landing Light Inoperative",
) -> Defect:
    return defect_services.record_defect(
        aircraft,
        title=title,
        found_on=found_on,
        chapter=33,
        system="Lights",
        decision=Decision.DEFERRED,
        decided_on=found_on,
        basis=Basis.PILOT_LIST,
        data_limit_on=limit,
    )


def test_a_list_after_a_master_list_change_is_notified_within_90_days(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-479, REQ-480. Master list change effective 1 September 2026: notified by
    30 November 2026, 12 days from 18 November, so Due Soon."""
    found = record_list(sample, fleet["G-BXYZ"])
    notice = services.notice(found, TODAY, 30)
    assert (notice.due_on, notice.days, notice.flag) == (date(2026, 11, 30), 12, "Due Soon")
    assert services.notice(found, date(2026, 12, 1), 30).flag == "Overdue"
    page = get(signed_in(sample.reader), "/defects/equipment-lists/").content.decode()
    assert "[MEL Reference G-BXYZ]" in page and "30 November 2026" in page
    assert "Record a Minimum Equipment List" not in page
    manager = signed_in(sample.lucy)
    notify = f"/defects/equipment-lists/{found.id}/notice/"
    assert post(manager, notify, notified_on="2026-11-18", evidence="[Email]").status_code == 302
    assert services.notice(found, TODAY, 30).notified_on == TODAY
    assert (
        b"Already Recorded" in post(manager, notify, notified_on="2026-11-18", evidence="x").content
    )
    later = record_list(
        sample, fleet["G-BXYZ"], revision="3", effective_on="2026-11-15", master_change_on=""
    )
    assert services.in_force(fleet["G-BXYZ"], TODAY) == later
    assert services.in_force(fleet["G-BXYZ"], date(2026, 11, 14)) == found
    assert services.notice(later, TODAY, 30).flag == "To Assess"


def test_an_item_needs_no_more_required_than_installed(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-481. AMC1 NCO.GEN.155(c), (d)(1): an item with its interval and procedures."""
    found = record_list(sample, fleet["G-BXYZ"])
    assert b"More Cannot Be Required" in add_item(sample, found, required="3").content
    assert add_item(sample, found).status_code == 302
    assert b"Already in the List" in add_item(sample, found).content
    assert EquipmentItem.objects.get().interval_days == 10


def test_a_deferral_under_the_list_keeps_to_its_interval_and_procedure(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-482. Found 10 November 2026; a 10-day interval allows a limit to 20 November."""
    bxyz = fleet["G-BXYZ"]
    found = record_list(sample, bxyz)
    add_item(sample, found, maintenance_procedure="Lamp Isolated and Placarded")
    item = EquipmentItem.objects.get()
    too_long = defect(bxyz, limit=date(2026, 11, 21), title="Right Landing Light Inoperative")
    within = defect(bxyz, limit=date(2026, 11, 20))
    link = f"/defects/equipment-lists/{found.id}/deferrals/"
    planner = signed_in(sample.planner)
    values = {"item": str(item.id), "evidence": "[Technical Log Page]"}
    refused = post(planner, link, defect=str(too_long.id), procedure_done_on="2026-11-10", **values)
    assert b"Interval Allows, 20 November 2026" in refused.content
    missing = post(planner, link, defect=str(within.id), **values)
    assert b"Maintenance Procedure Was Done" in missing.content
    late = post(planner, link, defect=str(within.id), procedure_done_on="2026-11-11", **values)
    assert b"Between Finding the Defect and Deferring It" in late.content
    assert (
        post(
            planner, link, defect=str(within.id), procedure_done_on="2026-11-10", **values
        ).status_code
        == 302
    )
    page = get(signed_in(sample.reader), f"/defects/equipment-lists/{found.id}/").content.decode()
    assert "Left Landing Light Inoperative" in page and "[Technical Log Page]" in page


def test_only_a_deferral_under_the_list_of_the_aircraft_in_force_is_linked(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-482. ML.A.403(b)(2); the revision in force on the day of the deferral."""
    bxyz = fleet["G-BXYZ"]
    found = record_list(sample, bxyz)
    add_item(sample, found)
    item = EquipmentItem.objects.get()
    early = defect(bxyz, limit=date(2026, 9, 25), found_on=date(2026, 9, 20))
    with pytest.raises(services.RefusedError, match="Revision in Force"):
        services.link_deferral(early, item=item, evidence="[Page]")
    other = defect(fleet["G-ABCD"], limit=date(2026, 11, 20))
    with pytest.raises(services.RefusedError, match="List of This Aircraft"):
        services.link_deferral(other, item=item, evidence="[Page]")
    by_pilot = defect_services.record_defect(
        bxyz,
        title="Cabin Light",
        found_on=date(2026, 11, 10),
        chapter=33,
        system="Lights",
        decision=Decision.DEFERRED,
        decided_on=date(2026, 11, 10),
        basis=Basis.PILOT_NON_REQUIRED,
    )
    with pytest.raises(services.RefusedError, match=r"ML.A.403\(b\)\(2\)"):
        services.link_deferral(by_pilot, item=item, evidence="[Page]")
    with pytest.raises(DatabaseError), transaction.atomic():
        ListDeferral.objects.create(
            organisation=sample.ours, defect=by_pilot, item=item, evidence="Direct"
        )


def test_lists_follow_the_role_matrix_and_the_organisation(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-483. The manager records lists; others read; another organisation sees nothing."""
    found = record_list(sample, fleet["G-BXYZ"])
    assert post(signed_in(sample.planner), "/defects/equipment-lists/add/").status_code == 403
    assert (
        get(signed_in(sample.stranger), f"/defects/equipment-lists/{found.id}/").status_code == 404
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        EquipmentList.objects.filter(pk=found.pk).update(revision="9")


def test_the_sample_list_is_added_once(sample: Sample, fleet: dict[str, Aircraft]) -> None:
    """REQ-479 to REQ-482. Ours: G-BXYZ's list, notified, with the landing light item."""
    from airworthiness_plus.sample import procedures

    assert procedures.add_equipment_lists(sample.ours, sample.administrator) == 1
    assert procedures.add_equipment_lists(sample.ours, sample.administrator) == 0
    found = EquipmentList.objects.get()
    assert services.notice(found, TODAY, 30).notified_on == date(2026, 10, 2)
    assert sorted(found.items.values_list("installed", "required", "interval_days")) == [
        (2, 1, 10),
        (2, 1, 10),
    ]
