"""The technical log, as M.A.306(a) and AMC M.A.306(a) set it out (REQ-489 to REQ-494).

Section 1: the operator and the aircraft. Section 2: the next scheduled maintenance and the
current certificate of release to service. Section 3: each flight. Section 4: the deferred
defects that affect the operation. Section 5: maintenance support information. The flights
and the reports transcribed from them were built before (REQ-304, REQ-305); this completes
the rest.
"""

from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal

from django.db import transaction
from django.db.models import Q

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.configuration.forecast import ForecastLine, forecast_lines
from airworthiness_plus.defects.models import (
    REQUIRED_BASES,
    Decision,
    Defect,
    FlightDetail,
    FlightEvent,
    TechnicalLogRelease,
    TechnicalLogSystem,
)
from airworthiness_plus.releases.models import Release

MAINTENANCE_PAGES = {"Maintenance Programme", "Airworthiness Directives", "Aircraft Configuration"}


class RefusedError(ValueError):
    """What was sent does not agree with the technical log."""


@transaction.atomic
def record_system(
    aircraft: Aircraft,
    *,
    basis: str,
    operator: str,
    reference: str,
    support: str,
    effective_on: date,
    approval_reference: str = "",
    approved_on: date | None = None,
    amendment_procedure: str = "",
) -> TechnicalLogSystem:
    """Record a version of the aircraft's technical log system (M.A.306(a), (b))."""
    if effective_on > aircraft_services.today():
        raise RefusedError("The Effective Day Cannot Be in the Future")
    if basis in REQUIRED_BASES:
        # M.A.306(b): the initial issue is approved; amendments under CAO.A.025(c).
        if not approval_reference.strip() or approved_on is None:
            raise RefusedError(
                "A Technical Log Required by M.A.306(a) Has Its Initial Issue Approved by the "
                "Civil Aviation Authority. Give the Approval and Its Day"
            )
        if not amendment_procedure.strip():
            raise RefusedError("Give the Exposition Procedure for Amendments, CAO.A.025(c)")
        if approved_on > effective_on:
            raise RefusedError("The System Cannot Be Effective Before It Was Approved")
    return TechnicalLogSystem.objects.create(
        organisation_id=aircraft.organisation_id,
        aircraft=aircraft,
        basis=basis,
        operator=operator.strip(),
        reference=reference.strip(),
        approval_reference=approval_reference.strip(),
        approved_on=approved_on,
        amendment_procedure=amendment_procedure.strip(),
        support=support.strip(),
        effective_on=effective_on,
    )


def current_system(aircraft: Aircraft, day: date) -> TechnicalLogSystem | None:
    return (
        TechnicalLogSystem.objects.filter(aircraft=aircraft, effective_on__lte=day)
        .order_by("-effective_on", "-recorded_at")
        .first()
    )


@transaction.atomic
def record_detail(
    flight: FlightEvent,
    *,
    took_off_at: time,
    landed_at: time,
    flight_hours: Decimal,
    landings: int,
    total_hours: Decimal,
    fuel: str,
    oil: str,
    pre_flight_by: str,
    commander: str,
    nil_defects: bool,
    source_reference: str,
) -> FlightDetail:
    """Record Section 3 of the log for one flight, once (AMC M.A.306(a))."""
    # Serialise transcriptions even when different pages of this aircraft arrive together.
    Aircraft.objects.select_for_update().get(pk=flight.aircraft_id)
    details = FlightDetail.objects.filter(flight__aircraft_id=flight.aircraft_id)
    if details.filter(flight=flight).exists():
        raise RefusedError("The Details of This Flight Are Already Recorded")
    if total_hours < flight_hours:
        raise RefusedError("The Running Total Cannot Be Less Than the Flight")
    earlier = (
        details.filter(
            Q(flight__flown_on__lt=flight.flown_on)
            | Q(flight__flown_on=flight.flown_on, took_off_at__lt=took_off_at)
        )
        .order_by("-flight__flown_on", "-took_off_at")
        .first()
    )
    if earlier is not None and earlier.total_hours > total_hours - flight_hours:
        # AMC M.A.306(a), Section 3 (iv): a running total, so the hours to the next
        # maintenance can be found.
        raise RefusedError(
            f"The Running Total Before This Flight Is Below the {earlier.total_hours} Hours "
            "of an Earlier Flight"
        )
    following = (
        details.filter(
            Q(flight__flown_on__gt=flight.flown_on)
            | Q(flight__flown_on=flight.flown_on, took_off_at__gt=took_off_at)
        )
        .order_by("flight__flown_on", "took_off_at")
        .first()
    )
    if following and total_hours > following.total_hours - following.flight_hours:
        raise RefusedError("The Running Total Would Exceed the Hours Before a Later Flight")
    if details.filter(flight__flown_on=flight.flown_on, took_off_at=took_off_at).exists():
        raise RefusedError("Another Flight of This Aircraft Has the Same Take-Off Time")
    return FlightDetail.objects.create(
        organisation_id=flight.organisation_id,
        flight=flight,
        took_off_at=took_off_at,
        landed_at=landed_at,
        flight_hours=flight_hours,
        landings=landings,
        total_hours=total_hours,
        fuel=fuel.strip(),
        oil=oil.strip(),
        pre_flight_by=pre_flight_by.strip(),
        commander=commander.strip(),
        nil_defects=nil_defects,
        source_reference=source_reference.strip(),
    )


@transaction.atomic
def record_current_release(
    aircraft: Aircraft, *, release: Release, source_reference: str
) -> TechnicalLogRelease:
    """Transcribe the complete-aircraft certificate named in the signed log."""
    Aircraft.objects.select_for_update().get(pk=aircraft.pk)
    if release.work.aircraft_id != aircraft.pk or release.issued_on > aircraft_services.today():
        raise RefusedError("Choose an Issued Certificate for This Aircraft")
    source = source_reference.strip()
    if not source:
        raise RefusedError("Give the Technical Log Source Reference")
    entry, created = TechnicalLogRelease.objects.get_or_create(
        release=release,
        defaults={"organisation_id": aircraft.organisation_id, "source_reference": source},
    )
    if not created and entry.source_reference != source:
        raise RefusedError("This Certificate Has Already Been Recorded With Its Source")
    return entry


@dataclass(frozen=True)
class Statement:
    """Sections 1, 2, 4 and 5 of the log for an aircraft on a day."""

    system: TechnicalLogSystem | None
    release: TechnicalLogRelease | None
    next_due: list[ForecastLine]
    deferred: list[Defect]

    @property
    def approval_needed(self) -> bool:
        return self.system is not None and self.system.basis in REQUIRED_BASES


def statement(aircraft: Aircraft, today: date) -> Statement:
    release = (
        TechnicalLogRelease.objects.select_related("release")
        .filter(release__work__aircraft=aircraft, release__issued_on__lte=today)
        .order_by("-release__issued_on", "-recorded_at")
        .first()
    )
    deferred = list(
        Defect.objects.filter(
            aircraft=aircraft, decision=Decision.DEFERRED, closed_on__isnull=True
        ).order_by("limit_on", "found_on")
    )
    due = [line for line in forecast_lines(aircraft, today) if line.page in MAINTENANCE_PAGES]
    return Statement(current_system(aircraft, today), release, due, deferred)
