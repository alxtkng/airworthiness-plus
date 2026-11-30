"""What can be done with enquiries and the commercial settings. Views check the role first.

Nothing here is required by the regulation. The reply within a number of
working days is the organisation's own setting (decision 6), worked out by
``airworthiness_rules.commercial``.
"""

from dataclasses import dataclass
from datetime import date

from django.db import transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial.models import (
    RATE,
    REPLY_DAYS,
    TERMS_DAYS,
    VALID_DAYS,
    Enquiry,
    Outcome,
    Settings,
    Source,
)
from airworthiness_plus.contracts.models import Contract
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.staffing.roster_models import BankHoliday
from airworthiness_rules import commercial as rules
from airworthiness_rules import money

CLOSED_SHOWN_DAYS = 90
"""Ours, from the Enquiries board's heading: closed enquiries shown for the last 90 days."""


class RefusedError(ValueError):
    """What was asked for does not agree with the records."""


def settings_for(organisation: Organisation) -> Settings:
    """Return what the organisation has set, or the canvas defaults if it has set nothing."""
    return Settings.objects.filter(organisation=organisation).first() or Settings(
        organisation=organisation
    )


def _within(value: int, bounds: tuple[int, int], message: str) -> None:
    if not bounds[0] <= value <= bounds[1]:
        raise RefusedError(message)


@transaction.atomic
def change_settings(
    organisation: Organisation,
    *,
    reply_working_days: int,
    quote_valid_days: int,
    payment_terms_days: int,
    value_added_tax_rate: int,
    invoice_on_release: bool,
) -> Settings:
    """Set what the organisation keeps for its enquiries, quotes and invoices (REQ-620).

    A change applies to what is recorded after it. A reply day, a validity
    or a due day already worked out is kept.
    """
    _within(reply_working_days, REPLY_DAYS, "Reply Within 1 to 20 Working Days")
    _within(quote_valid_days, VALID_DAYS, "Quotes Are Valid for 1 to 365 Days")
    _within(payment_terms_days, TERMS_DAYS, "Payment Terms Are 0 to 365 Days")
    _within(value_added_tax_rate, RATE, "The Value Added Tax Rate Is 0% to 100%")
    Organisation.objects.select_for_update().only("id").get(pk=organisation.pk)
    found, _ = Settings.objects.update_or_create(
        organisation=organisation,
        defaults={
            "reply_working_days": reply_working_days,
            "quote_valid_days": quote_valid_days,
            "payment_terms_days": payment_terms_days,
            "value_added_tax_rate": value_added_tax_rate,
            "invoice_on_release": invoice_on_release,
        },
    )
    return found


def holidays(start: date, days: int = 400) -> frozenset[date]:
    """Return the bank holidays the organisation has recorded from ``start`` (Staffing)."""
    return frozenset(
        BankHoliday.objects.filter(on__gt=start, on__lte=rules.add_days(start, days)).values_list(
            "on", flat=True
        )
    )


def reply_by(organisation: Organisation, received_on: date) -> date:
    """Return the day a reply to an enquiry received on ``received_on`` is due (REQ-621)."""
    count = settings_for(organisation).reply_working_days
    return rules.add_working_days(received_on, count, holidays(received_on))


def _next_number(model: type[Enquiry], organisation: Organisation, year: int) -> int:
    last = (
        model.objects.filter(organisation=organisation, year=year)
        .order_by("-number")
        .values_list("number", flat=True)
        .first()
    )
    return (last or 0) + 1


def _numbered(
    model: type[Enquiry], organisation: Organisation, year: int, number: int | None
) -> int:
    """Return the next number of the year, or ``number`` if it is above every one used.

    A number is never used twice and never goes back, so a reference once
    given is never given again (REQ-622). The organisation's row is taken
    first, so two at once wait for each other.
    """
    following = _next_number(model, organisation, year)
    if number is None:
        return following
    if number < following:
        raise RefusedError("A Number Already Used, or Before One Used, Is Not Given Again")
    return number


@transaction.atomic
def record_enquiry(
    organisation: Organisation,
    *,
    asked_for: str,
    received_on: date,
    source: Source | str,
    customer: Customer | None = None,
    name: str = "",
    aircraft: Aircraft | None = None,
    registration: str = "",
    detail: str = "",
    number: int | None = None,
) -> Enquiry:
    """Record a request for work and the day a reply is due (REQ-622).

    From a customer of the organisation, or from someone named who is not
    yet a customer. An aircraft of the records is given as such; another is
    given by its registration.
    """
    asked_for, name, registration, detail = (
        asked_for.strip(),
        name.strip(),
        registration.strip(),
        detail.strip(),
    )
    if not asked_for:
        raise RefusedError("An Enquiry Says What Is Asked For")
    if source not in Source.values:
        raise RefusedError("An Enquiry Says How It Reached the Organisation")
    if received_on > aircraft_services.today():
        raise RefusedError("An Enquiry Is Not Received After Today")
    if customer is None and not name:
        raise RefusedError("An Enquiry Names Who It Is From")
    if customer is not None and name:
        raise RefusedError("Name Who It Is From Only If They Are Not Yet a Customer")
    if aircraft is not None and registration:
        raise RefusedError("Give the Registration Only for an Aircraft Not in the Records")
    if customer is not None and customer.organisation_id != organisation.pk:
        raise RefusedError("Choose a Customer of This Organisation")
    if aircraft is not None:
        if aircraft.organisation_id != organisation.pk:
            raise RefusedError("Choose an Aircraft of This Organisation")
        if customer is not None and aircraft.customer_id != customer.pk:
            raise RefusedError("This Aircraft Is Owned by Another Customer")
    Organisation.objects.select_for_update().only("id").get(pk=organisation.pk)
    year = received_on.year
    enquiry = Enquiry.objects.create(
        organisation=organisation,
        year=year,
        number=_numbered(Enquiry, organisation, year, number),
        customer=customer,
        name=name,
        aircraft=aircraft,
        registration=registration,
        asked_for=asked_for,
        detail=detail,
        received_on=received_on,
        source=source,
        reply_by=reply_by(organisation, received_on),
    )
    # The customer's name and the aircraft's registration are written by the database.
    enquiry.refresh_from_db()
    return enquiry


@transaction.atomic
def record_reply(enquiry: Enquiry, replied_on: date) -> Enquiry:
    """Record the day the enquiry was answered (REQ-623). Recorded once."""
    enquiry = Enquiry.objects.select_for_update().get(pk=enquiry.pk)
    if enquiry.replied_on is not None:
        raise RefusedError("The Reply to This Enquiry Is Already Recorded")
    if replied_on < enquiry.received_on:
        raise RefusedError("An Enquiry Is Not Answered Before It Was Received")
    if replied_on > aircraft_services.today():
        raise RefusedError("An Enquiry Is Not Answered After Today")
    enquiry.replied_on = replied_on
    enquiry.save(update_fields=["replied_on"])
    return enquiry


def has_accepted_quote(enquiry: Enquiry) -> bool:
    """Return whether a quote written for the enquiry has been accepted.

    Quotes are built after enquiries; until there are any, none is.
    """
    accepted = getattr(enquiry, "quotes", None)
    return accepted is not None and accepted.filter(accepted_on__isnull=False).exists()


@transaction.atomic
def close_enquiry(
    enquiry: Enquiry,
    *,
    outcome: Outcome | str,
    closed_on: date,
    reason: str = "",
    contract: Contract | None = None,
) -> Enquiry:
    """Record what became of an enquiry (REQ-624). Recorded once.

    Declined says why. Contract Signed names the contract. Accepted is for an
    enquiry whose quote the customer accepted. Closing it also records the
    reply, on the same day, if none was recorded before.
    """
    enquiry = Enquiry.objects.select_for_update().get(pk=enquiry.pk)
    reason = reason.strip()
    if enquiry.closed_on is not None:
        raise RefusedError("This Enquiry Is Already Closed")
    if outcome not in Outcome.values:
        raise RefusedError("A Closed Enquiry Says What Became of It")
    if closed_on < enquiry.received_on:
        raise RefusedError("An Enquiry Is Not Closed Before It Was Received")
    if closed_on > aircraft_services.today():
        raise RefusedError("An Enquiry Is Not Closed After Today")
    if outcome == Outcome.DECLINED and not reason:
        raise RefusedError("A Declined Enquiry Says Why")
    if outcome != Outcome.DECLINED and reason:
        raise RefusedError("A Reason Is Given Only When an Enquiry Is Declined")
    if outcome == Outcome.CONTRACT_SIGNED:
        if contract is None:
            raise RefusedError("Name the Contract That Was Signed")
        if enquiry.aircraft_id is not None and contract.aircraft_id != enquiry.aircraft_id:
            raise RefusedError("The Contract Is for Another Aircraft")
    elif contract is not None:
        raise RefusedError("A Contract Is Named Only When One Was Signed")
    if outcome == Outcome.ACCEPTED and not has_accepted_quote(enquiry):
        raise RefusedError("An Enquiry Is Accepted Through a Quote the Customer Accepted")
    enquiry.closed_on, enquiry.outcome = closed_on, outcome
    enquiry.reason, enquiry.contract = reason, contract
    fields = ["closed_on", "outcome", "reason", "contract"]
    if enquiry.replied_on is None:
        enquiry.replied_on = closed_on
        fields.append("replied_on")
    enquiry.save(update_fields=fields)
    return enquiry


@dataclass(frozen=True)
class EnquiryLine:
    """One enquiry and what is shown of it."""

    enquiry: Enquiry
    today: date

    @property
    def status(self) -> str:
        """Return what the enquiry is waiting on, as the Enquiries board writes it.

        To Answer until a reply is recorded, Overdue once the day for the
        reply has passed without one; then Quoted, or Accepted once a quote
        for it is accepted.
        """
        enquiry = self.enquiry
        if enquiry.closed_on is not None:
            return str(enquiry.outcome)
        quotes = list(getattr(enquiry, "quotes", Enquiry.objects.none()).all())
        if any(getattr(quote, "accepted_on", None) for quote in quotes):
            return "Accepted"
        if quotes:
            return "Quoted"
        if enquiry.replied_on is not None:
            return "Answered"
        return "Overdue" if self.today > enquiry.reply_by else "To Answer"

    @property
    def reply_note(self) -> str:
        """Return when the reply is due, or when it was given."""
        enquiry = self.enquiry
        if enquiry.replied_on is not None:
            return f"Replied {_long(enquiry.replied_on)}"
        return f"Reply by {_long(enquiry.reply_by)}"

    @property
    def outcome_text(self) -> str:
        """Return what became of a closed enquiry, as the board writes it."""
        enquiry = self.enquiry
        if enquiry.outcome == Outcome.CONTRACT_SIGNED and enquiry.contract is not None:
            return f"Contract Signed {_long(enquiry.contract.signed_on)}"
        if enquiry.outcome == Outcome.ACCEPTED:
            accepted = [
                quote.reference
                for quote in getattr(enquiry, "quotes", Enquiry.objects.none()).all()
                if getattr(quote, "accepted_on", None)
            ]
            return ", ".join(["Accepted", *accepted])
        return str(enquiry.outcome)

    @property
    def not_yet_a_customer(self) -> bool:
        return self.enquiry.customer_id is None


def _long(day: date) -> str:
    from airworthiness_plus.interface.formatting import long_date

    return long_date(day)


def open_enquiries(today: date) -> list[EnquiryLine]:
    """Return every enquiry not yet closed, the newest first (REQ-625)."""
    return [
        EnquiryLine(enquiry, today)
        for enquiry in Enquiry.objects.filter(closed_on__isnull=True).select_related(
            "customer", "aircraft"
        )
    ]


def closed_enquiries(today: date, *, every: bool = False) -> list[EnquiryLine]:
    """Return the enquiries closed in the last 90 days, or every one closed (REQ-625)."""
    found = Enquiry.objects.filter(closed_on__isnull=False).select_related(
        "customer", "aircraft", "contract"
    )
    if not every:
        found = found.filter(closed_on__gt=rules.add_days(today, -CLOSED_SHOWN_DAYS))
    return [EnquiryLine(enquiry, today) for enquiry in found]


def rate_text(settings: Settings) -> str:
    """Return the organisation's Value Added Tax rate as 20%."""
    return money.rate(settings.value_added_tax_rate)
