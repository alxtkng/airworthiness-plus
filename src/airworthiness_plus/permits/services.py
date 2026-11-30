"""Record flight conditions, attest conformity with them and issue permits to fly.

CAO.A.095(d): a Part-CAO approved for airworthiness review may be approved to issue a
permit to fly under 21.A.711(d) for those aircraft for which it can issue the review
certificate, when it attests conformity with the approved flight conditions, under a
procedure of its exposition. The privilege is to issue; the flight conditions are approved
by the Civil Aviation Authority or, where they relate to the safety of the design, by an
appropriately approved design organisation (21.A.710(a), (b)).
"""

from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from django.db import connection, transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft, Regime
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType, Organisation, Privilege
from airworthiness_plus.people.models import Person
from airworthiness_plus.permits.models import (
    ApprovedBy,
    Attestation,
    FlightConditions,
    NoticeKind,
    Permit,
    PermitNotice,
    Purpose,
)
from airworthiness_plus.releases.models import Release
from airworthiness_plus.reviews import services as review_services
from airworthiness_plus.reviews.models import ReviewStaff
from airworthiness_rules.dates import add_months, days_between
from airworthiness_rules.intervals import Limit, Unit
from airworthiness_rules.programme import Thresholds, limit_flag

# 21.A.711(f): at the earliest opportunity but not later than 3 days.
COPY_DAYS = 3
# 21.A.723(a): a permit to fly is issued for a maximum of 12 months.
MOST_MONTHS = 12

NOT_OPEN = (
    "Permits to Fly Are Issued by an Organisation Holding Part-CAO with the Airworthiness "
    "Review and Permit to Fly Privileges, CAO.A.095(d)"
)
REFUSED = "Permit to Fly Without the Privilege, CAO.A.095(d)"


class RefusedError(ValueError):
    """What was sent does not agree with the regulation or the records."""


def refusal(organisation: Organisation) -> str:
    """Return why the organisation is not offered permits to fly, or nothing (CAO.A.095(d))."""
    if (
        ApprovalType.PART_CAO in approvals.types_held(organisation)
        and Privilege.AIRWORTHINESS_REVIEW in organisation.privileges
        and Privilege.PERMIT_TO_FLY in organisation.privileges
    ):
        return ""
    return NOT_OPEN


def _open_to(organisation_id: UUID) -> Organisation:
    organisation = Organisation.objects.get(pk=organisation_id)
    if reason := refusal(organisation):
        raise RefusedError(reason)
    return organisation


def _not_future(day: date, what: str) -> None:
    if day > aircraft_services.today():
        raise RefusedError(f"{what} Cannot Be in the Future")


def _lock(key: UUID) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT logistics_lock_stock('permit', %s)", [key])


def _part_21(aircraft: Aircraft) -> None:
    if aircraft.regime != Regime.PART_21:
        # Subpart P of Part 21 is for aircraft under Part 21; a Non-Part 21 aircraft's
        # permit is national (Decisions.md, National Regime).
        raise RefusedError("A Permit to Fly Under 21.A.711 Is for a Part 21 Aircraft")


def staff_of(person: Person) -> ReviewStaff | None:
    """Return the review staff record of a person who signs in, if there is one."""
    if person.user_id is None:
        return None
    return ReviewStaff.objects.select_related("user").filter(user_id=person.user_id).first()


def _authorised(person: Person, organisation: Organisation, day: date) -> ReviewStaff:
    """The person attesting or issuing is airworthiness review staff who may issue that day.

    AMC1 CAO.A.025 cites CAO.A.045(a) for B.12, and CAO.A.025(a)(8) lists the staff who
    issue permits; that the list is the review staff who may issue is ours.
    """
    if person.organisation_id != organisation.id:
        raise RefusedError("Choose a Person of This Organisation")
    staff = staff_of(person)
    if staff is None:
        raise RefusedError(f"{person.full_name} Is Not Airworthiness Review Staff")
    if not review_services.may_issue(staff, day):
        raise RefusedError(
            f"{person.full_name} May Not Issue on That Day: the Authorisation, Recency or "
            "Restoration Is Not in Order"
        )
    return staff


@transaction.atomic
def record_conditions(
    organisation: Organisation,
    *,
    aircraft: Aircraft,
    purpose: str,
    design_related: bool,
    approved_by: str,
    design_organisation: str,
    approval_reference: str,
    approved_on: date,
    valid_to: date | None,
    configuration: str,
    restrictions: str,
    maintenance_before_flight: str,
    substantiation: str,
    configuration_control: str,
) -> FlightConditions:
    """Record flight conditions approved under 21.A.710 for one aircraft (21.A.708)."""
    organisation = _open_to(organisation.id)
    if aircraft.organisation_id != organisation.id:
        raise RefusedError("Choose an Aircraft of This Organisation")
    _part_21(aircraft)
    if purpose not in Purpose.values:
        raise RefusedError("Choose the Purpose")
    _not_future(approved_on, "The Approval")
    if valid_to is not None and valid_to < approved_on:
        raise RefusedError("The Flight Conditions Cannot End Before They Were Approved")
    design_organisation = design_organisation.strip()
    if approved_by == ApprovedBy.DESIGN:
        if not design_related:
            # 21.A.710(b): conditions not related to the safety of the design are approved
            # by the Civil Aviation Authority or the organisation that also issues the permit.
            raise RefusedError(
                "A Design Organisation Approves Only Flight Conditions Related to the Safety "
                "of the Design"
            )
        if not design_organisation:
            raise RefusedError("Name the Design Organisation")
    elif approved_by == ApprovedBy.AUTHORITY:
        design_organisation = ""
    else:
        raise RefusedError("Choose Who Approved the Flight Conditions")
    return FlightConditions.objects.create(
        organisation=organisation,
        aircraft=aircraft,
        purpose=purpose,
        design_related=design_related,
        approved_by=approved_by,
        design_organisation=design_organisation,
        approval_reference=approval_reference.strip(),
        approved_on=approved_on,
        valid_to=valid_to,
        configuration=configuration.strip(),
        restrictions=restrictions.strip(),
        maintenance_before_flight=maintenance_before_flight.strip(),
        substantiation=substantiation.strip(),
        configuration_control=configuration_control.strip(),
    )


@transaction.atomic
def attest(
    conditions: FlightConditions,
    *,
    attested_on: date,
    attested_by: Person,
    inspection: str,
    compliance: str,
    briefing: str,
    release: Release | None = None,
) -> Attestation:
    """Attest that the aircraft conforms with its approved flight conditions (B.11)."""
    organisation = _open_to(conditions.organisation_id)
    _not_future(attested_on, "The Attestation")
    if attested_on < conditions.approved_on:
        raise RefusedError("Conformity Cannot Be Attested Before the Conditions Were Approved")
    if conditions.valid_to is not None and attested_on > conditions.valid_to:
        raise RefusedError("The Flight Conditions Had Ended on That Day")
    _authorised(attested_by, organisation, attested_on)
    if conditions.maintenance_before_flight:
        # The example exposition's B.12: any maintenance the conditions specify is done,
        # and released, before the permit is issued.
        if release is None:
            raise RefusedError(
                "The Flight Conditions Need Maintenance Before Flight. Choose Its Certificate "
                "of Release to Service"
            )
    if release is not None:
        if release.work.aircraft_id != conditions.aircraft_id:
            raise RefusedError("Choose a Certificate of Release to Service of This Aircraft")
        if release.issued_on > attested_on:
            raise RefusedError("The Certificate Was Issued After the Attestation")
    return Attestation.objects.create(
        organisation=organisation,
        conditions=conditions,
        attested_on=attested_on,
        attested_by=attested_by,
        attested_by_name=attested_by.full_name,
        inspection=inspection.strip(),
        compliance=compliance.strip(),
        briefing=briefing.strip(),
        release=release,
    )


def latest_valid_to(issued_on: date, conditions: FlightConditions) -> date:
    """The last day a permit issued that day may run to.

    21.A.723(a) gives at most 12 months; the last day is taken as the same day 12 months
    on, as the anniversary is for a review certificate (ours). Not after the flight
    conditions, if they end (the example exposition's B.12).
    """
    latest = add_months(issued_on, MOST_MONTHS)
    if conditions.valid_to is not None:
        latest = min(latest, conditions.valid_to)
    return latest


@transaction.atomic
def issue(
    attestation: Attestation, *, issued_on: date, valid_to: date, issued_by: Person
) -> Permit:
    """Issue the permit to fly, CAA Form 20b, under 21.A.711(d) and CAO.A.095(d)."""
    _lock(attestation.organisation_id)
    organisation = _open_to(attestation.organisation_id)
    if Permit.objects.filter(attestation=attestation).exists():
        raise RefusedError("A Permit Has Already Been Issued on This Attestation")
    conditions = attestation.conditions
    aircraft = conditions.aircraft
    _part_21(aircraft)
    _not_future(issued_on, "The Issue")
    if issued_on < attestation.attested_on:
        raise RefusedError("A Permit Cannot Be Issued Before Conformity Was Attested")
    if valid_to < issued_on:
        raise RefusedError("A Permit Cannot End Before It Is Issued")
    latest = latest_valid_to(issued_on, conditions)
    if valid_to > latest:
        raise RefusedError(
            f"The Permit May Run to {latest.day} {latest:%B %Y} at the Latest, "
            "21.A.723(a) and the Flight Conditions"
        )
    _authorised(issued_by, organisation, issued_on)
    serial = (
        max(
            Permit.objects.filter(organisation=organisation).values_list("serial", flat=True),
            default=0,
        )
        + 1
    )
    return Permit.objects.create(
        organisation=organisation,
        aircraft=aircraft,
        attestation=attestation,
        serial=serial,
        reference=f"{organisation.approval_reference}-PTF-{serial:04d}",
        purpose=conditions.purpose,
        issued_on=issued_on,
        valid_to=valid_to,
        issued_by=issued_by,
        issued_by_name=issued_by.full_name,
        organisation_name=organisation.name,
        approval_reference=organisation.approval_reference,
        registration=aircraft.registration,
        type_rating=aircraft.type_rating,
        serial_number=aircraft.serial_number,
        conditions_reference=conditions.approval_reference,
    )


def notices(permit: Permit) -> dict[str, PermitNotice]:
    return {one.kind: one for one in permit.notices.all()}


@transaction.atomic
def record_notice(permit: Permit, *, kind: str, on: date, detail: str) -> PermitNotice:
    """Record that the copy was sent, or that the permit was revoked, told or returned."""
    _lock(permit.pk)
    _open_to(permit.organisation_id)
    done = notices(permit)
    if kind not in NoticeKind.values:
        raise RefusedError("Choose What Happened")
    if kind in done:
        raise RefusedError("That Is Already Recorded for This Permit")
    _not_future(on, "The Day")
    if on < permit.issued_on:
        raise RefusedError("Nothing Follows the Permit Before It Was Issued")
    if kind == NoticeKind.REVOKED and on > permit.valid_to:
        raise RefusedError("The Permit Had Already Ended on That Day")
    if kind in (NoticeKind.AUTHORITY_TOLD, NoticeKind.RETURNED):
        revoked = done.get(NoticeKind.REVOKED)
        if revoked is None:
            raise RefusedError("Record the Revocation First")
        if on < revoked.on:
            raise RefusedError("It Cannot Be Before the Revocation")
    return PermitNotice.objects.create(
        organisation_id=permit.organisation_id,
        permit=permit,
        kind=kind,
        on=on,
        detail=detail.strip(),
    )


@dataclass(frozen=True)
class Copy:
    """When the copy of the permit and its conditions goes to the authority (21.A.711(f))."""

    due_on: date
    sent_on: date | None
    days: int
    flag: str


def copy(permit: Permit, today: date, lead_days: int) -> Copy:
    due = permit.issued_on + timedelta(days=COPY_DAYS)
    sent = notices(permit).get(NoticeKind.COPY_SENT)
    if sent is not None:
        return Copy(due, sent.on, 0, "")
    remaining = days_between(today, due)
    flag = limit_flag(Limit(Unit.CALENDAR, due, remaining), Thresholds(days=lead_days))
    return Copy(due, None, remaining, flag.value)


def status(permit: Permit, today: date) -> str:
    if NoticeKind.REVOKED in notices(permit):
        return "Revoked"
    if permit.valid_to < today:
        return "Expired"
    if permit.issued_on > today:
        return "Not Yet in Force"
    return "In Force"
