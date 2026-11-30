"""The Commercial boards' sample: enquiries, quotes, invoices (Phase 8 of the canvas build).

From design-system/SampleData.md, Commercial. Each part is added once: an
organisation that already holds a record of the part is given nothing of
it again, and records are never deleted, so a record of the part is the
sign that it was added (Decisions.md, Phase 8). Everything is written
through the services the pages use.
"""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial import invoices, quotes, services
from airworthiness_plus.commercial.models import (
    Enquiry,
    Invoice,
    InvoiceKind,
    Method,
    Outcome,
    Quote,
    Source,
)
from airworthiness_plus.commercial.quotes import Line
from airworthiness_plus.contracts import services as contract_services
from airworthiness_plus.contracts.models import Contract, WorkOrder
from airworthiness_plus.contracts.models import Outcome as OrderOutcome
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.programme.models import WorkDone
from airworthiness_plus.releases.models import Release

# Reference number, from, registration, asked for, detail, received, source,
# replied. The registrations of the sample fleet are given as aircraft of the
# records; the others are a prospective customer's.
ENQUIRIES: tuple[tuple[int, str, str, str, str, date, Source, date | None], ...] = (
    (29, "[Prospective Customer]", "[Registration]", "Engine Overhaul, Turbine", "",
     date(2026, 10, 27), Source.MARKETPLACE, None),
    (31, "", "G-HKLM", "Continuing Airworthiness Management", "",
     date(2026, 11, 2), Source.REFERRAL, date(2026, 11, 3)),
    (32, "", "G-ABCD", "Landing Light Replacement", "",
     date(2026, 11, 11), Source.EXISTING_CUSTOMER, date(2026, 11, 12)),
    (33, "", "G-DGHI", "Stabilator Trim Cable Rectification", "",
     date(2026, 11, 14), Source.EXISTING_CUSTOMER, date(2026, 11, 14)),
    (34, "", "G-FMNO", "50-Hour Check", "",
     date(2026, 11, 13), Source.EXISTING_CUSTOMER, date(2026, 11, 16)),
    (35, "", "G-EJKL", "Annual Check and Right Headset Socket", "",
     date(2026, 11, 10), Source.EXISTING_CUSTOMER, date(2026, 11, 11)),
    (36, "[Prospective Customer]", "[Registration]",
     "Annual Check, Robin DR 400 series (Lycoming)", "Wooden Structure",
     date(2026, 11, 17), Source.MARKETPLACE, None),
)  # fmt: skip


def _aircraft(registration: str) -> Aircraft | None:
    return Aircraft.objects.filter(registration=registration).first()


def add_enquiries(organisation: Organisation, actor: User) -> int:
    """Add the enquiries of the Enquiries board once (REQ-622 to REQ-624).

    E-2026-029 is declined as outside the scope of approval on the day
    after it came; E-2026-031 is closed by the contract for G-HKLM. The
    others are closed through their quotes, which are added with the quotes.
    """
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update().get(pk=organisation.pk)
        required = {entry[2] for entry in ENQUIRIES if not entry[1]}
        owned = Aircraft.objects.filter(
            organisation=organisation, registration__in=required, customer__isnull=False
        )
        if (
            Enquiry.objects.filter(organisation=organisation).exists()
            or set(owned.values_list("registration", flat=True)) != required
        ):
            return 0
        added = 0
        for (
            number,
            name,
            registration,
            asked_for,
            detail,
            received_on,
            source,
            replied_on,
        ) in ENQUIRIES:
            aircraft = _aircraft(registration)
            enquiry = services.record_enquiry(
                organisation,
                number=number,
                customer=aircraft.customer if aircraft else None,
                name=name,
                aircraft=aircraft,
                registration="" if aircraft else registration,
                asked_for=asked_for,
                detail=detail,
                received_on=received_on,
                source=source,
            )
            if replied_on is not None:
                services.record_reply(enquiry, replied_on)
            added += 1
        declined = Enquiry.objects.get(number=29)
        services.close_enquiry(
            declined,
            outcome=Outcome.DECLINED,
            closed_on=date(2026, 10, 28),
            reason="Outside Scope of Approval",
        )
        signed = Enquiry.objects.get(number=31)
        contract = Contract.objects.filter(registration="G-HKLM").first()
        if contract is not None:
            services.close_enquiry(
                signed,
                outcome=Outcome.CONTRACT_SIGNED,
                closed_on=contract.signed_on,
                contract=contract,
            )
        return added


# Number, registration, enquiry, work, sent, accepted, the work order already
# recorded under Contracts, and the lines. The lines of Q-2026-023 are the
# board's; those of the others are made up to the board's totals.
QUOTES: tuple[tuple[int, str, int | None, str, date, date | None, str, tuple[Line, ...]], ...] = (
    (19, "G-CDEF", None, "100-Hour Check and Propeller Spinner", date(2026, 10, 20),
     date(2026, 10, 21), "", (
        Line("100-Hour Check, Robin DR 400 series (Lycoming)", 160_000,
             "Maintenance Programme", "20 Hours"),
        Line("Propeller Spinner Replacement", 16_000, "Owner Request", "2 Hours"),
        Line("Parts and Materials", 38_000, "From Stores or [Parts Distributor]", "Estimate"),
     )),
    (20, "G-ABCD", 32, "Landing Light Replacement, Engine Oil and Filter Change",
     date(2026, 11, 12), date(2026, 11, 12), "Landing Light Replacement", (
        Line("Landing Light Replacement", 12_000, "Deferred Defect", "1.5 Hours"),
        Line("Engine Oil and Filter Change", 8_000, "Owner Request", "1 Hour"),
        Line("Parts and Materials", 11_500, "From Stores or [Parts Distributor]", "Estimate"),
     )),
    (21, "G-DGHI", 33, "Stabilator Trim Cable Rectification", date(2026, 11, 14),
     date(2026, 11, 14), "Stabilator Trim Cable Rectification", (
        Line("Stabilator Trim Cable Rectification", 72_000, "Defect, Aircraft Grounded",
             "9 Hours"),
        Line("Parts and Materials", 26_000, "From Stores or [Parts Distributor]", "Estimate"),
     )),
    (22, "G-FMNO", 34, "50-Hour Check", date(2026, 11, 16), date(2026, 11, 16),
     "50-Hour Check", (
        Line("50-Hour Check, Grob G115/120 Series (Lycoming)", 32_000,
             "Maintenance Programme", "4 Hours"),
        Line("Parts and Materials", 10_000, "From Stores or [Parts Distributor]", "Estimate"),
     )),
    (23, "G-EJKL", 35, "Annual Check and Right Headset Socket", date(2026, 11, 17), None, "", (
        Line("Annual Check, Cessna/Reims-Cessna 152/F152 Series (Lycoming)", 128_000,
             "Maintenance Programme, Owner Declared, Issue 1", "16 Hours"),
        Line("Right Headset Socket Replacement", 12_000,
             "Deferred Defect, Limit 12 December 2026", "1.5 Hours"),
        Line("Parts and Materials", 31_000, "From Stores or [Parts Distributor]", "Estimate"),
        Line("Airworthiness Review Support", 15_000, "Physical Survey With the Check",
             "1.5 Hours"),
     )),
)  # fmt: skip


def add_quotes(organisation: Organisation, actor: User) -> int:
    """Add the quotes of the Quotes board once (REQ-627 to REQ-629).

    The accepted quotes of G-ABCD, G-DGHI and G-FMNO are the written orders
    of the work orders already recorded under Contracts. Q-2026-019 makes
    its own, which is completed with the 100-hour check on 4 November 2026.
    E-2026-032 and E-2026-033 are then closed as accepted.
    """
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update().get(pk=organisation.pk)
        if Quote.objects.exists():
            return 0
        added = 0
        for (
            number,
            registration,
            enquiry_number,
            work,
            sent_on,
            accepted_on,
            order,
            lines,
        ) in QUOTES:
            aircraft = _aircraft(registration)
            if aircraft is None:
                continue
            enquiry = (
                Enquiry.objects.filter(number=enquiry_number).first() if enquiry_number else None
            )
            quote = quotes.write_quote(
                aircraft,
                number=number,
                enquiry=enquiry,
                work=work,
                sent_on=sent_on,
                lines=list(lines),
            )
            added += 1
            if accepted_on is None:
                continue
            existing = WorkOrder.objects.filter(
                aircraft=aircraft, work=order, closed_on__isnull=True
            ).first()
            quote = quotes.accept_quote(quote, accepted_on=accepted_on, work_order=existing)
            if number == 19 and quote.work_order is not None:
                done = WorkDone.objects.filter(aircraft=aircraft, description="100-Hour Check")
                contract_services.close_work_order(
                    quote.work_order,
                    closed_on=date(2026, 11, 4),
                    outcome=OrderOutcome.COMPLETED,
                    work_done=done.first(),
                )
        for enquiry_number, closed_on in ((32, date(2026, 11, 12)), (33, date(2026, 11, 14))):
            enquiry = Enquiry.objects.filter(number=enquiry_number, closed_on__isnull=True).first()
            if enquiry is not None and services.has_accepted_quote(enquiry):
                services.close_enquiry(enquiry, outcome=Outcome.ACCEPTED, closed_on=closed_on)
        return added


def add_invoices(organisation: Organisation, actor: User) -> int:
    """Add the four example invoices and the two received quarterly fees once."""
    with working_for(organisation.pk, actor.pk), transaction.atomic():
        Organisation.objects.select_for_update().get(pk=organisation.pk)
        if Invoice.objects.filter(organisation=organisation).exists():
            return 0
        quote = Quote.objects.filter(organisation=organisation, year=2026, number=19).first()
        if not quote or not quote.work_order or not quote.work_order.work_done_id:
            return 0
        release = Release.objects.filter(work_id=quote.work_order.work_done_id).first()
        contracts = {
            c.registration: c
            for c in Contract.objects.filter(
                organisation=organisation,
                registration__in=["G-BXYZ", "G-DGHI"],
                ended_on__isnull=True,
            )
        }
        fmno = Aircraft.objects.filter(organisation=organisation, registration="G-FMNO").first()
        if not release or not fmno or not fmno.customer or len(contracts) != 2:
            return 0
        invoices.raise_invoice(
            organisation,
            kind=InvoiceKind.OTHER_WORK,
            number=137,
            customer=fmno.customer,
            other_aircraft=fmno,
            raised_on=date(2026, 10, 5),
            work="Owner-Supplied Alternator, Receiving Inspection and Quarantine",
            lines=[Line("Receiving Inspection and Quarantine", 18500)],
        )
        for number, registration, received_day in [(139, "G-DGHI", 30), (140, "G-BXYZ", 28)]:
            fee = invoices.raise_invoice(
                organisation,
                kind=InvoiceKind.CONTRACT_FEE,
                contract=contracts[registration],
                number=number,
                raised_on=date(2026, 10, 1),
                work="Continuing Airworthiness Management, Quarter 4",
                lines=[Line("Quarterly Management Fee", 36000)],
            )
            invoices.record_payment(
                fee,
                received_on=date(2026, 10, received_day),
                amount=invoices.summary(fee, fee.raised_on).amounts.gross,
                method=Method.BANK_TRANSFER,
            )
        invoices.raise_invoice(
            organisation,
            kind=InvoiceKind.RELEASED_WORK,
            number=141,
            release=release,
            quote=quote,
            raised_on=date(2026, 11, 5),
            work=quote.work,
            lines=[
                Line(line.description, line.amount, line.basis, line.quantity)
                for line in quote.lines.all()
            ],
        )
        return 4


def add(organisation: Organisation, actor: User) -> int:
    """Add every part of the Commercial sample that is not there yet."""
    return (
        add_enquiries(organisation, actor)
        + add_quotes(organisation, actor)
        + add_invoices(organisation, actor)
    )
