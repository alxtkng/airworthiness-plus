"""Fabrication of parts, worked by hand (REQ-475 to REQ-478).

CAO.A.020(c): a restricted range of parts, in conformity with maintenance data, for work
within the organisation's own facilities, as its exposition indicates. CAO.A.070(a): no
CAA Form 1 for them. AMC1 145.A.42(b)(iii)(c), (f), (i): approved data, every process
available, and an inspection apart from installation stating conformity.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from django.db import DatabaseError, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.fabrication import services
from airworthiness_plus.fabrication.models import (
    FabricatedPart,
    FabricationInspection,
    FabricationScope,
)
from airworthiness_plus.history.session import working_for
from airworthiness_plus.people.models import Person
from tests.support import Sample, get, post, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def ours(sample: Sample) -> Iterator[Sample]:
    with working_for(sample.ours.id, sample.lucy.id):
        yield sample


def person(name: str) -> str:
    return str(Person.objects.get(full_name=name).id)


def scope(sample: Sample, **values: str) -> FabricationScope:
    values = {
        "approval": "Part-CAO",
        "kind": "Bushes and Sleeves",
        "exposition_reference": "Exposition C.8",
        "listed_on": "2026-01-01",
    } | values
    response = post(signed_in(sample.lucy), "/stores/fabricated/scope/", **values)
    assert response.status_code == 302, response.content
    return FabricationScope.objects.get(kind=values["kind"])


BUSH = {
    "part_number": "[Bush Part Number]",
    "description": "Stabilator Pulley Bush",
    "quantity": "2",
    "data_reference": "Structural Repair Manual, Figure [Number], Revision [Revision]",
    "data_source": "Type Certificate Holder",
    "material": "[Bronze Specification], Batch [Batch Number]",
    "processes": "Machining and Dimensional Inspection",
    "processes_held": "on",
    "marking": "[Bush Part Number] UK.CAO.[Number]",
    "fabricated_on": "2026-11-16",
    "record_reference": "[Fabrication Record]",
}


def fabricate(sample: Sample, found: FabricationScope, **values: str) -> HttpResponse:
    values = BUSH | {"scope": str(found.id), "fabricated_by": person("Sam Patel")} | values
    return post(signed_in(sample.planner), "/stores/fabricated/add/", **values)


def test_a_part_is_made_within_the_listed_scope_to_approved_data(ours: Sample) -> None:
    """REQ-475, REQ-476. CAO.A.020(c); AMC1 145.A.42(b)(iii)(f): no part without its processes."""
    found = scope(ours)
    early = fabricate(ours, found, fabricated_on="2025-12-31")
    assert b"Not Yet Listed in the Exposition" in early.content
    lacking = fabricate(ours, found, processes_held="")
    assert b"Not Available Within the Organisation" in lacking.content
    assert fabricate(ours, found).status_code == 302
    part = FabricatedPart.objects.get()
    assert (part.fabricated_by_name, part.quantity) == ("Sam Patel", 2)
    assert services.status(part) == "Awaiting Inspection"
    page = get(signed_in(ours.reader), "/stores/fabricated/").content.decode()
    assert "Stabilator Pulley Bush" in page and "Awaiting Inspection" in page
    assert "not released on a CAA Form 1" in page
    assert "Record a Fabricated Part" not in page


def test_a_scope_is_listed_under_an_approval_held(ours: Sample) -> None:
    """REQ-475. 145.A.42(b)(iii) is the rule only for an organisation holding Part-145."""
    response = post(
        signed_in(ours.lucy),
        "/stores/fabricated/scope/",
        approval="Part-145",
        kind="Control Cables",
        exposition_reference="Exposition 2.30",
        listed_on="2026-01-01",
    )
    assert b"Held No Part-145 Maintenance Approval" in response.content
    refused = post(
        signed_in(ours.planner),
        "/stores/fabricated/scope/",
        approval="Part-CAO",
        kind="Control Cables",
        exposition_reference="Exposition C.8",
        listed_on="2026-01-01",
    )
    assert refused.status_code == 403


def test_the_inspection_is_by_another_person_and_states_conformity(ours: Sample) -> None:
    """REQ-477. AMC1 145.A.42(b)(iii)(i): separately, preferably independently; ours always."""
    fabricate(ours, scope(ours))
    part = FabricatedPart.objects.get()
    inspect = f"/stores/fabricated/{part.id}/inspect/"
    planner = signed_in(ours.planner)
    values = {
        "inspected_on": "2026-11-17",
        "inspector": person("Sam Patel"),
        "outcome": "Conforms to the Approved Data",
        "statement": "Dimensions and Material Checked Against Figure [Number]",
    }
    assert b"Someone Other Than Whoever Fabricated It" in post(planner, inspect, **values).content
    before = values | {"inspector": person("Chris Moore"), "inspected_on": "2026-11-15"}
    assert b"Before It Was Fabricated" in post(planner, inspect, **before).content
    assert (
        post(planner, inspect, **(values | {"inspector": person("Chris Moore")})).status_code == 302
    )
    assert services.status(part) == "Fit for Use Within the Organisation"
    assert b"Already Been Inspected" in post(planner, inspect, **values).content
    with pytest.raises(DatabaseError), transaction.atomic():
        FabricationInspection.objects.filter(part=part).update(outcome="Does Not Conform")


def test_the_database_refuses_an_inspection_by_whoever_made_it(ours: Sample) -> None:
    """REQ-477. Held by the database as well as the service, whoever asks."""
    fabricate(ours, scope(ours))
    part = FabricatedPart.objects.get()
    with pytest.raises(DatabaseError), transaction.atomic():
        FabricationInspection.objects.create(
            organisation=ours.ours,
            part=part,
            inspected_on=TODAY,
            inspector=part.fabricated_by,
            inspector_name="Sam Patel",
            outcome="Conforms to the Approved Data",
            statement="Self-Inspected",
        )


def test_a_part_that_does_not_conform_is_rejected_and_kept(ours: Sample) -> None:
    """REQ-477, REQ-478. A rejected part stays in the record, shown as Rejected."""
    fabricate(ours, scope(ours))
    part = FabricatedPart.objects.get()
    post(
        signed_in(ours.planner),
        f"/stores/fabricated/{part.id}/inspect/",
        inspected_on="2026-11-17",
        inspector=person("Chris Moore"),
        outcome="Does Not Conform",
        statement="Bore Oversize",
    )
    assert services.status(part) == "Rejected"
    detail = get(signed_in(ours.reader), f"/stores/fabricated/{part.id}/").content.decode()
    assert "Bore Oversize" in detail
    assert "Not Released on a CAA Form 1; for Use Within the Organisation Only" in detail
    assert get(signed_in(ours.stranger), f"/stores/fabricated/{part.id}/").status_code == 404


def test_the_sample_is_added_once(sample: Sample) -> None:
    """REQ-475 to REQ-477. Ours: two kinds of the example exposition's C.8 and one bush."""
    from airworthiness_plus.sample import procedures

    assert procedures.add_fabrication(sample.ours, sample.administrator) == 1
    assert procedures.add_fabrication(sample.ours, sample.administrator) == 0
    with working_for(sample.ours.id, sample.lucy.id):
        assert [line.status for line in services.register(sample.ours)] == [
            "Fit for Use Within the Organisation"
        ]
        assert FabricationScope.objects.count() == 2
        part = FabricatedPart.objects.get()
        assert part.quantity == 2
        assert (part.inspection.inspected_on - part.fabricated_on).days == 1
