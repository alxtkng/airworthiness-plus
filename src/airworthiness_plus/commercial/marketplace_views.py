"""Marketplace directory pages and outgoing enquiries."""

from urllib.parse import quote, urlencode
from uuid import UUID

from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.permissions import signed_in_user as _user
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial import directory, marketplace
from airworthiness_plus.commercial.forms import OutgoingForm, SentForm
from airworthiness_plus.commercial.models import DirectoryEnquiry
from airworthiness_plus.commercial.services import RefusedError
from airworthiness_plus.commercial.views import _form_page, _uuid
from airworthiness_plus.logistics.services import maintenance_approvals


@never_cache
@requires(Action.VIEW_RECORDS)
def marketplace_page(request: HttpRequest) -> HttpResponse:
    marketplace.local_only(request)
    data = directory.catalogue()
    text = request.GET.get("q", "").strip()[:160]
    selected = request.GET.get("aircraft", "")
    fleet = Aircraft.objects.all()
    identifier = _uuid(selected)
    aircraft = fleet.filter(pk=identifier).first() if identifier is not None else None
    kind = request.GET.get("approval", "")
    rating = request.GET.get("rating", "")
    found = []
    kinds: set[str] = set()
    ratings: set[str] = set()
    for entity in data["entities"]:
        kinds.update(a["kind"] for a in entity["approvals"])
        ratings.update(tag for a in entity["approvals"] for tag in a["ratings"])
        approvals = (
            directory.matching_approvals(
                entity, aircraft.type_rating, aircraft.manufacturer, aircraft.designation
            )
            if aircraft
            else entity["approvals"]
        )
        for approval in approvals:
            if (kind and kind != approval["kind"]) or (
                rating and rating not in approval["ratings"]
            ):
                continue
            searchable = " ".join(
                [entity["name"], entity["company"], approval["reference"], *approval["scopes"]]
            )
            if text.casefold() in searchable.casefold() and (not selected or aircraft):
                found.append(entity)
                break
    pages = Paginator(found, 30).get_page(request.GET.get("page"))
    filters = urlencode({"q": text, "approval": kind, "rating": rating, "aircraft": selected})
    return render(
        request,
        "commercial/marketplace.html",
        {
            "source_date": data["date"],
            "page": pages,
            "filters": filters,
            "fleet": fleet,
            "aircraft": aircraft,
            "q": text,
            "kind": kind,
            "rating": rating,
            "kinds": sorted(kinds),
            "ratings": sorted(ratings),
            "outgoing": DirectoryEnquiry.objects.order_by("-sent_on", "subject"),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def listing(request: HttpRequest, entity_id: UUID) -> HttpResponse:
    marketplace.local_only(request)
    entity = marketplace.find(str(entity_id))
    user = _user(request)
    return render(
        request,
        "commercial/listing.html",
        {
            "entity": entity,
            "source_date": directory.catalogue()["date"],
            "may_enquire": user.may(Action.RECORD_ENQUIRY),
            "may_evaluate": user.may(Action.RECORD_SUPPLIER_EVALUATION)
            and bool(maintenance_approvals(user.organisation, aircraft_services.today())),
        },
    )


@never_cache
@requires(Action.RECORD_ENQUIRY)
@require_http_methods(["GET", "POST"])
def prepare_enquiry(request: HttpRequest, entity_id: UUID) -> HttpResponse:
    """Prepare outgoing correspondence for a listed legal entity (REQ-643)."""
    marketplace.local_only(request)
    entity = marketplace.find(str(entity_id))
    form = OutgoingForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            enquiry = marketplace.prepare(_user(request).organisation, entity, **form.cleaned_data)
        except RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("outgoing_enquiry", enquiry_id=enquiry.pk)
    return _form_page(request, form, f"Enquiry to {entity['name']}", "Prepare Enquiry")


@never_cache
@requires(Action.VIEW_RECORDS)
def outgoing_enquiry(request: HttpRequest, enquiry_id: UUID) -> HttpResponse:
    marketplace.local_only(request)
    enquiry = get_object_or_404(DirectoryEnquiry, pk=enquiry_id)
    message = enquiry.message
    if enquiry.registration:
        message = f"Aircraft Registration: {enquiry.registration}\n\n{message}"
    mail = "mailto:?" + urlencode({"subject": enquiry.subject, "body": message}, quote_via=quote)
    return render(
        request,
        "commercial/outgoing.html",
        {
            "enquiry": enquiry,
            "mail": mail,
            "may_enquire": _user(request).may(Action.RECORD_ENQUIRY),
        },
    )


@never_cache
@requires(Action.RECORD_ENQUIRY)
@require_http_methods(["GET", "POST"])
def mark_enquiry_sent(request: HttpRequest, enquiry_id: UUID) -> HttpResponse:
    """Record the date and reference of outgoing correspondence (REQ-643)."""
    marketplace.local_only(request)
    enquiry = get_object_or_404(DirectoryEnquiry, pk=enquiry_id)
    form = SentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            marketplace.sent(enquiry, **form.cleaned_data)
        except RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("outgoing_enquiry", enquiry_id=enquiry.pk)
    return _form_page(request, form, "Record Sent Enquiry", "Record Sent Enquiry")
