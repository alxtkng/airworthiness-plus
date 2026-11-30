"""The technical log as M.A.306 and AMC M.A.306(a) set it out, worked by hand (REQ-489 to REQ-494).

M.A.306(a): for commercial air transport, commercial specialised operations and commercial
training organisations the operator uses a technical log holding, for each flight, what
ensures continued flight safety; the current certificate of release to service; the current
maintenance statement with the next scheduled maintenance; the outstanding deferred defects
that affect the operation; and maintenance support guidance. (b): its initial issue is
approved by the Civil Aviation Authority and amendments are managed under CAO.A.025(c).
AMC M.A.306(a) Section 3: each flight with times, hours, the running total, fuel and oil, the
pre-flight inspection and the commander's signature. CAO.A.075(b)(9): archived by the CAO.
"""

from collections.abc import Iterator
from datetime import date, time
from decimal import Decimal

import pytest
from django.db import DatabaseError, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.defects import technical_log
from airworthiness_plus.defects.models import FlightDetail, FlightEvent, TechnicalLogSystem
from airworthiness_plus.history.session import working_for
from airworthiness_plus.sample import phase1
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


SYSTEM = {
    "basis": "Commercial Training Organisation",
    "operator": "[Sample Flying School], [Sample Address]",
    "reference": "Technical Log System, Issue 1",
    "approval_reference": "[Approval Reference]",
    "approved_on": "2026-10-01",
    "amendment_procedure": "Exposition E.4, Technical Log",
    "support": "Out of Hours Contact on the Inside Cover; [Sample Telephone]",
    "effective_on": "2026-10-02",
}

DETAIL = {
    "took_off_at": "09:10",
    "landed_at": "10:25",
    "flight_hours": "1.3",
    "landings": "3",
    "total_hours": "7712.3",
    "fuel": "Uplift 60 Litres, 120 Litres on Board",
    "oil": "0.5 Litres",
    "pre_flight_by": "[Sample Pilot]",
    "commander": "[Sample Pilot]",
    "nil_defects": "on",
    "source_reference": "Technical Log Page 0412",
}


def system(sample: Sample, aircraft: Aircraft, **values: str) -> HttpResponse:
    return post(
        signed_in(sample.lucy),
        f"/aircraft/{aircraft.id}/technical-log/system/",
        **(SYSTEM | values),
    )


def flight(aircraft: Aircraft, reference: str, on: date) -> FlightEvent:
    return FlightEvent.objects.create(
        organisation_id=aircraft.organisation_id,
        aircraft=aircraft,
        reference=reference,
        flown_on=on,
        departure="[Sample Airfield]",
        arrival="[Sample Airfield]",
    )


def detail(sample: Sample, event: FlightEvent, **values: str) -> HttpResponse:
    return post(
        signed_in(sample.planner),
        f"/aircraft/{event.aircraft_id}/technical-log/flights/{event.id}/details/",
        **(DETAIL | values),
    )


def test_a_required_technical_log_has_its_initial_issue_approved(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-489, REQ-490. M.A.306(a), (b); CAO.A.025(c)."""
    bxyz = fleet["G-BXYZ"]
    refused = system(sample, bxyz, approval_reference="", approved_on="")
    assert b"Initial Issue Approved by the Civil Aviation Authority" in refused.content
    assert b"CAO.A.025(c)" in system(sample, bxyz, amendment_procedure="").content
    assert (
        b"Effective Before It Was Approved"
        in system(sample, bxyz, effective_on="2026-09-30").content
    )
    assert b"in the Future" in system(sample, bxyz, effective_on="2026-11-19").content
    chosen = system(
        sample,
        bxyz,
        basis="Kept by the Owner's Choice",
        approval_reference="",
        approved_on="",
        amendment_procedure="",
    )
    assert chosen.status_code == 302
    assert system(sample, bxyz).status_code == 302
    current = technical_log.current_system(bxyz, TODAY)
    assert current is not None and current.basis == "Commercial Training Organisation"
    with pytest.raises(DatabaseError), transaction.atomic():
        TechnicalLogSystem.objects.create(
            organisation=sample.ours,
            aircraft=bxyz,
            basis="Commercial Air Transport",
            operator="x",
            reference="x",
            support="x",
            effective_on=TODAY,
        )


def test_the_log_shows_the_release_the_next_maintenance_and_the_deferred_defects(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-491. M.A.306(a)(2) to (5); AMC M.A.306(a) Sections 1, 2, 4 and 5."""
    cdef = fleet["G-CDEF"]
    releases = phase1.add_releases(sample.ours, sample.planner, fleet)
    system(sample, cdef)
    assert technical_log.statement(cdef, TODAY).release is None
    address = f"/aircraft/{cdef.id}/technical-log/current-release/"
    release = next(r for r in releases if r.work.aircraft_id == cdef.id)
    choice = {"release": str(release.pk), "source_reference": "Signed Section 2, Page 8"}
    assert post(signed_in(sample.reader), address, **choice).status_code == 403
    assert post(signed_in(sample.stranger), address, **choice).status_code in (403, 404)
    wrong_aircraft = f"/aircraft/{fleet['G-BXYZ'].id}/technical-log/current-release/"
    assert post(signed_in(sample.lucy), wrong_aircraft, **choice).status_code == 200
    assert technical_log.statement(cdef, TODAY).release is None
    assert post(signed_in(sample.lucy), address, **choice).status_code == 302
    assert post(signed_in(sample.lucy), address, **choice).status_code == 302
    page = get(signed_in(sample.reader), f"/aircraft/{cdef.id}/technical-log/").content.decode()
    assert "[Sample Flying School], [Sample Address]" in page
    assert "Commercial Training Organisation" in page and "[Approval Reference]" in page
    assert release.reference in page and "Signed Section 2, Page 8" in page
    assert "Next Scheduled Maintenance" in page
    assert "Deferred Defects" in page
    assert "Out of Hours Contact on the Inside Cover" in page
    statement = technical_log.statement(cdef, TODAY)
    assert statement.release is not None and statement.release.release_id == release.pk
    assert statement.approval_needed
    # A second work record can share both the reference and issue date. Only the
    # certificate identified by the new signed source becomes current.
    replacement = next(r for r in releases if r.pk != release.pk and r.work.aircraft_id == cdef.pk)
    assert replacement.issued_on == release.issued_on
    assert (
        post(
            signed_in(sample.lucy),
            address,
            release=str(replacement.pk),
            source_reference="Signed Section 2, Page 9",
        ).status_code
        == 302
    )
    current = technical_log.statement(cdef, TODAY).release
    assert current is not None and current.release_id == replacement.pk
    assert technical_log.statement(cdef, date(2026, 11, 3)).release is None


def test_each_flight_holds_what_section_3_asks_for_with_a_running_total(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-492, REQ-493. AMC M.A.306(a) Section 3."""
    cdef = fleet["G-CDEF"]
    first = flight(cdef, "0411", date(2026, 11, 16))
    second = flight(cdef, "0412", date(2026, 11, 17))
    assert detail(sample, first, total_hours="7711.0").status_code == 302
    assert b"Already Recorded" in detail(sample, first).content
    below = detail(sample, second, total_hours="7711.5")
    assert b"Below the 7711.0 Hours of an Earlier Flight" in below.content
    assert b"Less Than the Flight" in detail(sample, second, total_hours="1.0").content
    assert detail(sample, second).status_code == 302
    page = get(
        signed_in(sample.reader), f"/aircraft/{cdef.id}/technical-log/flights/{second.id}/"
    ).content.decode()
    assert "Uplift 60 Litres, 120 Litres on Board" in page and "7712.3" in page
    assert "Technical Log Page 0412" in page
    with pytest.raises(DatabaseError), transaction.atomic():
        FlightDetail.objects.filter(flight=second).update(total_hours=Decimal("1"))


def test_the_technical_log_follows_the_role_matrix_and_the_organisation(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-494. Planning and Records records flights, not the system; Read Only reads."""
    cdef = fleet["G-CDEF"]
    event = flight(cdef, "0413", date(2026, 11, 17))
    address = f"/aircraft/{cdef.id}/technical-log/system/"
    assert post(signed_in(sample.planner), address, **SYSTEM).status_code == 403
    assert post(signed_in(sample.reader), address, **SYSTEM).status_code == 403
    details = f"/aircraft/{cdef.id}/technical-log/flights/{event.id}/details/"
    assert post(signed_in(sample.reader), details, **DETAIL).status_code == 403
    assert get(signed_in(sample.stranger), details).status_code == 404
    assert get(signed_in(sample.stranger), f"/aircraft/{cdef.id}/technical-log/").status_code == 404
    with pytest.raises(DatabaseError), transaction.atomic():
        FlightDetail.objects.create(
            organisation=sample.ours,
            flight=event,
            took_off_at=time(9),
            landed_at=time(10),
            flight_hours=Decimal("0"),
            landings=1,
            total_hours=Decimal("10"),
            fuel="x",
            oil="x",
            pre_flight_by="x",
            commander="x",
            nil_defects=True,
            source_reference="x",
        )


def test_backfilled_flight_respects_both_neighbours_on_the_same_day(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """An out-of-order transcription cannot make flying hours go backwards (REQ-493)."""
    aircraft = fleet["G-CDEF"]
    day = date(2026, 11, 16)
    first = flight(aircraft, "Early", day)
    last = flight(aircraft, "Late", day)
    middle = flight(aircraft, "Middle", day)
    assert (
        detail(sample, last, took_off_at="14:00", landed_at="15:18", total_hours="11.0").status_code
        == 302
    )
    assert b"Later Flight" in detail(sample, first, total_hours="10.0").content
    assert detail(sample, first, total_hours="8.4").status_code == 302
    assert (
        b"Earlier Flight" in detail(sample, middle, took_off_at="11:00", total_hours="9.0").content
    )
    assert (
        detail(
            sample, middle, took_off_at="11:00", landed_at="12:18", total_hours="9.7"
        ).status_code
        == 302
    )


def test_maintenance_statement_keeps_all_scheduled_tasks_and_component_limits(
    fleet: dict[str, Aircraft], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Administrative records cannot displace due maintenance from Section 2 (REQ-491)."""
    from airworthiness_plus.configuration.forecast import ForecastLine

    def line(title: str, page: str) -> ForecastLine:
        return ForecastLine(title, "", "", "", TODAY, "", page, "/")

    due = [line("Review", "Airworthiness Review"), line("Deferred defect", "Defects")]
    maintenance = [line(str(i), "Maintenance Programme") for i in range(4)]
    maintenance.append(line("Propeller overhaul", "Aircraft Configuration"))
    due.extend(maintenance)
    monkeypatch.setattr(technical_log, "forecast_lines", lambda aircraft, day: due)
    assert technical_log.statement(fleet["G-CDEF"], TODAY).next_due == maintenance
