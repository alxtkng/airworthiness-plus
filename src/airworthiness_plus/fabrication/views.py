"""Fabricated Parts, a view of Stores (REQ-475 to REQ-478)."""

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
from airworthiness_plus.fabrication import services
from airworthiness_plus.fabrication.forms import InspectionForm, PartForm, ScopeForm
from airworthiness_plus.fabrication.models import FabricatedPart, FabricationScope
from airworthiness_plus.logistics.services import maintenance_approvals


def _access(request: HttpRequest, action: Action) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    if not maintenance_approvals(user.organisation, aircraft_services.today()):
        raise ActionRefusedError(action)
    return user


def _form(request: HttpRequest, form: Any, title: str, **extra: Any) -> HttpResponse:
    return render(request, "fabrication/form.html", {"form": form, "title": title, **extra})


@never_cache
@requires(Action.VIEW_RECORDS)
def fabricated_parts(request: HttpRequest) -> HttpResponse:
    """List what the organisation may fabricate and every part it has (REQ-475, REQ-478)."""
    user = _access(request, Action.VIEW_RECORDS)
    return render(
        request,
        "fabrication/parts.html",
        {
            "scopes": FabricationScope.objects.filter(
                organisation=user.organisation
            ).select_related("approval"),
            "lines": services.register(user.organisation),
            "may_record": user.may(Action.RECORD_FABRICATION),
            "may_list": user.may(Action.CHANGE_FABRICATION_SCOPE),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def fabricated_part(request: HttpRequest, part_id: UUID) -> HttpResponse:
    """Show one fabricated part, its data and its inspection (REQ-476, REQ-477)."""
    user = _access(request, Action.VIEW_RECORDS)
    part = get_object_or_404(FabricatedPart.objects.select_related("scope", "package"), pk=part_id)
    inspection = getattr(part, "inspection", None)
    return render(
        request,
        "fabrication/part.html",
        {
            "part": part,
            "inspection": inspection,
            "status": services.status(part),
            "may_inspect": user.may(Action.RECORD_FABRICATION) and inspection is None,
        },
    )


@never_cache
@requires(Action.CHANGE_FABRICATION_SCOPE)
@require_http_methods(["GET", "POST"])
def list_fabrication_scope(request: HttpRequest) -> HttpResponse:
    """Record a kind of part the exposition lets the organisation fabricate (REQ-475)."""
    user = _access(request, Action.CHANGE_FABRICATION_SCOPE)
    form = ScopeForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            services.list_scope(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("fabricated_parts")
    return _form(request, form, "List a Kind of Part")


@never_cache
@requires(Action.RECORD_FABRICATION)
@require_http_methods(["GET", "POST"])
def record_fabrication(request: HttpRequest) -> HttpResponse:
    """Record parts fabricated to approved data (REQ-476)."""
    user = _access(request, Action.RECORD_FABRICATION)
    form = PartForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            part = services.fabricate(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("fabricated_part", part_id=part.id)
    return _form(request, form, "Record a Fabricated Part")


@never_cache
@requires(Action.RECORD_FABRICATION)
@require_http_methods(["GET", "POST"])
def inspect_fabricated_part(request: HttpRequest, part_id: UUID) -> HttpResponse:
    """Record the inspection of a fabricated part (REQ-477)."""
    user = _access(request, Action.RECORD_FABRICATION)
    part = get_object_or_404(FabricatedPart, pk=part_id)
    form = InspectionForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            services.inspect(part, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("fabricated_part", part_id=part.id)
    return _form(request, form, "Inspect the Part", part=part)
