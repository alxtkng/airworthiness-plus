"""Pages for enquiries, quotes and the commercial settings (REQ-620 to REQ-631).

Every view names the action it takes, and the role matrix is checked on
the server before it runs (REQ-006). A record of another organisation is
not found, because the database does not show it (REQ-003). A link or a
form is shown only to a role that may use it; the check on the server
stays the control.
"""

import uuid

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.commercial import quotes, services
from airworthiness_plus.commercial.forms import (
    AcceptQuoteForm,
    CloseEnquiryForm,
    DeclineQuoteForm,
    EnquiryForm,
    QuoteForm,
    ReplyForm,
    SettingsForm,
)
from airworthiness_plus.commercial.models import Enquiry, Quote
from airworthiness_plus.contracts import services as contract_services
from airworthiness_plus.interface.forms import Form


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


def _form_page(request: HttpRequest, form: Form, title: str, button: str) -> HttpResponse:
    return render(request, "commercial/form.html", {"form": form, "title": title, "button": button})


# Settings


def _settings_values(request: HttpRequest) -> dict[str, object]:
    found = services.settings_for(_user(request).organisation)
    return {
        "reply_working_days": found.reply_working_days,
        "quote_valid_days": found.quote_valid_days,
        "payment_terms_days": found.payment_terms_days,
        "value_added_tax_rate": found.value_added_tax_rate,
        "invoice_on_release": found.invoice_on_release,
    }


@never_cache
@requires(Action.VIEW_RECORDS)
def commercial_settings(request: HttpRequest) -> HttpResponse:
    """What the organisation keeps for its enquiries, quotes and invoices (REQ-620)."""
    found = services.settings_for(_user(request).organisation)
    return render(
        request,
        "commercial/settings.html",
        {
            "settings": found,
            "rate": services.rate_text(found),
            "may_change": _user(request).may(Action.CHANGE_ORGANISATION_RECORD),
        },
    )


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_http_methods(["GET", "POST"])
def change_commercial_settings(request: HttpRequest) -> HttpResponse:
    """Set the reply, validity, payment terms, tax rate and invoicing on release (REQ-620)."""
    form = SettingsForm(request.POST or None, initial=_settings_values(request))
    if request.method == "POST" and form.is_valid():
        try:
            services.change_settings(_user(request).organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("commercial_settings")
    return _form_page(request, form, "Commercial Settings", "Save Commercial Settings")


# Enquiries


@never_cache
@requires(Action.VIEW_RECORDS)
def enquiries_page(request: HttpRequest) -> HttpResponse:
    """Open enquiries, and those closed in the last 90 days (REQ-625)."""
    user = _user(request)
    today = aircraft_services.today()
    every = request.GET.get("closed") == "all"
    return render(
        request,
        "commercial/enquiries.html",
        {
            "open": services.open_enquiries(today),
            "closed": services.closed_enquiries(today, every=every),
            "every": every,
            "settings": services.settings_for(user.organisation),
            "may_record": user.may(Action.RECORD_ENQUIRY),
        },
    )


@never_cache
@requires(Action.RECORD_ENQUIRY)
@require_http_methods(["GET", "POST"])
def record_enquiry(request: HttpRequest) -> HttpResponse:
    """Record a request for work (REQ-622)."""
    form = EnquiryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            enquiry = services.record_enquiry(_user(request).organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("enquiry", enquiry_id=enquiry.id)
    return _form_page(request, form, "Record an Enquiry", "Record Enquiry")


def _enquiry_page(
    request: HttpRequest,
    enquiry: Enquiry,
    reply_form: ReplyForm | None = None,
    close_form: CloseEnquiryForm | None = None,
) -> HttpResponse:
    may = _user(request).may(Action.RECORD_ENQUIRY)
    return render(
        request,
        "commercial/enquiry.html",
        {
            "line": services.EnquiryLine(enquiry, aircraft_services.today()),
            "enquiry": enquiry,
            "may_record": may,
            "may_quote": _user(request).may(Action.RECORD_QUOTE),
            "quotes": [
                quotes.QuoteSummary(quote, aircraft_services.today())
                for quote in enquiry.quotes.all()
            ],
            "reply_form": reply_form or ReplyForm(),
            "close_form": close_form or CloseEnquiryForm(aircraft=enquiry.aircraft),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def enquiry_page(request: HttpRequest, enquiry_id: uuid.UUID) -> HttpResponse:
    """One enquiry: what was asked, the reply and what became of it (REQ-625)."""
    return _enquiry_page(request, get_object_or_404(Enquiry, pk=enquiry_id))


@never_cache
@requires(Action.RECORD_ENQUIRY)
@require_POST
def reply_enquiry(request: HttpRequest, enquiry_id: uuid.UUID) -> HttpResponse:
    """Record the day an enquiry was answered (REQ-623)."""
    enquiry = get_object_or_404(Enquiry, pk=enquiry_id)
    form = ReplyForm(request.POST)
    if form.is_valid():
        try:
            services.record_reply(enquiry, form.cleaned_data["replied_on"])
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("enquiry", enquiry_id=enquiry.id)
    enquiry.refresh_from_db()
    return _enquiry_page(request, enquiry, reply_form=form)


@never_cache
@requires(Action.RECORD_ENQUIRY)
@require_POST
def close_enquiry(request: HttpRequest, enquiry_id: uuid.UUID) -> HttpResponse:
    """Record what became of an enquiry (REQ-624)."""
    enquiry = get_object_or_404(Enquiry, pk=enquiry_id)
    form = CloseEnquiryForm(request.POST, aircraft=enquiry.aircraft)
    if form.is_valid():
        try:
            services.close_enquiry(enquiry, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("enquiry", enquiry_id=enquiry.id)
    enquiry.refresh_from_db()
    return _enquiry_page(request, enquiry, close_form=form)


# Quotes


@never_cache
@requires(Action.VIEW_RECORDS)
def quotes_page(request: HttpRequest) -> HttpResponse:
    """Every quote, the newest first (REQ-630)."""
    user = _user(request)
    return render(
        request,
        "commercial/quotes.html",
        {
            "lines": quotes.quote_lines(aircraft_services.today()),
            "settings": services.settings_for(user.organisation),
            "may_quote": user.may(Action.RECORD_QUOTE),
        },
    )


@never_cache
@requires(Action.RECORD_QUOTE)
@require_http_methods(["GET", "POST"])
def write_quote(request: HttpRequest) -> HttpResponse:
    """Write a priced quote (REQ-627)."""
    initial = {}
    chosen = _uuid(request.GET.get("enquiry"))
    enquiry = Enquiry.objects.filter(pk=chosen).first() if chosen else None
    if enquiry is not None:
        initial = {"enquiry": enquiry, "aircraft": enquiry.aircraft, "work": enquiry.asked_for}
    form = QuoteForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        values = form.values()
        aircraft = values.pop("aircraft")
        try:
            quote = quotes.write_quote(aircraft, **values)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("quote", quote_id=quote.id)
    return _form_page(request, form, "Write a Quote", "Record Quote")


def _uuid(value: str | None) -> uuid.UUID | None:
    try:
        return uuid.UUID(value or "")
    except ValueError:
        return None


def _quote_page(
    request: HttpRequest,
    quote: Quote,
    accept_form: AcceptQuoteForm | None = None,
    decline_form: DeclineQuoteForm | None = None,
) -> HttpResponse:
    return render(
        request,
        "commercial/quote.html",
        {
            "line": quotes.QuoteSummary(quote, aircraft_services.today()),
            "quote": quote,
            "settings": services.settings_for(_user(request).organisation),
            "may_quote": _user(request).may(Action.RECORD_QUOTE),
            "accept_form": accept_form or AcceptQuoteForm(aircraft=quote.aircraft),
            "decline_form": decline_form or DeclineQuoteForm(),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def quote_page(request: HttpRequest, quote_id: uuid.UUID) -> HttpResponse:
    """One quote: its lines, its total and what it led to (REQ-630)."""
    return _quote_page(request, get_object_or_404(Quote, pk=quote_id))


@never_cache
@requires(Action.RECORD_QUOTE)
@require_POST
def accept_quote(request: HttpRequest, quote_id: uuid.UUID) -> HttpResponse:
    """Record that the customer accepted a quote, making its work order (REQ-629)."""
    quote = get_object_or_404(Quote, pk=quote_id)
    form = AcceptQuoteForm(request.POST, aircraft=quote.aircraft)
    if form.is_valid():
        try:
            quotes.accept_quote(quote, **form.cleaned_data)
        except (services.RefusedError, contract_services.RefusedError) as error:
            form.add_error(None, str(error))
        else:
            return redirect("quote", quote_id=quote.id)
    quote.refresh_from_db()
    return _quote_page(request, quote, accept_form=form)


@never_cache
@requires(Action.RECORD_QUOTE)
@require_POST
def decline_quote(request: HttpRequest, quote_id: uuid.UUID) -> HttpResponse:
    """Record that the customer declined a quote (REQ-628)."""
    quote = get_object_or_404(Quote, pk=quote_id)
    form = DeclineQuoteForm(request.POST)
    if form.is_valid():
        try:
            quotes.decline_quote(quote, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("quote", quote_id=quote.id)
    quote.refresh_from_db()
    return _quote_page(request, quote, decline_form=form)
