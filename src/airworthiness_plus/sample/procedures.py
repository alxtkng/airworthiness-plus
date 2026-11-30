"""Samples of the Part-CAO procedures added in Phase 4.5, for the primary sample alone.

No canvas board shows these; each sample is ours and is in ``design-system/SampleData.md``.
Each part is added once, only where the organisation holds no record of its kind, and
nothing that exists is changed.
"""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.permits import services as permit_services
from airworthiness_plus.permits.models import ApprovedBy, FlightConditions, NoticeKind, Purpose

APPROVAL_REFERENCE = "UK.CAO.[Number]"
DAY = date(2026, 11, 18)


def _primary(organisation: Organisation) -> bool:
    return organisation.approval_reference == APPROVAL_REFERENCE


def add_permits(organisation: Organisation, actor: User) -> int:
    """G-DGHI's ferry flight to [Maintenance Base] under a permit to fly. Return permits added."""
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if (
            not _primary(organisation)
            or permit_services.refusal(organisation)
            or FlightConditions.objects.exists()
        ):
            return 0
        aircraft = Aircraft.objects.filter(registration="G-DGHI").first()
        lucy = Person.objects.filter(full_name="Lucy Grant", user__isnull=False).first()
        if aircraft is None or lucy is None or permit_services.staff_of(lucy) is None:
            return 0
        conditions = permit_services.record_conditions(
            organisation,
            aircraft=aircraft,
            purpose=Purpose.FERRY,
            design_related=False,
            approved_by=ApprovedBy.AUTHORITY,
            design_organisation="",
            approval_reference="[Form 18b Approval Reference G-DGHI]",
            approved_on=date(2026, 11, 16),
            valid_to=date(2026, 11, 30),
            configuration="Stabilator Trim Cable Secured, Trim Fixed Neutral",
            restrictions="Day, Visual Conditions, Flight Crew Only, Direct to [Maintenance Base]",
            maintenance_before_flight="",
            substantiation="[Substantiation Reference G-DGHI]",
            configuration_control="Placard and Logbook Entry",
        )
        attestation = permit_services.attest(
            conditions,
            attested_on=DAY,
            attested_by=lucy,
            inspection="Aircraft Inspected, Fit for the Intended Flight",
            compliance="Configuration and Placard Checked Against the Conditions",
            briefing="[Pilot-in-Command] Briefed on the Conditions",
        )
        permit = permit_services.issue(
            attestation, issued_on=DAY, valid_to=date(2026, 11, 30), issued_by=lucy
        )
        permit_services.record_notice(
            permit,
            kind=NoticeKind.COPY_SENT,
            on=DAY,
            detail="[Email to the Civil Aviation Authority]",
        )
        return 1
