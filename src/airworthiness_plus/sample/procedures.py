"""Samples of the Part-CAO procedures added in Phase 4.5, for the primary sample alone.

No canvas board shows these; each sample is ours and is in ``design-system/SampleData.md``.
Each part is added once, only where the organisation holds no record of its kind, and
nothing that exists is changed.
"""

from datetime import date, time
from decimal import Decimal

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.defects import technical_log
from airworthiness_plus.defects.models import (
    FlightDetail,
    FlightEvent,
    LogBasis,
    TechnicalLogSystem,
)
from airworthiness_plus.equipment_lists import services as list_services
from airworthiness_plus.equipment_lists.models import EquipmentList
from airworthiness_plus.fabrication import services as fabrication_services
from airworthiness_plus.fabrication.models import DataSource, FabricationScope, InspectionOutcome
from airworthiness_plus.history.session import working_for
from airworthiness_plus.logistics.services import maintenance_approvals
from airworthiness_plus.organisations.models import ApprovalType, Organisation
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


def add_fabrication(organisation: Organisation, actor: User) -> int:
    """Two kinds of part from the example exposition's C.8 and one bush. Return parts added."""
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if (
            not _primary(organisation)
            or not any(
                one.approval == ApprovalType.PART_CAO
                for one in maintenance_approvals(organisation, DAY)
            )
            or FabricationScope.objects.exists()
        ):
            return 0
        sam = Person.objects.filter(full_name="Sam Patel").first()
        chris = Person.objects.filter(full_name="Chris Moore").first()
        if sam is None or chris is None:
            return 0
        scopes = [
            fabrication_services.list_scope(
                organisation,
                approval=ApprovalType.PART_CAO,
                kind=kind,
                exposition_reference="Combined Airworthiness Exposition Revision 7, C.8",
                listed_on=date(2026, 10, 30),
            )
            for kind in ("Bushes and Sleeves", "Control Cables")
        ]
        part = fabrication_services.fabricate(
            organisation,
            scope=scopes[0],
            part_number="[Bush Part Number]",
            description="Stabilator Pulley Bush",
            quantity=2,
            data_reference="Structural Repair Manual, Figure [Number], Revision [Revision]",
            data_source=DataSource.TYPE_HOLDER,
            material="[Bronze Specification], Batch [Batch Number]",
            processes="Machining and Dimensional Inspection",
            processes_held=True,
            marking="[Bush Part Number] UK.CAO.[Number]",
            fabricated_on=date(2026, 11, 16),
            fabricated_by=sam,
            record_reference="[Fabrication Record 2026-001]",
        )
        fabrication_services.inspect(
            part,
            inspected_on=date(2026, 11, 17),
            inspector=chris,
            outcome=InspectionOutcome.CONFORMS,
            statement="Dimensions and Material Checked Against Figure [Number]",
        )
        return 1


def add_equipment_lists(organisation: Organisation, actor: User) -> int:
    """G-BXYZ's minimum equipment list, notified, with two items. Return lists added."""
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if not _primary(organisation) or EquipmentList.objects.exists():
            return 0
        aircraft = Aircraft.objects.filter(registration="G-BXYZ").first()
        if aircraft is None:
            return 0
        found = list_services.record_list(
            organisation,
            aircraft=aircraft,
            reference="[MEL Reference G-BXYZ]",
            revision="2",
            master_list="[Master List Reference], Revision [Revision]",
            effective_on=date(2026, 10, 1),
            master_change_on=date(2026, 9, 1),
        )
        list_services.record_notice(
            found, notified_on=date(2026, 10, 2), evidence="[Email to the Civil Aviation Authority]"
        )
        list_services.add_item(
            found,
            chapter=33,
            number="1",
            title="Landing Light",
            installed=2,
            required=1,
            interval="Category C",
            interval_days=10,
            operational_procedure="Day Only",
        )
        list_services.add_item(
            found,
            chapter=23,
            number="2",
            title="Very High Frequency Radio",
            installed=2,
            required=1,
            interval="Category C",
            interval_days=10,
            maintenance_procedure="Radio Isolated and Placarded",
        )
        return 1


def add_technical_log(organisation: Organisation, actor: User) -> int:
    """G-BXYZ's technical log system and one flight of it. Return systems added."""
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if not _primary(organisation) or TechnicalLogSystem.objects.exists():
            return 0
        aircraft = Aircraft.objects.filter(registration="G-BXYZ").first()
        if aircraft is None:
            return 0
        technical_log.record_system(
            aircraft,
            basis=LogBasis.TRAINING,
            operator="[Sample Flying School], [Sample Address]",
            reference="[Technical Log System Reference], Issue 1",
            approval_reference="[Approval of the Initial Issue]",
            approved_on=date(2026, 10, 1),
            amendment_procedure="Exposition E.4, Technical Log",
            support="[Sample Out of Hours Telephone], on the Inside Cover of the Log",
            effective_on=date(2026, 10, 2),
        )
        flight, _ = FlightEvent.objects.get_or_create(
            organisation=organisation,
            aircraft=aircraft,
            reference="[Technical Log Page 0001]",
            flown_on=date(2026, 11, 16),
            defaults={"departure": "[Sample Airfield]", "arrival": "[Sample Airfield]"},
        )
        if not FlightDetail.objects.filter(flight=flight).exists():
            technical_log.record_detail(
                flight,
                took_off_at=time(9, 10),
                landed_at=time(10, 25),
                flight_hours=Decimal("1.3"),
                landings=3,
                total_hours=Decimal("4321.3"),
                fuel="[Sample Uplift], [Sample Fuel on Board]",
                oil="[Sample Oil Uplift]",
                pre_flight_by="[Sample Pilot]",
                commander="[Sample Pilot]",
                nil_defects=True,
                source_reference="[Technical Log Page 0001]",
            )
        return 1
