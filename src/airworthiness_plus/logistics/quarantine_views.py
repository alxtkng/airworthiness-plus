"""The Quarantine and Scrap page of Stores (REQ-460 to REQ-463)."""

from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import ActionRefusedError, requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.logistics import quarantine, services
from airworthiness_plus.logistics.quarantine_forms import (
    QuarantineCompletionForm,
    QuarantineDecisionForm,
    QuarantineItemForm,
    QuarantineResponsibilityEndForm,
    QuarantineResponsibilityForm,
)
from airworthiness_plus.logistics.quarantine_models import (
    DUTY_POINTS,
    QuarantineClass,
    QuarantineDuty,
    QuarantineItem,
    QuarantineResponsibility,
)


def _access(request: HttpRequest, action: Action) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    if not services.maintenance_approvals(user.organisation, aircraft_services.today()):
        raise ActionRefusedError(action)
    return user


@never_cache
@requires(Action.VIEW_RECORDS)
def quarantine_register(request: HttpRequest) -> HttpResponse:
    """Show items in quarantine, the decision on each and who is named to decide."""
    user = _access(request, Action.VIEW_RECORDS)
    today = aircraft_services.today()
    lines = quarantine.register(user.organisation)
    named = [
        (one, quarantine.in_force(one, today), DUTY_POINTS[QuarantineDuty(one.duty)])
        for one in quarantine.responsibilities(user.organisation, today)
    ]
    return render(
        request,
        "logistics/quarantine.html",
        {
            "unserviceable": lines[QuarantineClass.UNSERVICEABLE],
            "unsalvageable": lines[QuarantineClass.UNSALVAGEABLE],
            "returned": quarantine.returned_to_suppliers(user.organisation),
            "named": named,
            "may_record": user.may(Action.RECORD_QUARANTINE),
            "may_name": user.may(Action.NAME_QUARANTINE_RESPONSIBILITIES),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def quarantine_item(request: HttpRequest, item_id: UUID) -> HttpResponse:
    """Show one item, every decision on it and what was done."""
    user = _access(request, Action.VIEW_RECORDS)
    item = get_object_or_404(QuarantineItem.objects.select_related("location"), pk=item_id)
    completion = getattr(item, "completion", None)
    current = quarantine.current_decision(item)
    return render(
        request,
        "logistics/quarantine_item.html",
        {
            "item": item,
            "status": quarantine.status(item),
            "decisions": item.decisions.order_by("-decided_on", "-recorded_at", "-id"),
            "current": current,
            "completion": completion,
            "may_record": user.may(Action.RECORD_QUARANTINE) and completion is None,
            "may_complete": current is not None and current.decision != "Store",
        },
    )


def _form_page(
    request: HttpRequest, form: Any, heading: str, button: str, **extra: Any
) -> HttpResponse:
    return render(
        request,
        "logistics/quarantine_form.html",
        {"form": form, "heading": heading, "button": button, **extra},
    )


@never_cache
@requires(Action.RECORD_QUARANTINE)
@require_http_methods(["GET", "POST"])
def quarantine_add(request: HttpRequest) -> HttpResponse:
    """Record an item in quarantine with its class and reason (REQ-460)."""
    user = _access(request, Action.RECORD_QUARANTINE)
    form = QuarantineItemForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            item = quarantine.quarantine(user.organisation, **form.cleaned_data)
        except quarantine.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("quarantine_item", item_id=item.id)
    return _form_page(request, form, "Quarantine an Item", "Record the Item")


@never_cache
@requires(Action.RECORD_QUARANTINE)
@require_http_methods(["GET", "POST"])
def quarantine_decide(request: HttpRequest, item_id: UUID) -> HttpResponse:
    """Record the decision on an item by the person named for it (REQ-461)."""
    user = _access(request, Action.RECORD_QUARANTINE)
    item = get_object_or_404(QuarantineItem, pk=item_id)
    form = QuarantineDecisionForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            quarantine.decide(item, **form.cleaned_data)
        except quarantine.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("quarantine_item", item_id=item.id)
    return _form_page(request, form, "Record a Decision", "Record the Decision", item=item)


@never_cache
@requires(Action.RECORD_QUARANTINE)
@require_http_methods(["GET", "POST"])
def quarantine_complete(request: HttpRequest, item_id: UUID) -> HttpResponse:
    """Record what was done to carry out the decision, once (REQ-462)."""
    _access(request, Action.RECORD_QUARANTINE)
    item = get_object_or_404(QuarantineItem, pk=item_id)
    form = QuarantineCompletionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            quarantine.complete(item, **form.cleaned_data)
        except quarantine.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("quarantine_item", item_id=item.id)
    return _form_page(request, form, "Record What Was Done", "Record What Was Done", item=item)


@never_cache
@requires(Action.NAME_QUARANTINE_RESPONSIBILITIES)
@require_http_methods(["GET", "POST"])
def quarantine_name(request: HttpRequest) -> HttpResponse:
    """Name a person for a quarantine responsibility from a day (REQ-463)."""
    user = _access(request, Action.NAME_QUARANTINE_RESPONSIBILITIES)
    form = QuarantineResponsibilityForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            quarantine.appoint(user.organisation, **form.cleaned_data)
        except quarantine.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("quarantine_register")
    return _form_page(request, form, "Name a Responsibility", "Name the Person")


@never_cache
@requires(Action.NAME_QUARANTINE_RESPONSIBILITIES)
@require_http_methods(["GET", "POST"])
def quarantine_end(request: HttpRequest, responsibility_id: UUID) -> HttpResponse:
    """Record the last day a person held a quarantine responsibility (REQ-463)."""
    _access(request, Action.NAME_QUARANTINE_RESPONSIBILITIES)
    responsibility = get_object_or_404(QuarantineResponsibility, pk=responsibility_id)
    form = QuarantineResponsibilityEndForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            quarantine.end_responsibility(responsibility, **form.cleaned_data)
        except quarantine.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("quarantine_register")
    return _form_page(
        request,
        form,
        "End a Responsibility",
        "Record the Last Day",
        responsibility=responsibility,
    )
