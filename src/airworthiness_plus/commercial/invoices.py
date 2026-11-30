"""Invoice and receipt records for commercial decisions 6 and 7."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from django.db import connection, transaction
from django.db.models import Q, QuerySet

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial.models import (
    Invoice,
    InvoicedRelease,
    InvoiceKind,
    InvoiceLine,
    Method,
    Payment,
    Quote,
)
from airworthiness_plus.commercial.quotes import MOST_LINES, Line
from airworthiness_plus.commercial.services import RefusedError, numbered, settings_for
from airworthiness_plus.contracts.models import Contract
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.history.session import working_for
from airworthiness_plus.history.sql import USER_SETTING
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.releases.models import Release
from airworthiness_rules import commercial as rules
from airworthiness_rules import money


@dataclass(frozen=True)
class Amounts:
    net: int
    tax: int
    gross: int
    paid: int
    balance: int


def amounts(
    lines: Iterable[int], rate: int, receipts: Iterable[int], *, void: bool = False
) -> Amounts:
    net = money.total(lines)
    tax = money.value_added_tax(net, rate)
    gross = net + tax
    paid = money.total(receipts)
    return Amounts(net, tax, gross, paid, 0 if void else gross - paid)


@dataclass(frozen=True)
class Summary:
    invoice: Invoice
    amounts: Amounts
    status: str


def summary(invoice: Invoice, today: date) -> Summary:
    void = invoice.voided_on is not None
    result = amounts(
        (line.amount for line in invoice.lines.all()),
        invoice.value_added_tax_rate,
        (p.amount for p in invoice.payments.all() if p.withdrawn_on is None),
        void=void,
    )
    status, _ = rules.invoice_state(result.gross, result.paid, invoice.due_on, today, void=void)
    return Summary(invoice, result, status)


def outstanding(entries: Iterable[tuple[int, bool]]) -> tuple[int, int]:
    """Sum every outstanding balance, including late balances, and show the overdue part."""
    unpaid = overdue = 0
    for balance, late in entries:
        unpaid += balance
        if late:
            overdue += balance
    return unpaid, overdue


def register() -> QuerySet[Invoice]:
    return Invoice.objects.filter(sealed=True).prefetch_related("lines", "payments")


@transaction.atomic
def raise_invoice(
    organisation: Organisation,
    *,
    kind: str,
    work: str,
    raised_on: date,
    lines: list[Line],
    contract: Contract | None = None,
    release: Release | None = None,
    customer: Customer | None = None,
    other_aircraft: Aircraft | None = None,
    quote: Quote | None = None,
    additional_releases: tuple[Release, ...] = (),
    submission: UUID | None = None,
    number: int | None = None,
) -> Invoice:
    """Take the next number once, snapshot the terms and seal the invoice with all its lines."""
    Organisation.objects.select_for_update().only("id").get(pk=organisation.pk)
    if submission is not None:
        previous = Invoice.objects.filter(organisation=organisation, submission=submission).first()
        if previous is not None:
            previous_lines = [
                Line(row.description, row.amount, row.basis, row.quantity)
                for row in previous.lines.all()
            ]
            requested_lines = [
                Line(row.description.strip(), row.amount, row.basis, row.quantity) for row in lines
            ]
            same_source = (
                previous.contract == contract
                and previous.quote == quote
                and {r.release_id for r in previous.releases.all()}
                == {r.pk for r in (release, *additional_releases) if r is not None}
            )
            if kind == InvoiceKind.OTHER_WORK:
                same_source = (
                    same_source
                    and previous.customer == customer
                    and previous.aircraft == other_aircraft
                )
            if not same_source or (
                previous.kind,
                previous.work,
                previous.raised_on,
                previous_lines,
            ) != (kind, work.strip(), raised_on, requested_lines):
                raise RefusedError("This Submission Reference Was Used for Another Invoice")
            return previous
    if not work.strip() or raised_on > aircraft_services.today():
        raise RefusedError("Give the Work and an Invoice Date on or Before Today")
    if not 1 <= len(lines) <= MOST_LINES or any(
        not line.description.strip()
        or type(line.amount) is not int
        or not 0 <= line.amount <= money.MOST_PENCE
        for line in lines
    ):
        raise RefusedError("Give One to Six Priced Lines in Whole Pence")
    aircraft = None
    if (
        kind == InvoiceKind.CONTRACT_FEE
        and contract is not None
        and release is None
        and customer is None
    ):
        if (
            contract.organisation_id != organisation.pk
            or raised_on < contract.signed_on
            or (contract.ended_on is not None and raised_on > contract.ended_on)
        ):
            raise RefusedError("Choose a Contract in Force on the Invoice Date")
        aircraft, customer = contract.aircraft, contract.customer
    elif (
        kind == InvoiceKind.RELEASED_WORK
        and release is not None
        and contract is None
        and customer is None
    ):
        if release.organisation_id != organisation.pk or release.issued_on > raised_on:
            raise RefusedError("Choose a Certificate Issued by the Invoice Date")
        if InvoicedRelease.objects.filter(
            release=release, invoice__voided_on__isnull=True
        ).exists():
            raise RefusedError("This Release Already Has an Invoice")
        aircraft = release.work.aircraft
        customer = quote.customer if quote is not None else aircraft.customer
    elif kind != InvoiceKind.OTHER_WORK or contract is not None or release is not None:
        raise RefusedError("Choose the Source for This Kind of Invoice")
    if other_aircraft is not None:
        if (
            kind != InvoiceKind.OTHER_WORK
            or customer is None
            or other_aircraft.customer_id != customer.pk
            or other_aircraft.organisation_id != organisation.pk
        ):
            raise RefusedError("Choose an Aircraft of the Customer for Other Work")
        aircraft = other_aircraft
    if customer is None or customer.organisation_id != organisation.pk:
        raise RefusedError("Choose a Customer of This Organisation")
    if additional_releases and (
        release is None
        or any(
            other.organisation_id != organisation.pk
            or other.work.aircraft != aircraft
            or other.issued_on > raised_on
            for other in additional_releases
        )
    ):
        raise RefusedError("Choose Certificates for the Same Aircraft by the Invoice Date")
    if quote is not None and (
        release is None
        or quote.customer_id != customer.pk
        or quote.aircraft != aircraft
        or quote.accepted_on is None
        or quote.accepted_on > raised_on
        or not Quote.objects.filter(pk=quote.pk)
        .filter(Q(work_order__work_done=release.work) | Q(work_order__packages__release=release))
        .exists()
        or quote.invoices.filter(voided_on__isnull=True).exists()
    ):
        raise RefusedError("Choose an Accepted Quote for This Released Work")
    settings = settings_for(organisation)
    next_number = numbered(Invoice, organisation, raised_on.year, number)
    if next_number > 9999:
        raise RefusedError("The Invoice Numbers for This Year Have Been Used")
    invoice = Invoice.objects.create(
        submission=submission,
        organisation=organisation,
        year=raised_on.year,
        number=next_number,
        customer=customer,
        aircraft=aircraft,
        kind=kind,
        work=work.strip(),
        contract=contract,
        quote=quote,
        raised_on=raised_on,
        due_on=rules.add_days(raised_on, settings.payment_terms_days),
        value_added_tax_rate=settings.value_added_tax_rate,
    )
    for position, line in enumerate(lines, start=1):
        InvoiceLine.objects.create(
            organisation=organisation,
            invoice=invoice,
            position=position,
            description=line.description.strip(),
            amount=line.amount,
            basis=line.basis,
            quantity=line.quantity,
        )
    if release is not None:
        for certificate in (release, *additional_releases):
            InvoicedRelease.objects.create(
                organisation=organisation, invoice=invoice, release=certificate
            )
    invoice.sealed = True
    invoice.save(update_fields=["sealed"])
    invoice.refresh_from_db()
    return invoice


def after_release(release: Release) -> None:
    """Price work after the technical transaction commits, retaining its actor and scope."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting(%s, true)", [USER_SETTING])
        actor = cursor.fetchone()[0]
    if not actor:
        return
    organisation_id = release.organisation_id
    release_id = release.pk

    def invoice_committed_work() -> None:
        with working_for(organisation_id, UUID(actor)):
            bill_released_work(Release.objects.get(pk=release_id))

    transaction.on_commit(invoice_committed_work, robust=True)


@transaction.atomic
def bill_released_work(release: Release) -> Invoice | None:
    """Raise the accepted price once all packages of the named order have releases."""
    organisation = Organisation.objects.select_for_update().get(pk=release.organisation_id)
    if release.incomplete or not settings_for(organisation).invoice_on_release:
        return None
    matches = list(
        Quote.objects.filter(
            Q(work_order__work_done=release.work) | Q(work_order__packages__release=release),
            accepted_on__isnull=False,
        ).distinct()[:2]
    )
    if len(matches) != 1:
        return None
    quote = matches[0]
    if not quote.work_order or not quote.customer_id or quote.invoices.exists():
        return None
    packages = quote.work_order.packages.select_related("release").all()
    certificates = {release.pk: release}
    for package in packages:
        if package.release is None or package.release.incomplete:
            return None
        certificates[package.release.pk] = package.release
    if InvoicedRelease.objects.filter(
        release_id__in=certificates, invoice__voided_on__isnull=True
    ).exists():
        return None
    raised = max(item.issued_on for item in certificates.values())
    if quote.accepted_on is None or raised < quote.accepted_on:
        return None
    return raise_invoice(
        organisation,
        kind=InvoiceKind.RELEASED_WORK,
        work=quote.work,
        raised_on=raised,
        release=release,
        additional_releases=tuple(r for r in certificates.values() if r.pk != release.pk),
        quote=quote,
        lines=[
            Line(line.description, line.amount, line.basis, line.quantity)
            for line in quote.lines.all()
        ],
    )


@transaction.atomic
def record_payment(
    invoice: Invoice,
    *,
    received_on: date,
    amount: int,
    method: str,
    reference: str = "",
    submission: UUID | None = None,
) -> Payment:
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if submission is not None:
        previous = Payment.objects.filter(invoice=invoice, submission=submission).first()
        if previous is not None:
            if (previous.received_on, previous.amount, previous.method, previous.reference) != (
                received_on,
                amount,
                method,
                reference.strip(),
            ):
                raise RefusedError("This Submission Reference Was Used for Another Payment")
            return previous
    if (
        invoice.voided_on
        or not invoice.sealed
        or not invoice.raised_on <= received_on <= aircraft_services.today()
    ):
        raise RefusedError("Record a Payment on an Issued Invoice From Its Date Through Today")
    if (
        type(amount) is not int
        or not 0 < amount <= min(money.MOST_PENCE, summary(invoice, received_on).amounts.balance)
        or method not in Method.values
    ):
        raise RefusedError("Give a Payment Method and an Amount Within the Balance")
    return Payment.objects.create(
        submission=submission,
        organisation_id=invoice.organisation_id,
        invoice=invoice,
        received_on=received_on,
        amount=amount,
        method=method,
        reference=reference.strip(),
    )


@transaction.atomic
def withdraw_payment(payment: Payment, *, on: date, reason: str) -> Payment:
    Invoice.objects.select_for_update().get(pk=payment.invoice_id)
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if (
        payment.withdrawn_on
        or not payment.received_on <= on <= aircraft_services.today()
        or not reason.strip()
    ):
        raise RefusedError("Give a Withdrawal Reason and a Date From Receipt Through Today")
    payment.withdrawn_on, payment.withdrawal_reason = on, reason.strip()
    payment.save(update_fields=["withdrawn_on", "withdrawal_reason"])
    return payment


@transaction.atomic
def void_invoice(invoice: Invoice, *, on: date, reason: str) -> Invoice:
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if (
        invoice.voided_on
        or not invoice.raised_on <= on <= aircraft_services.today()
        or not reason.strip()
    ):
        raise RefusedError("Give a Reason and a Date From Issue Through Today")
    if invoice.payments.filter(Q(withdrawn_on__isnull=True) | Q(withdrawn_on__gt=on)).exists():
        raise RefusedError("Withdraw the Recorded Payments Before Making This Invoice Void")
    invoice.voided_on, invoice.void_reason = on, reason.strip()
    invoice.save(update_fields=["voided_on", "void_reason"])
    return invoice
