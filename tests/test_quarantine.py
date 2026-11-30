"""Quarantine and Scrap, worked by hand from the board and the sample (REQ-460 to REQ-463).

Each case cites its rule. ML.A.504(a) gives the five reasons a component is
unserviceable and (c) the two that make it unsalvageable; (b), (d) and (e) say what
may become of each. AMC1 CAO.A.030(m) asks for a named decision maker and the
traceability of the decision; (n) for a named person responsible for final disposal.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from django.db import DatabaseError, connection, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.logistics import quarantine, stores
from airworthiness_plus.logistics.models import LocationKind, StoreLocation
from airworthiness_plus.logistics.quarantine_models import (
    QuarantineClass,
    QuarantineDecision,
    QuarantineDuty,
    QuarantineItem,
    QuarantineReason,
)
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
        stores.add_location(
            sample.ours,
            name="[Secure Quarantine Store]",
            kind=LocationKind.QUARANTINE,
            holds_components=True,
            holds_standard_parts=False,
            holds_materials=False,
            secure=True,
        )
        stores.add_location(
            sample.ours,
            name="[Serviceable Stores Bay]",
            kind=LocationKind.SERVICEABLE,
            holds_components=True,
            holds_standard_parts=True,
            holds_materials=True,
            secure=False,
        )
        yield sample


def person(sample: Sample, name: str) -> Person:
    return Person.objects.get(organisation=sample.ours, full_name=name)


def location(sample: Sample, name: str = "[Secure Quarantine Store]") -> StoreLocation:
    return StoreLocation.objects.get(organisation=sample.ours, name=name)


def name(sample: Sample, who: str, duty: str, starts_on: date = date(2026, 1, 1)) -> None:
    quarantine.appoint(
        sample.ours,
        person=person(sample, who),
        duty=duty,
        starts_on=starts_on,
        procedure="Exposition C.3",
        evidence="[Appointment Reference]",
    )


ALTERNATOR = {
    "item": "Alternator",
    "identity": "Part Number [Part Number]",
    "reason": QuarantineReason.INFORMATION,
    "detail": "Suspected Unapproved Part, CAA Form 1 Does Not Match",
    "source": "Owner Supplied for G-FMNO",
    "quarantined_on": "2026-11-06",
    "tag": "Unserviceable Tag",
}

TRIM_CABLE = {
    "item": "Stabilator Trim Cable",
    "identity": "Part Number [Part Number]",
    "reason": QuarantineReason.NON_REPAIRABLE,
    "detail": "Frayed at Pulley",
    "source": "Removed From G-DGHI 15 November 2026, WP-2026-046",
    "quarantined_on": "2026-11-15",
    "tag": "Unsalvageable Tag",
}


def add(sample: Sample, values: dict[str, str]) -> QuarantineItem:
    response = post(
        signed_in(sample.planner),
        "/stores/quarantine/add/",
        **values,
        location=str(location(sample).id),
    )
    assert response.status_code == 302, response.content
    return QuarantineItem.objects.get(item=values["item"])


def decide(sample: Sample, item: QuarantineItem, **values: str) -> HttpResponse:
    return post(signed_in(sample.planner), f"/stores/quarantine/{item.id}/decide/", **values)


def test_the_class_follows_the_reason_of_ml_a_504(ours: Sample) -> None:
    """REQ-460. ML.A.504(a)(3) is unserviceable; a non-repairable defect, (c), unsalvageable."""
    alternator = add(ours, ALTERNATOR)
    cable = add(ours, TRIM_CABLE)
    assert alternator.classification == QuarantineClass.UNSERVICEABLE
    assert alternator.point == "ML.A.504(a)(3)"
    assert cable.classification == QuarantineClass.UNSALVAGEABLE
    assert cable.point == "ML.A.504(c)"
    assert quarantine.classification_of(QuarantineReason.CERTIFIED_LIFE) == "Unsalvageable"
    for reason in (
        QuarantineReason.LIFE,
        QuarantineReason.DIRECTIVE,
        QuarantineReason.DEFECT,
        QuarantineReason.INCIDENT,
    ):
        assert quarantine.classification_of(reason) == "Unserviceable"
    page = get(signed_in(ours.reader), "/stores/quarantine/").content.decode()
    assert "Alternator" in page and "Stabilator Trim Cable" in page
    assert "Awaiting Decision" in page
    assert "Quarantine an Item" not in page


def test_an_item_is_kept_only_in_a_secure_quarantine_location(ours: Sample) -> None:
    """REQ-460. CAO.A.030(b), AMC1 CAO.A.030(k): unserviceable items are kept apart, secured."""
    refused = post(
        signed_in(ours.planner),
        "/stores/quarantine/add/",
        **ALTERNATOR,
        location=str(location(ours, "[Serviceable Stores Bay]").id),
    )
    assert refused.status_code == 200
    assert QuarantineItem.objects.count() == 0
    # The database refuses it too, whoever asks.
    with pytest.raises(DatabaseError), transaction.atomic():
        QuarantineItem.objects.create(
            organisation=ours.ours,
            item="Alternator",
            identity="[Part Number]",
            classification=QuarantineClass.UNSERVICEABLE,
            reason=QuarantineReason.INFORMATION,
            detail="Found",
            source="Owner",
            quarantined_on=TODAY,
            location=location(ours, "[Serviceable Stores Bay]"),
            location_name="[Serviceable Stores Bay]",
            tag="Tag",
        )


def test_a_decision_is_made_by_the_person_named_for_it(ours: Sample) -> None:
    """REQ-461. AMC1 CAO.A.030(m)(1): the board names Chris Moore. Sam Patel is not named."""
    alternator = add(ours, ALTERNATOR)
    values = {
        "decision": "Store",
        "decided_on": "2026-11-07",
        "decided_by": str(person(ours, "Chris Moore").id),
        "basis": "Held for the Civil Aviation Authority",
    }
    refused = decide(ours, alternator, **values)
    assert b"Is Not Named for Decision on Unserviceable Components" in refused.content
    name(ours, "Chris Moore", QuarantineDuty.DECIDE)
    assert decide(ours, alternator, **values).status_code == 302
    stored = QuarantineDecision.objects.get(item=alternator)
    assert stored.decided_by_text == "Chris Moore, Part-66 B1.2"
    assert quarantine.status(alternator) == "Held in Secure Area"
    sam = dict(values, decided_by=str(person(ours, "Sam Patel").id))
    assert b"Is Not Named" in decide(ours, alternator, **sam).content
    # The name and licence are kept as they stood, written by the database whatever is sent.
    written = QuarantineDecision.objects.create(
        organisation=ours.ours,
        item=alternator,
        decision="Store",
        decided_on=TODAY,
        decided_by=person(ours, "Chris Moore"),
        decided_by_name="Someone Else",
        responsibility=stored.responsibility,
        basis="Still Held",
    )
    written.refresh_from_db()
    assert written.decided_by_text == "Chris Moore, Part-66 B1.2"
    # And refuses a decision by someone not named, whoever asks.
    with pytest.raises(DatabaseError), transaction.atomic():
        QuarantineDecision.objects.create(
            organisation=ours.ours,
            item=alternator,
            decision="Store",
            decided_on=TODAY,
            decided_by=person(ours, "Sam Patel"),
            decided_by_name="Sam Patel",
            responsibility=stored.responsibility,
            basis="Not named",
        )


def test_an_unsalvageable_item_needs_the_person_named_for_disposal(ours: Sample) -> None:
    """REQ-461. AMC1 CAO.A.030(n): unsalvageable items are decided by the person named for them."""
    cable = add(ours, TRIM_CABLE)
    name(ours, "Chris Moore", QuarantineDuty.DECIDE)
    values = {
        "decision": "Store",
        "decided_on": "2026-11-16",
        "decided_by": str(person(ours, "Chris Moore").id),
        "basis": "Retained for OR-2026-002 Follow-Up",
    }
    assert b"Unsalvageable Components and Final Disposal" in decide(ours, cable, **values).content
    name(ours, "Chris Moore", QuarantineDuty.DISPOSE)
    assert decide(ours, cable, **values).status_code == 302
    assert quarantine.status(cable) == "Held in Secure Area"


@pytest.mark.parametrize(
    ("values", "decision", "allowed"),
    [
        (ALTERNATOR, "Transfer Custody to the Owner", True),  # ML.A.504(b)(2)
        (ALTERNATOR, "Transfer for Training or Research", False),  # (e) is for unsalvageable
        (TRIM_CABLE, "Transfer for Training or Research", True),  # ML.A.504(e)
        (TRIM_CABLE, "Transfer Custody to the Owner", False),  # (b)(2) is for unserviceable
        (TRIM_CABLE, "Return to Supplier", False),
    ],
)
def test_what_each_class_may_become(
    ours: Sample, values: dict[str, str], decision: str, allowed: bool
) -> None:
    """REQ-461. ML.A.504(b), (d) and (e), as the decision offered to each class."""
    item = add(ours, values)
    name(ours, "Chris Moore", QuarantineDuty.DECIDE)
    name(ours, "Chris Moore", QuarantineDuty.DISPOSE)
    response = decide(
        ours,
        item,
        decision=decision,
        decided_on="2026-11-17",
        decided_by=str(person(ours, "Chris Moore").id),
        basis="Sample Decision",
    )
    assert (response.status_code == 302) is allowed
    assert QuarantineDecision.objects.filter(item=item).exists() is allowed


def test_an_unsalvageable_item_is_maintained_only_on_an_extended_limit_or_approved_repair(
    ours: Sample,
) -> None:
    """REQ-462. ML.A.504(c), M.A.504(b), 145.A.42(c)(ii): no re-entry otherwise."""
    cable = add(ours, TRIM_CABLE)
    name(ours, "Chris Moore", QuarantineDuty.DISPOSE)
    values = {
        "decision": "Maintain",
        "decided_on": "2026-11-17",
        "decided_by": str(person(ours, "Chris Moore").id),
        "basis": "Repair Scheme Available",
    }
    assert b"Extended Life Limit or an Approved Repair" in decide(ours, cable, **values).content
    approved = dict(values, reentry_basis="[Repair Approval Reference], ML.A.304")
    assert decide(ours, cable, **approved).status_code == 302
    with pytest.raises(DatabaseError), transaction.atomic():
        QuarantineDecision.objects.create(
            organisation=ours.ours,
            item=cable,
            decision="Maintain",
            decided_on=TODAY,
            decided_by=person(ours, "Chris Moore"),
            decided_by_name="Chris Moore",
            responsibility=QuarantineDecision.objects.get(item=cable).responsibility,
            basis="No basis",
        )


def test_what_was_done_ends_the_item_and_is_recorded_once(ours: Sample) -> None:
    """REQ-462. The spinner: Mutilate on 2 November, cut into pieces on 6 November 2026."""
    spinner = add(
        ours,
        dict(
            TRIM_CABLE,
            item="Propeller Spinner",
            detail="Cracked",
            source="Removed From G-CDEF 2 November 2026, WP-2026-043",
            quarantined_on="2026-11-02",
        ),
    )
    name(ours, "Chris Moore", QuarantineDuty.DISPOSE)
    planner = signed_in(ours.planner)
    complete = f"/stores/quarantine/{spinner.id}/complete/"
    done = {
        "completed_on": "2026-11-06",
        "done": "Cut Into Several Pieces",
        "evidence": "[Mutilation Record]",
    }
    assert b"Record the Decision First" in post(planner, complete, **done).content
    assert (
        decide(
            ours,
            spinner,
            decision="Mutilate",
            decided_on="2026-11-02",
            decided_by=str(person(ours, "Chris Moore").id),
            basis="Non-Repairable Crack",
        ).status_code
        == 302
    )
    early = dict(done, completed_on="2026-11-01")
    assert b"Cannot Be Done Before It Was Decided" in post(planner, complete, **early).content
    assert post(planner, complete, **done).status_code == 302
    assert quarantine.status(spinner) == "Mutilated"
    assert b"Already Recorded" in post(planner, complete, **done).content
    later = decide(
        ours,
        spinner,
        decision="Store",
        decided_on="2026-11-07",
        decided_by=str(person(ours, "Chris Moore").id),
        basis="Too Late",
    )
    assert b"No Longer in Quarantine" in later.content
    page = get(signed_in(ours.reader), "/stores/quarantine/").content.decode()
    assert "Mutilated" in page and "Cut Into Several Pieces" in page


def test_a_stored_item_stays_and_a_transfer_to_the_owner_is_entered_in_the_records(
    ours: Sample,
) -> None:
    """REQ-462. ML.A.504(b)(1) keeps it in store; (b)(2) documents the transfer in ML.A.305."""
    alternator = add(ours, ALTERNATOR)
    name(ours, "Chris Moore", QuarantineDuty.DECIDE)
    chris = str(person(ours, "Chris Moore").id)
    planner = signed_in(ours.planner)
    complete = f"/stores/quarantine/{alternator.id}/complete/"
    decide(
        ours, alternator, decision="Store", decided_on="2026-11-07", decided_by=chris, basis="Hold"
    )
    stays = post(planner, complete, completed_on="2026-11-08", done="Nothing", evidence="None")
    assert b"Stays in Quarantine Until a New Decision" in stays.content
    earlier = decide(
        ours,
        alternator,
        decision="Transfer Custody to the Owner",
        decided_on="2026-11-06",
        decided_by=chris,
        basis="Owner Asked",
    )
    assert b"Before the Decision That Stands" in earlier.content
    decide(
        ours,
        alternator,
        decision="Transfer Custody to the Owner",
        decided_on="2026-11-10",
        decided_by=chris,
        basis="Owner Asked",
    )
    values = {
        "completed_on": "2026-11-11",
        "done": "Handed to the Owner",
        "recipient": "[Owner Name G-FMNO]",
        "evidence": "[Signed Handover]",
    }
    assert b"Documents the Transfer" in post(planner, complete, **values).content
    values["record_reference"] = "G-FMNO Aircraft Logbook, 11 November 2026"
    assert post(planner, complete, **values).status_code == 302
    assert quarantine.status(alternator) == "Custody Transferred to the Owner"
    assert QuarantineDecision.objects.filter(item=alternator).count() == 2


def test_responsibilities_are_named_and_ended_with_their_procedure(ours: Sample) -> None:
    """REQ-463. AMC1 CAO.A.030(m)(1), (n); CAO.A.030(b) access to the quarantine store."""
    manager = signed_in(ours.lucy)
    values = {
        "person": str(person(ours, "Sam Patel").id),
        "duty": QuarantineDuty.ACCESS,
        "starts_on": "2026-01-01",
        "procedure": "Exposition C.3",
        "evidence": "[Appointment Reference]",
    }
    assert (
        post(
            signed_in(ours.planner), "/stores/quarantine/responsibilities/add/", **values
        ).status_code
        == 403
    )
    assert post(manager, "/stores/quarantine/responsibilities/add/", **values).status_code == 302
    again = post(manager, "/stores/quarantine/responsibilities/add/", **values)
    assert b"Already Holds This Responsibility" in again.content
    page = get(signed_in(ours.reader), "/stores/quarantine/").content.decode()
    assert "Access to the Quarantine Store" in page and "Sam Patel, Part-66 B1.2" in page
    held = quarantine.holding(ours.ours, QuarantineDuty.ACCESS, TODAY)[0]
    end = f"/stores/quarantine/responsibilities/{held.id}/end/"
    assert (
        b"Cannot Be Before the First"
        in post(manager, end, ends_on="2025-12-31", reason="Left").content
    )
    assert post(manager, end, ends_on="2026-11-17", reason="Moved to Line").status_code == 302
    assert quarantine.holding(ours.ours, QuarantineDuty.ACCESS, TODAY) == []
    assert "Ended 17 November 2026" in get(manager, "/stores/quarantine/").content.decode()


def test_quarantine_records_are_kept_as_made_and_kept_to_their_organisation(ours: Sample) -> None:
    """REQ-460 to REQ-463, ADR-0002. No change, no other organisation, every step in history."""
    alternator = add(ours, ALTERNATOR)
    name(ours, "Chris Moore", QuarantineDuty.DECIDE)
    decide(
        ours,
        alternator,
        decision="Store",
        decided_on="2026-11-07",
        decided_by=str(person(ours, "Chris Moore").id),
        basis="Held for the Civil Aviation Authority",
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        QuarantineItem.objects.filter(pk=alternator.pk).update(item="Changed")
    with connection.cursor() as cursor, pytest.raises(DatabaseError), transaction.atomic():
        cursor.execute("UPDATE logistics_quarantinedecision SET basis = 'Changed'")
    assert Event.objects.filter(record_type="logistics_quarantinedecision").count() == 1
    stranger = signed_in(ours.stranger)
    assert get(stranger, f"/stores/quarantine/{alternator.id}/").status_code == 404
    assert post(stranger, f"/stores/quarantine/{alternator.id}/decide/").status_code == 404
    assert (
        post(signed_in(ours.reader), f"/stores/quarantine/{alternator.id}/decide/").status_code
        == 403
    )
    item_page = get(signed_in(ours.reader), f"/stores/quarantine/{alternator.id}/").content
    assert b"Held for the Civil Aviation Authority" in item_page
    assert b"Record a Decision" not in item_page


def test_the_sample_is_added_once_as_the_board_has_it(sample: Sample) -> None:
    """REQ-460 to REQ-463. The five board items, with the spinner decided by Chris Moore."""
    from airworthiness_plus.sample import goods_in, logistics_close_out
    from airworthiness_plus.sample import stores as sample_stores
    from tests.support import add_sample_fleet

    add_sample_fleet(sample)
    goods_in.add(sample.ours, sample.administrator)
    sample_stores.add(sample.ours, sample.administrator)
    assert logistics_close_out.add_quarantine(sample.ours, sample.administrator) == 5
    assert logistics_close_out.add_quarantine(sample.ours, sample.administrator) == 0
    with working_for(sample.ours.id, sample.lucy.id):
        lines = quarantine.register(sample.ours)
        statuses = {line.item.item: line.status for kind in lines.values() for line in kind}
        assert statuses == {
            "Alternator": "Held in Secure Area",
            "Magneto": "Awaiting Despatch",
            "Stabilator Trim Cable": "Held in Secure Area",
            "Propeller Spinner": "Mutilated",
            "Main Tyre": "Mutilated",
        }
        spinner = QuarantineItem.objects.get(item="Propeller Spinner")
        assert spinner.decisions.get().decided_by_name == "Chris Moore"
        for item, days in ((spinner, 4), (QuarantineItem.objects.get(item="Main Tyre"), 0)):
            assert (item.completion.completed_on - item.decisions.get().decided_on).days == days
        assert QuarantineItem.objects.get(item="Alternator").receipt is not None
