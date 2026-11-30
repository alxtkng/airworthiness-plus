"""Complete the primary sample Maintenance Data board from its published synthetic register."""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.history.session import working_for
from airworthiness_plus.maintenance_data import queries, services
from airworthiness_plus.maintenance_data.models import DataQuery, DataSet, HoldingBasis, Kind
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.sample.models import Added, Part

# The board gives the last check. The next check of each additional synthetic set is ours.
SETS = (
    (
        "Piper PA-28 Series Maintenance Manual",
        "Piper Aircraft",
        "Piper PA-28 Series (Lycoming)",
        Kind.INSTRUCTIONS,
        2,
    ),
    (
        "Cessna 152 Series Maintenance Manual",
        "Textron Aviation",
        "Cessna/Reims-Cessna 152/F152 Series (Lycoming)",
        Kind.INSTRUCTIONS,
        2,
    ),
    (
        "Cessna 172 Series Maintenance Manual",
        "Textron Aviation",
        "Cessna/Reims-Cessna 172/F172 Series (Lycoming)",
        Kind.INSTRUCTIONS,
        2,
    ),
    (
        "Robin DR 400 Maintenance Manual",
        "[Type Certificate Holder]",
        "Robin DR 400 series (Lycoming)",
        Kind.INSTRUCTIONS,
        2,
    ),
    (
        "Lycoming Service Instructions and Bulletins",
        "Lycoming Engines",
        "Piston Engines, Lycoming",
        Kind.COMPONENT,
        16,
    ),
    (
        "Continental Service Information",
        "Continental Aerospace Technologies",
        "Piston Engines, Continental",
        Kind.COMPONENT,
        16,
    ),
    (
        "Propeller Maintenance Manual",
        "[Propeller Manufacturer]",
        "C16 Propellers",
        Kind.COMPONENT,
        2,
    ),
    (
        "Airworthiness Directives",
        "Civil Aviation Authority and State of Design",
        "All Types in Scope",
        Kind.DIRECTIVE,
        16,
    ),
)


def add(organisation: Organisation, by: User) -> int:
    with working_for(organisation.pk, by.pk), transaction.atomic():
        Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        # No demo is added to another organisation or to a site without the primary sample fleet.
        aircraft = Aircraft.objects.filter(organisation=organisation, registration="G-BXYZ").first()
        if aircraft is None or organisation.approval_reference != "UK.CAO.[Number]":
            return 0
        # The primary sample is added once. Later edits remain in place.
        if Added.objects.filter(
            organisation=organisation, part=Part.MAINTENANCE_DATA_BOARD
        ).exists():
            return 0
        added = {}
        for title, author, rating, kind, day in SETS:
            if DataSet.objects.filter(organisation=organisation, title=title).exists():
                continue
            checked = date(2026, 11, day)
            data = services.record_data(
                organisation=organisation,
                title=title,
                author=author,
                kind=kind,
                applies_to=[rating],
                revision="[Revision]",
                revision_date=checked,
                amendment_service="[Amendment Service]",
            )
            services.record_check(
                data,
                checked_by=by,
                checked_on=checked,
                result="No Amendment",
                next_due=date(2027, 1, 15),
            )
            added[title] = data
        if manual := added.get(SETS[0][0]):
            if not DataQuery.objects.filter(
                organisation=organisation, safety_reference="SR-2026-015"
            ).exists():
                queries.add_query(
                    manual,
                    safety_reference="SR-2026-015",
                    subject="Torque Value on the Work Card Differed From the Maintenance Manual",
                    raised_on=date(2026, 11, 17),
                )
        customer = DataSet.objects.filter(
            organisation=organisation,
            customer_provided=True,
            title="[Supplementary Type Certificate Instructions]",
            customer_aircraft__isnull=True,
            provided_by="Syndicate of 6",
        ).first()
        if customer:
            services.record_holding_basis(
                customer, aircraft=aircraft, held_until=HoldingBasis.CONTRACT
            )
        Added.objects.create(organisation=organisation, part=Part.MAINTENANCE_DATA_BOARD)
        return len(added)
