"""Invoice pages, scanned by the normal permissions and field inventories."""

from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.permissions import signed_in_user as _user
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.commercial import invoices
from airworthiness_plus.commercial.forms import CorrectionForm, InvoiceForm, ReceiptForm
from airworthiness_plus.commercial.models import Invoice, InvoicedRelease, Payment
from airworthiness_plus.commercial.services import RefusedError
from airworthiness_plus.commercial.views import _form_page
from airworthiness_plus.releases.models import Release
from airworthiness_rules import money


@never_cache
@requires(Action.VIEW_RECORDS)
def invoice_register(request: HttpRequest) -> HttpResponse:
    today = aircraft_services.today()
    rows = [invoices.summary(one, today) for one in invoices.register()]
    unpaid, overdue = invoices.outstanding(
        (row.amounts.balance, row.status == "Overdue") for row in rows
    )
    unbilled = Release.objects.exclude(
        pk__in=InvoicedRelease.objects.filter(invoice__voided_on__isnull=True).values("release_id")
    )
    return render(
        request,
        "commercial/invoices.html",
        {
            "rows": rows,
            "unpaid": unpaid,
            "overdue": overdue,
            "unbilled": unbilled,
            "may_record": _user(request).may(Action.RECORD_INVOICE),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def invoice_page(request: HttpRequest, invoice_id: UUID) -> HttpResponse:
    invoice = get_object_or_404(invoices.register(), pk=invoice_id)
    return render(
        request,
        "commercial/invoice.html",
        {
            "invoice": invoice,
            "row": invoices.summary(invoice, aircraft_services.today()),
            "rate": money.rate(invoice.value_added_tax_rate),
            "may_record": _user(request).may(Action.RECORD_INVOICE),
        },
    )


@never_cache
@requires(Action.RECORD_INVOICE)
@require_http_methods(["GET", "POST"])
def raise_invoice(request: HttpRequest) -> HttpResponse:
    """Raise an invoice with its source and priced lines (REQ-632)."""
    initial = {"raised_on": aircraft_services.today()}
    form = InvoiceForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            invoice = invoices.raise_invoice(_user(request).organisation, **form.values())
        except RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("invoice", invoice_id=invoice.pk)
    return _form_page(request, form, "Raise an Invoice", "Raise Invoice")


@never_cache
@requires(Action.RECORD_INVOICE)
@require_http_methods(["GET", "POST"])
def record_payment(request: HttpRequest, invoice_id: UUID) -> HttpResponse:
    """Record receipt of a payment against an invoice (REQ-634)."""
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    form = ReceiptForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            invoices.record_payment(invoice, **form.cleaned_data)
        except RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("invoice", invoice_id=invoice_id)
    return _form_page(request, form, f"Record Payment for {invoice.reference}", "Record Payment")


@never_cache
@requires(Action.RECORD_INVOICE)
@require_http_methods(["GET", "POST"])
def void_invoice(request: HttpRequest, invoice_id: UUID) -> HttpResponse:
    """Record why an invoice is void (REQ-636)."""
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    form = CorrectionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            invoices.void_invoice(invoice, **form.cleaned_data)
        except RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("invoice", invoice_id=invoice_id)
    return _form_page(request, form, f"Make {invoice.reference} Void", "Make Invoice Void")


@never_cache
@requires(Action.RECORD_INVOICE)
@require_http_methods(["GET", "POST"])
def withdraw_payment(request: HttpRequest, invoice_id: UUID, payment_id: UUID) -> HttpResponse:
    """Record why a payment was entered in error (REQ-636)."""
    payment = get_object_or_404(Payment, pk=payment_id, invoice_id=invoice_id)
    form = CorrectionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            invoices.withdraw_payment(payment, **form.cleaned_data)
        except RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("invoice", invoice_id=invoice_id)
    return _form_page(
        request, form, f"Withdraw Payment for {payment.invoice.reference}", "Withdraw Payment"
    )
