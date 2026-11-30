"""Maintenance check flights by their scenario, worked by hand (REQ-484 to REQ-488).

ML.A.301(f): maintenance check flights, when necessary. GM1 ML.A.301(f)(b)(1) to (4): a
flight the data requires before completion rests on a certificate after incomplete
maintenance (ML.A.801(f)) and is followed by the release; a chosen flight and one confirming
a fix rest on a certificate issued before; a diagnosis possible only in flight needs a permit
to fly (21.A.701(a)(16)) and is followed by the release.
"""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pytest
from django.db import DatabaseError, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.check_flights import services
from airworthiness_plus.check_flights.models import CheckFlight
from airworthiness_plus.history.session import working_for
from airworthiness_plus.people.models import Person
from airworthiness_plus.programme import services as programme_services
from airworthiness_plus.releases import services as release_services
from airworthiness_plus.releases.models import IssuedBy, Release
from airworthiness_plus.sample import phase1, procedures
from tests.support import Sample, add_sample_fleet, add_sample_reviews, get, post, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def fleet(sample: Sample) -> Iterator[dict[str, Aircraft]]:
    fleet = add_sample_fleet(sample)
    add_sample_reviews(sample, fleet)
    with working_for(sample.ours.id, sample.lucy.id):
        yield fleet


def incomplete(aircraft: Aircraft, on: date = date(2026, 11, 12)) -> Release:
    work = programme_services.record_work(
        aircraft,
        description="Elevator Trim Rigging, Flight Check Outstanding",
        dated=on,
        hours=Decimal("7716.0"),
        cycles=0,
    )
    return release_services.record_certificate(
        work,
        reference="[Release Reference Incomplete]",
        kind=IssuedBy.ORGANISATION,
        issued_by=Person.objects.get(full_name="Chris Moore"),
        issued_on=on,
        incomplete=True,
        limitations="Flight Check of Trim Required Before Release",
        legacy_evidence="[Release Reference Incomplete]",
    )


PLAN = {
    "reason": "Elevator Trim Check in Flight",
    "data_reference": "Aircraft Maintenance Manual, Chapter 27, [Reference]",
    "limitations": "Day, Visual Conditions, Crew Only",
    "after_flight": "Complete the Records and Issue the Release",
    "planned_on": "2026-11-14",
}


def plan(sample: Sample, aircraft: Aircraft, **values: str) -> HttpResponse:
    return post(
        signed_in(sample.planner),
        "/check-flights/plan/",
        **(PLAN | {"aircraft": str(aircraft.id)} | values),
    )


def test_a_flight_before_completion_rests_on_a_certificate_after_incomplete_maintenance(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-484, REQ-485. GM1 ML.A.301(f)(b)(1); ML.A.801(f)."""
    cdef = fleet["G-CDEF"]
    complete = phase1.add_releases(sample.ours, sample.planner, fleet)[1]
    scenario = "Maintenance Data Requires a Flight Before Completion"
    refused = plan(sample, cdef, scenario=scenario, release=str(complete.id))
    assert b"Certificate After Incomplete Maintenance, ML.A.801(f)" in refused.content
    open_release = incomplete(cdef)
    assert plan(sample, cdef, scenario=scenario, release=str(open_release.id)).status_code == 302
    chosen = plan(
        sample,
        cdef,
        scenario="Chosen After Maintenance Properly Carried Out",
        release=str(open_release.id),
    )
    assert b"After the Maintenance Was Completed" in chosen.content
    early = plan(
        sample, cdef, scenario=scenario, release=str(open_release.id), planned_on="2026-11-11"
    )
    assert b"Issued Before the Flight" in early.content
    flight = CheckFlight.objects.get()
    assert flight.point == "GM1 ML.A.301(f)(b)(1)"
    with pytest.raises(DatabaseError), transaction.atomic():
        CheckFlight.objects.create(
            organisation=sample.ours,
            aircraft=cdef,
            scenario=scenario,
            reason="Direct",
            data_reference="x",
            limitations="x",
            after_flight="x",
            release=complete,
            planned_on=TODAY,
        )


def test_after_a_successful_flight_before_completion_the_release_follows(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-486, REQ-487. GM1 ML.A.301(f)(b)(1): records completed and a release issued."""
    cdef = fleet["G-CDEF"]
    open_release = incomplete(cdef)
    plan(
        sample,
        cdef,
        scenario="Maintenance Data Requires a Flight Before Completion",
        release=str(open_release.id),
    )
    flight = CheckFlight.objects.get()
    result = f"/check-flights/{flight.id}/result/"
    planner = signed_in(sample.planner)
    values = {
        "flown_on": "2026-11-14",
        "outcome": "Satisfactory",
        "findings": "Trim Neutral, Hands Off",
    }
    assert b"Choose the Certificate" in post(planner, result, **values).content
    work = programme_services.record_work(
        cdef,
        description="Elevator Trim Rigging Completed",
        dated=date(2026, 11, 14),
        hours=Decimal("7717.0"),
        cycles=0,
    )
    final = release_services.record_certificate(
        work,
        reference="[Release Reference Final]",
        kind=IssuedBy.ORGANISATION,
        issued_by=Person.objects.get(full_name="Chris Moore"),
        issued_on=date(2026, 11, 14),
        legacy_evidence="[Release Reference Final]",
    )
    early = values | {"flown_on": "2026-11-11", "final_release": str(final.id)}
    assert b"Before Its Certificate" in post(planner, result, **early).content
    assert post(planner, result, **values, final_release=str(final.id)).status_code == 302
    assert services.status(flight) == "Satisfactory, Released"
    assert b"Already Recorded" in post(planner, result, **values).content
    page = get(signed_in(sample.reader), f"/check-flights/{flight.id}/").content.decode()
    assert "Trim Neutral, Hands Off" in page and "[Release Reference Final]" in page


def test_a_diagnosis_only_possible_in_flight_needs_a_check_flight_permit(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-485. GM1 ML.A.301(f)(b)(4); 21.A.701(a)(16). The sample permit is a ferry permit."""
    dghi = fleet["G-DGHI"]
    scenario = "Diagnosis Only Possible in Flight, Under a Permit to Fly"
    assert b"Choose Its Permit to Fly" in plan(sample, dghi, scenario=scenario).content
    procedures.add_permits(sample.ours, sample.administrator)
    from airworthiness_plus.permits.models import Permit

    ferry = Permit.objects.get()
    refused = plan(sample, dghi, scenario=scenario, permit=str(ferry.id), planned_on="2026-11-18")
    assert b"21.A.701(a)(16)" in refused.content


def test_check_flights_follow_the_role_matrix_and_the_organisation(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-488. Read Only reads; another organisation sees nothing of ours."""
    cdef = fleet["G-CDEF"]
    open_release = incomplete(cdef)
    plan(
        sample,
        cdef,
        scenario="Maintenance Data Requires a Flight Before Completion",
        release=str(open_release.id),
    )
    flight = CheckFlight.objects.get()
    assert post(signed_in(sample.reader), "/check-flights/plan/").status_code == 403
    assert get(signed_in(sample.stranger), f"/check-flights/{flight.id}/").status_code == 404
    listed = get(signed_in(sample.reader), "/check-flights/").content.decode()
    assert "Elevator Trim Check in Flight" in listed and "Planned" in listed
    with pytest.raises(DatabaseError), transaction.atomic():
        CheckFlight.objects.filter(pk=flight.pk).update(reason="Changed")
