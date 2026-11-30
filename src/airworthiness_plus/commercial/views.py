"""Pages for enquiries and the commercial settings (REQ-620 to REQ-626).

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
from airworthiness_plus.commercial import services
from airworthiness_plus.commercial.forms import (
    CloseEnquiryForm,
    EnquiryForm,
    ReplyForm,
    SettingsForm,
)
from airworthiness_plus.commercial.models import Enquiry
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
