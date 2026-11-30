"""The Quarantine and Scrap, Alternative Tooling and Tooling Need samples (REQ-460 to REQ-467).

From the boards, corrected where they contradict ``design-system/SampleData.md``: the
spinner's mutilation is decided by Chris Moore, the person named for unsalvageable
items. Added once, to the primary sample alone, and only where the organisation holds
no record of the kind; nothing that exists is changed.
"""

from datetime import date
from uuid import NAMESPACE_URL, uuid5

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.history.session import working_for
from airworthiness_plus.logistics import quarantine
from airworthiness_plus.logistics.models import Destination, LocationKind, Receipt, StoreLocation
from airworthiness_plus.logistics.quarantine_models import (
    QuarantineDuty,
    QuarantineItem,
    QuarantineReason,
)
from airworthiness_plus.logistics.services import maintenance_approvals
from airworthiness_plus.organisations.models import ApprovalType, Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.tooling import assessments
from airworthiness_plus.tooling.assessment_models import (
    AlternativeToolAssessment,
    Availability,
    NeedControl,
    ToolingEvaluation,
)
from airworthiness_plus.tooling.models import Tool, ToolAction, ToolDelegation

APPROVAL_REFERENCE = "UK.CAO.[Number]"
DAY = date(2026, 11, 18)
NAMED_FROM = date(2026, 1, 1)
PROCEDURE = "Exposition C.3"

ITEMS = (
    # item, identity, reason, detail, source, since, tag, aircraft, decision, decided, basis,
    # done on, what was done
    (
        "Alternator",
        "[Alternator Part and Serial Number]",
        QuarantineReason.INFORMATION,
        "Suspected Unapproved Part, CAA Form 1 Does Not Match",
        "Owner Supplied for G-FMNO",
        date(2026, 11, 6),
        "Unserviceable Tag",
        "",
        "Store",
        date(2026, 11, 7),
        "Held for the Civil Aviation Authority, Suspected Unapproved Part Reported 7 November",
        None,
        "",
    ),
    (
        "Magneto",
        "Part Number [Part Number]",
        QuarantineReason.INFORMATION,
        "No Release Document, Status Cannot Be Determined",
        "Found in Bay A at the Stock Check",
        date(2026, 11, 9),
        "Unserviceable Tag",
        "",
        "Maintain",
        date(2026, 11, 10),
        "To [Engine Overhaul Organisation] for Inspection and CAA Form 1",
        None,
        "",
    ),
    (
        "Stabilator Trim Cable",
        "Part Number [Part Number]",
        QuarantineReason.NON_REPAIRABLE,
        "Frayed at Pulley",
        "Removed From G-DGHI 15 November 2026, WP-2026-046",
        date(2026, 11, 15),
        "Unsalvageable Tag",
        "G-DGHI",
        "Store",
        date(2026, 11, 16),
        "Retained for OR-2026-002 Follow-Up, Mutilate After the Follow-Up Report",
        None,
        "",
    ),
    (
        "Propeller Spinner",
        "Part Number [Part Number]",
        QuarantineReason.NON_REPAIRABLE,
        "Cracked",
        "Removed From G-CDEF 2 November 2026, WP-2026-043",
        date(2026, 11, 2),
        "Unsalvageable Tag",
        "G-CDEF",
        "Mutilate",
        date(2026, 11, 2),
        "Non-Repairable Crack",
        date(2026, 11, 6),
        "Cut Into Several Pieces",
    ),
    (
        "Main Tyre",
        "Part Number [Part Number]",
        QuarantineReason.NON_REPAIRABLE,
        "Worn Beyond Limit",
        "Removed From G-ABCD 22 October 2026, Pilot-Owner Maintenance",
        date(2026, 10, 22),
        "Unsalvageable Tag",
        "G-ABCD",
        "Mutilate",
        date(2026, 10, 23),
        "Worn Beyond Limit, Owner Agreed",
        date(2026, 10, 23),
        "Bead and Sidewall Cut Through",
    ),
)


def _primary(organisation: Organisation) -> bool:
    return organisation.approval_reference == APPROVAL_REFERENCE and any(
        approval.approval == ApprovalType.PART_CAO
        for approval in maintenance_approvals(organisation, DAY)
    )


def _person(organisation: Organisation, name: str) -> Person | None:
    return Person.objects.filter(organisation=organisation, full_name=name).first()


def add_quarantine(organisation: Organisation, actor: User) -> int:
    """Name the responsibilities and add the five board items once. Return the items added."""
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if not _primary(organisation) or QuarantineItem.objects.exists():
            return 0
        chris = _person(organisation, "Chris Moore")
        sam = _person(organisation, "Sam Patel")
        store = StoreLocation.objects.filter(
            name="[Secure Quarantine Store]", kind=LocationKind.QUARANTINE
        ).first()
        if chris is None or sam is None or store is None:
            return 0
        for who, duty in (
            (chris, QuarantineDuty.DECIDE),
            (chris, QuarantineDuty.DISPOSE),
            (chris, QuarantineDuty.ACCESS),
            (sam, QuarantineDuty.ACCESS),
        ):
            if quarantine.held_by(who, duty, NAMED_FROM) is None:
                quarantine.appoint(
                    organisation,
                    person=who,
                    duty=duty,
                    starts_on=NAMED_FROM,
                    procedure=PROCEDURE,
                    evidence="[Sample Appointment Reference]",
                )
        alternator = Receipt.objects.filter(
            item="Alternator", disposition__outcome=Destination.QUARANTINE
        ).first()
        count = 0
        for (
            item,
            identity,
            reason,
            detail,
            source,
            since,
            tag,
            registration,
            decision,
            decided_on,
            basis,
            done_on,
            done,
        ) in ITEMS:
            receipt = alternator if item == "Alternator" else None
            if receipt is not None and receipt.disposition.disposition_on > since:
                receipt = None
            recorded = quarantine.quarantine(
                organisation,
                item=item,
                identity=identity,
                reason=reason,
                detail=detail,
                source=source,
                quarantined_on=since,
                location=store,
                tag=tag,
                receipt=receipt,
                aircraft=Aircraft.objects.filter(registration=registration).first()
                if registration
                else None,
            )
            quarantine.decide(
                recorded, decision=decision, decided_on=decided_on, decided_by=chris, basis=basis
            )
            if done_on is not None:
                quarantine.complete(
                    recorded,
                    completed_on=done_on,
                    done=done,
                    evidence="[Sample Mutilation Record]",
                )
            count += 1
        return count


def _tool(organisation: Organisation, asset: str, description: str) -> Tool | None:
    """Register a tool of the board that the register's sample lacks, on its first day."""
    found = Tool.objects.filter(asset_id__iexact=asset).first()
    if found is not None:
        return found
    grant = (
        ToolDelegation.objects.filter(action=ToolAction.REGISTER, person__user__isnull=False)
        .select_related("person")
        .first()
    )
    if grant is None or grant.person.user_id is None:
        return None
    # The register's delegations start on 18 November 2026, and its person registers.
    with working_for(organisation.id, grant.person.user_id):
        return Tool.objects.create(
            organisation=organisation,
            submission=uuid5(NAMESPACE_URL, f"airworthiness-plus/sample/alternative/{asset}"),
            asset_id=asset,
            description=description,
            site=grant.site,
            location="Tool Board 2",
            owner="Organisation",
            registered_on=DAY,
            delegation=grant,
        )


# The three assessments of the Alternative Tooling board. The register's sample starts on
# 18 November 2026, so each tool is accepted that day; the board's 2025-A01 is 2026-A01.
ASSESSMENTS = (
    (
        "Brake Lining Riveting Tool",
        "Brake Lining Riveting Tool, [Part Number]",
        "Aircraft Maintenance Manual, [Reference]",
        ("0302", "Brake Lining Riveting Tool"),
        date(2026, 10, 1),
        (
            (date(2026, 10, 2), True, "Technical Specification 2026-TS-01"),
            (date(2026, 10, 20), True, "Bought From [Parts Distributor]"),
            (DAY, True, "Inspected Against the Specification, Entered as Tool 0302"),
            (DAY, False, "Rivet Head Form Outside the Manual's Limits"),
        ),
        ("Rejected", "Named Tool Bought Instead"),
    ),
    (
        "Wheel Bearing Puller 0303",
        "Wheel Bearing Puller, [Part Number]",
        "Aircraft Maintenance Manual, [Reference]",
        ("0303", "Wheel Bearing Puller"),
        date(2026, 10, 15),
        (
            (date(2026, 10, 16), True, "Technical Specification 2026-TS-02"),
            (date(2026, 11, 2), True, "Bought From [Parts Distributor]"),
            (DAY, True, "Inspected Against the Specification, Entered as Tool 0303"),
            (DAY, True, "Side by Side with the Named Tool on G-DGHI"),
            (DAY, True, "Signed by the Assessor After Validation"),
            (DAY, True, "Verified Equivalent Added to the Tool List, Exposition Revision 8"),
            (DAY, True, "Task Card Names Tool 0303"),
        ),
        ("Released", "Equivalent"),
    ),
    (
        "Magneto Timing Indicator 0304",
        "Timing Indicator, [Part Number]",
        "Engine Maintenance Manual, [Reference]",
        ("0304", "Magneto Timing Indicator"),
        date(2026, 11, 1),
        (
            (date(2026, 11, 2), True, "Technical Specification 2026-TS-03"),
            (date(2026, 11, 3), True, "Bought From [Parts Distributor], 3 November 2026"),
            (DAY, True, "Inspected Against the Specification, Entered as Tool 0304"),
        ),
        None,
    ),
)


def add_tooling(organisation: Organisation, actor: User) -> int:
    """Add the board's three assessments and the PA-28 evaluation once. Return how many."""
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if (
            not _primary(organisation)
            or AlternativeToolAssessment.objects.exists()
            or ToolingEvaluation.objects.exists()
        ):
            return 0
        chris = _person(organisation, "Chris Moore")
        adapter = Tool.objects.filter(asset_id="0301").first()
        jack = Tool.objects.filter(asset_id="0210").first()
        wrench = Tool.objects.filter(asset_id="0142").first()
        if chris is None or adapter is None or jack is None or wrench is None:
            return 0
        made = []
        for alternative, named, data, (asset, description), started, steps, outcome in ASSESSMENTS:
            accepted = _tool(organisation, asset, description)
            if accepted is None:
                return 0
            assessment = assessments.start(
                organisation,
                approval=ApprovalType.PART_CAO,
                named_tool=named,
                data_reference=data,
                alternative=alternative,
                assessor=chris,
                started_on=started,
            )
            for index, (done_on, satisfactory, evidence) in enumerate(steps):
                assessments.record_step(
                    assessment,
                    done_on=done_on,
                    satisfactory=satisfactory,
                    evidence=evidence,
                    tool=accepted if index == 2 else None,
                )
            if outcome is not None:
                assessments.decide(
                    assessment, outcome=outcome[0], decided_on=DAY, reason=outcome[1]
                )
            made.append(assessment)
        _, released, magneto = made
        evaluation = assessments.evaluate(
            organisation,
            type_rating="Piper PA-28 Series (Lycoming)",
            approval=ApprovalType.PART_CAO,
            evaluated_on=date(2026, 11, 10),
            evaluator=chris,
            basis="Day-to-Day Tools Up to the Annual or 100-Hour Inspection",
        )
        held = Availability.HELD
        for task, named, control, availability, tool, chosen, arrangement in (
            ("Fastener Torque, General", "Torque Wrenches, 20 to 100 Newton Metres",
             NeedControl.CALIBRATION, held, wrench, None, ""),
            ("Jacking", "Jack Point Adapter, [Part Number]", NeedControl.BEFORE_USE,
             held, adapter, None, ""),
            ("Jacking", "Hydraulic Aircraft Jack, 3 Tonnes", NeedControl.SERVICING,
             held, jack, None, ""),
            ("Main Wheel Bearing Removal", "Wheel Bearing Puller, [Part Number]",
             NeedControl.BEFORE_USE, Availability.ALTERNATIVE, None, released, ""),
            ("Magneto Timing", "Timing Indicator, [Part Number]", NeedControl.BEFORE_USE,
             Availability.ALTERNATIVE, None, magneto, ""),
            ("Propeller Dynamic Balance", "Propeller Dynamic Balancing Kit",
             NeedControl.CALIBRATION, Availability.ACCESS, None, None,
             "Loan From [Propeller Organisation]"),
        ):  # fmt: skip
            assessments.add_need(
                evaluation,
                task=task,
                data_reference="Aircraft Maintenance Manual, [Reference]",
                named_tool=named,
                control=control,
                occasional=availability == Availability.ACCESS,
                availability=availability,
                tool=tool,
                assessment=chosen,
                arrangement=arrangement,
            )
        return 4
