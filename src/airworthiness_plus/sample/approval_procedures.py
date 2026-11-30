"""The second sample organisation's Phase 10 procedures (REQ-740 to REQ-779).

design-system/SampleData.md, Second Organisation, Phase 10. The second organisation holds
Part-CAMO and Part-145, so it is the one that shows them. Every value is made up, with
placeholders in square brackets. Each part is added once, through the same services as
the pages, and a part already there is left as it is.
"""

from datetime import date

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.approval_procedures import services
from airworthiness_plus.approval_procedures.models import (
    Concession,
    DataInaccuracy,
    EngineeringDesign,
    ExternalTeam,
    FollowUp,
    Problem,
)
from airworthiness_plus.maintenance_data import services as data_services
from airworthiness_plus.maintenance_data.models import DataSet, Kind
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person

MANUAL = "Piper PA-28 Series Maintenance Manual"
CERTIFYING = "[Second Certifying Staff Name]"
MANAGER = "[Second Continuing Airworthiness Manager]"


def _person(organisation: Organisation, name: str) -> Person:
    found: Person = Person.objects.get(organisation=organisation, full_name=name)
    return found


def add_data_inaccuracy(organisation: Organisation) -> int:
    """The tension table found ambiguous, told to its author. Return records added."""
    if DataInaccuracy.objects.filter(organisation=organisation).exists():
        return 0
    manual = DataSet.objects.filter(organisation=organisation, title=MANUAL).first()
    added = 0
    if manual is None:
        manual = data_services.record_data(
            organisation=organisation,
            title=MANUAL,
            author="[Type Certificate Holder]",
            kind=Kind.INSTRUCTIONS,
            applies_to=["Piper PA-28 Series (Lycoming)"],
            revision="[Revision Number]",
            revision_date=date(2026, 6, 1),
        )
        added += 2
    report = services.report_inaccuracy(
        organisation,
        data_set=manual,
        revision="[Revision Number]",
        location="Chapter 27, Stabilator Trim Cable Tension Table",
        problem=Problem.AMBIGUOUS,
        description="The table gives two tensions for the same temperature band",
        effect="Task held at the rigging check until the author replies",
        found_on=date(2026, 11, 10),
        found_by=_person(organisation, CERTIFYING),
        safety_report="SR-2026-003",
    )
    services.follow_up_inaccuracy(
        report,
        kind=FollowUp.NOTIFIED,
        dated=date(2026, 11, 11),
        by=_person(organisation, MANAGER),
        detail="Technical query to [Type Certificate Holder], [Query Reference]",
    )
    return added + 2


def add(organisation: Organisation) -> int:
    """Add each Phase 10 part the organisation lacks. Return how many records were added.

    The caller sets the organisation and the user the history names.
    """
    count = add_data_inaccuracy(organisation)
    if not ExternalTeam.objects.filter(
        organisation=organisation, team="[Second Inspection Team]", scope="[Inspection Work Order]"
    ).exists():
        services.record_external_team(
            organisation,
            team="[Second Inspection Team]",
            facility="[Second Hangar]",
            scope="[Inspection Work Order]",
            engaged_by="Host Organisation",
            release_basis="External Team Approval",
            external_approval="UK.145.[External Team]",
            hazards="Other work may change the agreed aircraft configuration",
            controls="Coordinate task limits and brief both teams before work",
            arrangements="Separate work areas; team release against the inspection work order",
            dated=date(2026, 11, 12),
            by=_person(organisation, "[Second Maintenance Manager]"),
        )
        count += 1
    if not Concession.objects.filter(
        organisation=organisation, title="[Temporary Records Location]"
    ).exists():
        services.record_concession(
            organisation,
            title="[Temporary Records Location]",
            procedure="[Exposition Records Procedure and Revision]",
            justification="Records room refurbishment",
            conditions="Maintain access control and inventory at the temporary location",
            compliance="Record retention and access reviewed against Part-145",
            valid_from=date(2026, 11, 18),
            valid_to=date(2026, 11, 30),
            dated=date(2026, 11, 14),
            by=_person(organisation, "[Second Maintenance Manager]"),
        )
        count += 1
    if not EngineeringDesign.objects.filter(
        organisation=organisation, title="[Repair Design Package]"
    ).exists():
        design = services.record_design(
            organisation,
            title="[Repair Design Package]",
            category="Repair",
            revision="[Design Reference] Issue 1",
            applicability="Piper PA-28 Series, G-JNOP",
            aircraft=Aircraft.objects.get(organisation=organisation, registration="G-JNOP"),
            documents="[Drawing Register] and [Supporting Analysis]",
            dated=date(2026, 11, 10),
            by=_person(organisation, "[Second Maintenance Manager]"),
        )
        services.progress_design(
            design,
            kind="Accepted for Submission",
            dated=date(2026, 11, 11),
            by=_person(organisation, MANAGER),
            evidence="[Design Acceptance Reference] Issue 1",
        )
        count += 2
    return count
