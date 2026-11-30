"""What can be done with quotes. Views check the role first (REQ-627 to REQ-631).

A quote is priced in whole pence; its total is the sum of its lines
(``airworthiness_rules.money``). An accepted quote becomes the written work
order: CAO.A.055(b), read in the UK text on 27 November 2026, has a written
work order agreed between the organisation and whoever requests the
maintenance before it starts, clearly establishing the maintenance to be
carried out (Decisions.md, Regulation Facts in Use).
"""

from dataclasses import dataclass
from datetime import date

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial.models import Enquiry, Quote, QuoteLine
from airworthiness_plus.commercial.services import RefusedError, numbered, settings_for
from airworthiness_plus.contracts import services as contract_services
from airworthiness_plus.contracts.models import OrderedBy, WorkOrder
from airworthiness_plus.organisations.models import Organisation
from airworthiness_rules import commercial as rules
from airworthiness_rules import money

MOST_LINES = 6
"""Ours: the lines one quote may have on the page."""


@dataclass(frozen=True)
class Line:
    """One line of a quote as it is given, before it is recorded."""

    description: str
    amount: int
    basis: str = ""
    quantity: str = ""


@transaction.atomic
def write_quote(
    aircraft: Aircraft,
    *,
    work: str,
    sent_on: date,
    lines: list[Line],
    enquiry: Enquiry | None = None,
    number: int | None = None,
) -> Quote:
    """Record a priced quote sent to the owner of an aircraft (REQ-627).

    Valid for the organisation's quote validity from the day it was sent.
    It has at least one line, each with what it is and an amount.
    """
    work = work.strip()
    if not work:
        raise RefusedError("A Quote Says What Work Is Quoted")
    if sent_on > aircraft_services.today():
        raise RefusedError("A Quote Is Not Sent After Today")
    if not lines:
        raise RefusedError("A Quote Has at Least One Line")
    if len(lines) > MOST_LINES:
        raise RefusedError("A Quote Has at Most 6 Lines")
    for line in lines:
        if not line.description.strip():
            raise RefusedError("Each Line Says What It Is")
        if not 0 <= line.amount <= money.MOST_PENCE:
            raise RefusedError("Each Line Has an Amount From £0.00 to £10,000,000.00")
    organisation = Organisation.objects.select_for_update().get(pk=aircraft.organisation_id)
    if enquiry is not None:
        if enquiry.closed_on is not None:
            raise RefusedError("This Enquiry Is Closed")
        if enquiry.aircraft_id is not None and enquiry.aircraft_id != aircraft.pk:
            raise RefusedError("The Enquiry Is for Another Aircraft")
        if sent_on < enquiry.received_on:
            raise RefusedError("A Quote Is Not Sent Before Its Enquiry Was Received")
    days = settings_for(organisation).quote_valid_days
    quote = Quote.objects.create(
        organisation=organisation,
        year=sent_on.year,
        number=numbered(Quote, organisation, sent_on.year, number),
        enquiry=enquiry,
        aircraft=aircraft,
        work=work,
        sent_on=sent_on,
        valid_to=rules.add_days(sent_on, days),
    )
    for position, line in enumerate(lines, start=1):
        QuoteLine.objects.create(
            organisation=organisation,
            quote=quote,
            position=position,
            description=line.description.strip(),
            basis=line.basis.strip(),
            quantity=line.quantity.strip(),
            amount=line.amount,
        )
    # The customer, their name and the registration are written by the database.
    quote.refresh_from_db()
    return quote


def total(quote: Quote) -> int:
    """Return the total of a quote: the sum of its lines, in pence, excluding tax."""
    return money.total(line.amount for line in quote.lines.all())


@transaction.atomic
def accept_quote(quote: Quote, *, accepted_on: date, work_order: WorkOrder | None = None) -> Quote:
    """Record that the customer accepted a quote, and make its written work order (REQ-629).

    Accepted on or after the day it was sent, within its validity and not
    after today. The work order is for the quote's aircraft and work,
    ordered by the owner and agreed on the day of acceptance. Where the
    order was recorded first, it is named instead: open, of the same
    aircraft, agreed on or before the day of acceptance, and not the order
    of another quote.
    """
    Aircraft.objects.select_for_update().get(pk=quote.aircraft_id)
    quote = Quote.objects.select_for_update().get(pk=quote.pk)
    if quote.accepted_on is not None or quote.declined_on is not None:
        raise RefusedError("This Quote Is Already Accepted or Declined")
    if accepted_on < quote.sent_on:
        raise RefusedError("A Quote Is Not Accepted Before It Was Sent")
    if accepted_on > quote.valid_to:
        raise RefusedError("A Quote Is Not Accepted After It Is Valid To")
    if accepted_on > aircraft_services.today():
        raise RefusedError("A Quote Is Not Accepted After Today")
    if work_order is None:
        work_order = contract_services.add_work_order(
            quote.aircraft, work=quote.work, ordered_by=OrderedBy.OWNER, agreed_on=accepted_on
        )
    else:
        if work_order.aircraft_id != quote.aircraft_id:
            raise RefusedError("The Work Order Is for Another Aircraft")
        if work_order.closed_on is not None:
            raise RefusedError("The Work Order Is Closed")
        if work_order.agreed_on > accepted_on:
            raise RefusedError("The Work Order Was Agreed After the Quote Was Accepted")
        if Quote.objects.filter(work_order=work_order).exists():
            raise RefusedError("The Work Order Is the Order of Another Quote")
    quote.accepted_on, quote.work_order = accepted_on, work_order
    quote.save(update_fields=["accepted_on", "work_order"])
    return quote


@transaction.atomic
def decline_quote(quote: Quote, *, declined_on: date) -> Quote:
    """Record that the customer declined a quote (REQ-628). Recorded once."""
    quote = Quote.objects.select_for_update().get(pk=quote.pk)
    if quote.accepted_on is not None or quote.declined_on is not None:
        raise RefusedError("This Quote Is Already Accepted or Declined")
    if declined_on < quote.sent_on:
        raise RefusedError("A Quote Is Not Declined Before It Was Sent")
    if declined_on > aircraft_services.today():
        raise RefusedError("A Quote Is Not Declined After Today")
    quote.declined_on = declined_on
    quote.save(update_fields=["declined_on"])
    return quote


def invoiced(quote: Quote) -> bool:
    """Return whether an invoice not made void names the quote. Invoices are built after quotes."""
    found = getattr(quote, "invoices", None)
    return found is not None and found.filter(voided_on__isnull=True).exists()


@dataclass(frozen=True)
class QuoteSummary:
    """One quote and what is shown of it."""

    quote: Quote
    today: date

    @property
    def total(self) -> int:
        return total(self.quote)

    @property
    def total_text(self) -> str:
        return money.pounds(self.total)

    @property
    def status(self) -> str:
        """Return the quote's status, as the Quotes board writes it (REQ-628)."""
        quote = self.quote
        if quote.declined_on is not None:
            return "Declined"
        if quote.accepted_on is not None:
            return "Invoiced" if invoiced(quote) else "Accepted"
        return "Expired" if self.today > quote.valid_to else "Awaiting Acceptance"

    @property
    def note(self) -> str:
        """Return what the quote led to: its work order and how it is planned."""
        quote = self.quote
        if quote.declined_on is not None:
            return f"Declined {_long(quote.declined_on)}"
        if quote.accepted_on is None:
            return f"Sent {_long(quote.sent_on)}"
        order = quote.work_order
        assert order is not None  # noqa: S101  held by the database
        packages = [package.reference for package in order.packages.all()]
        planned = ", ".join(packages) if packages else "Not Planned"
        return f"Work Order {_long(order.agreed_on)}, {planned}"


def _long(day: date) -> str:
    from airworthiness_plus.interface.formatting import long_date

    return long_date(day)


def quote_lines(today: date) -> list[QuoteSummary]:
    """Return every quote, the newest first (REQ-630)."""
    return [
        QuoteSummary(quote, today)
        for quote in Quote.objects.select_related(
            "aircraft", "customer", "enquiry", "work_order"
        ).prefetch_related("lines", "work_order__packages")
    ]
