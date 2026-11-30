"""Plan maintenance check flights by their scenario and record their results.

GM1 ML.A.301(f)(b): (1) the maintenance data requires a flight before completion: a
certificate after incomplete maintenance (ML.A.801(f)) is issued, the aircraft flies under
its airworthiness certificate, and after a successful flight the records are completed and a
certificate of release to service issued; (2) and (3) a certificate is issued before the
flight; (4) the aircraft cannot be released, so a permit to fly is required, and after the
flight and the maintenance it is released. (c): crew appointed and briefed where data is
gathered in flight for the release.
"""

from datetime import date

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.check_flights.models import (
    CheckFlight,
    CheckFlightResult,
    Outcome,
    Scenario,
)
from airworthiness_plus.defects.models import Defect
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.permits import services as permit_services
from airworthiness_plus.permits.models import Permit, Purpose
from airworthiness_plus.releases.models import Release


class RefusedError(ValueError):
    """What was sent does not agree with the regulation or the records."""


def _release_of(release: Release, aircraft: Aircraft) -> None:
    if release.work.aircraft_id != aircraft.pk:
        raise RefusedError("Choose a Certificate of Release to Service of This Aircraft")


@transaction.atomic
def plan(
    organisation: Organisation,
    *,
    aircraft: Aircraft,
    scenario: str,
    reason: str,
    data_reference: str,
    limitations: str,
    after_flight: str,
    planned_on: date,
    crew: str = "",
    release: Release | None = None,
    permit: Permit | None = None,
) -> CheckFlight:
    """Record a maintenance check flight and what it rests on, by its scenario."""
    if aircraft.organisation_id != organisation.id:
        raise RefusedError("Choose an Aircraft of This Organisation")
    if scenario == Scenario.DIAGNOSE:
        if permit is None:
            raise RefusedError(
                "The Aircraft Cannot Be Released Before This Flight. Choose Its Permit to Fly, "
                "GM1 ML.A.301(f)(b)(4)"
            )
        if permit.aircraft_id != aircraft.pk or permit.purpose != Purpose.CHECK:
            raise RefusedError(
                "Choose a Permit to Fly of This Aircraft for Troubleshooting or Checking Systems "
                "After Maintenance, 21.A.701(a)(16)"
            )
        if permit_services.status(permit, planned_on) != "In Force":
            raise RefusedError("The Permit to Fly Is Not in Force on the Planned Day")
        release = None
    elif scenario in Scenario.values:
        if release is None:
            raise RefusedError(
                "Choose the Certificate of Release to Service Issued Before the Flight"
            )
        _release_of(release, aircraft)
        if scenario == Scenario.INCOMPLETE and not release.incomplete:
            # ML.A.801(f): a certificate after incomplete maintenance, within the limitations.
            raise RefusedError(
                "The Flight Before Completion Rests on a Certificate After Incomplete "
                "Maintenance, ML.A.801(f)"
            )
        if scenario != Scenario.INCOMPLETE and release.incomplete:
            raise RefusedError(
                "This Scenario Rests on a Certificate After the Maintenance Was Completed"
            )
        if release.issued_on > planned_on:
            raise RefusedError("The Certificate Is Issued Before the Flight")
        permit = None
    else:
        raise RefusedError("Choose the Scenario")
    return CheckFlight.objects.create(
        organisation=organisation,
        aircraft=aircraft,
        scenario=scenario,
        reason=reason.strip(),
        data_reference=data_reference.strip(),
        limitations=limitations.strip(),
        after_flight=after_flight.strip(),
        release=release,
        permit=permit,
        crew=crew.strip(),
        planned_on=planned_on,
    )


@transaction.atomic
def record_result(
    flight: CheckFlight,
    *,
    flown_on: date,
    outcome: str,
    findings: str,
    final_release: Release | None = None,
    defect: Defect | None = None,
) -> CheckFlightResult:
    """Record what the flight found and, after a successful one, its release. Recorded once."""
    if CheckFlightResult.objects.filter(flight=flight).exists():
        raise RefusedError("The Result of This Flight Is Already Recorded")
    if flown_on > aircraft_services.today():
        raise RefusedError("The Flight Cannot Be in the Future")
    if flight.release is not None and flown_on < flight.release.issued_on:
        raise RefusedError("The Flight Cannot Be Before Its Certificate")
    if flight.permit is not None and permit_services.status(flight.permit, flown_on) != "In Force":
        raise RefusedError("The Permit to Fly Was Not in Force on the Day of the Flight")
    if outcome not in Outcome.values:
        raise RefusedError("Choose the Outcome")
    closes = flight.scenario in (Scenario.INCOMPLETE, Scenario.DIAGNOSE)
    if final_release is not None:
        _release_of(final_release, flight.aircraft)
        if final_release.issued_on < flown_on or final_release.incomplete:
            raise RefusedError(
                "The Release That Follows the Flight Is a Complete Certificate Issued After It"
            )
    if outcome == Outcome.SATISFACTORY and closes and final_release is None:
        # GM1 ML.A.301(f)(b)(1), (4): released after the flight and the remaining maintenance.
        raise RefusedError(
            "After This Flight the Maintenance Is Completed and Released. Choose the Certificate"
        )
    if defect is not None and defect.aircraft_id != flight.aircraft_id:
        raise RefusedError("Choose a Defect of This Aircraft")
    return CheckFlightResult.objects.create(
        organisation_id=flight.organisation_id,
        flight=flight,
        flown_on=flown_on,
        outcome=outcome,
        findings=findings.strip(),
        final_release=final_release,
        defect=defect,
    )


def status(flight: CheckFlight) -> str:
    result = CheckFlightResult.objects.filter(flight=flight).first()
    if result is None:
        return "Planned"
    if result.outcome == Outcome.SATISFACTORY:
        return "Satisfactory, Released" if result.final_release_id else "Satisfactory"
    return "Not Satisfactory"
