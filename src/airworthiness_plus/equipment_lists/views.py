"""Minimum Equipment Lists, a view of Defects (REQ-479 to REQ-483)."""

from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.equipment_lists import services
from airworthiness_plus.equipment_lists.forms import DeferralForm, ItemForm, ListForm, NoticeForm
from airworthiness_plus.equipment_lists.models import EquipmentList, ListDeferral


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    return user


def _form(request: HttpRequest, form: Any, title: str, **extra: Any) -> HttpResponse:
    return render(request, "equipment_lists/form.html", {"form": form, "title": title, **extra})


@never_cache
@requires(Action.VIEW_RECORDS)
def equipment_lists(request: HttpRequest) -> HttpResponse:
    """List each aircraft's lists, the one in force first, with their notice (REQ-479, REQ-480)."""
    user = _user(request)
    today = aircraft_services.today()
    rows = []
    for one in EquipmentList.objects.filter(organisation=user.organisation).select_related(
        "aircraft", "notice"
    ):
        rows.append(
            (
                one,
                services.in_force(one.aircraft, today) == one,
                services.notice(one, today, user.organisation.due_soon_days),
            )
        )
    rows.sort(key=lambda row: (row[0].aircraft.registration, not row[1], row[0].effective_on))
    return render(
        request,
        "equipment_lists/lists.html",
        {"rows": rows, "may_record": user.may(Action.RECORD_EQUIPMENT_LIST)},
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def equipment_list(request: HttpRequest, list_id: UUID) -> HttpResponse:
    """Show one revision, its items and the deferrals made under it (REQ-481, REQ-482)."""
    user = _user(request)
    found = get_object_or_404(EquipmentList.objects.select_related("aircraft"), pk=list_id)
    today = aircraft_services.today()
    return render(
        request,
        "equipment_lists/list.html",
        {
            "list": found,
            "in_force": services.in_force(found.aircraft, today) == found,
            "notice": services.notice(found, today, user.organisation.due_soon_days),
            "items": found.items.all(),
            "deferrals": ListDeferral.objects.filter(item__equipment_list=found).select_related(
                "defect", "item"
            ),
            "may_record": user.may(Action.RECORD_EQUIPMENT_LIST),
            "may_link": user.may(Action.LINK_LIST_DEFERRAL),
        },
    )


@never_cache
@requires(Action.RECORD_EQUIPMENT_LIST)
@require_http_methods(["GET", "POST"])
def add_equipment_list(request: HttpRequest) -> HttpResponse:
    """Record a revision of an aircraft's minimum equipment list (REQ-479)."""
    user = _user(request)
    form = ListForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            made = services.record_list(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("equipment_list", list_id=made.id)
    return _form(request, form, "Record a Minimum Equipment List")


@never_cache
@requires(Action.RECORD_EQUIPMENT_LIST)
@require_http_methods(["GET", "POST"])
def notify_equipment_list(request: HttpRequest, list_id: UUID) -> HttpResponse:
    """Record that the revision was notified to the Civil Aviation Authority (REQ-480)."""
    found = get_object_or_404(EquipmentList, pk=list_id)
    form = NoticeForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_notice(found, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("equipment_list", list_id=found.id)
    return _form(request, form, "Record the Notice", equipment_list=found)


@never_cache
@requires(Action.RECORD_EQUIPMENT_LIST)
@require_http_methods(["GET", "POST"])
def add_equipment_item(request: HttpRequest, list_id: UUID) -> HttpResponse:
    """Add an item to a revision of the list (REQ-481)."""
    found = get_object_or_404(EquipmentList, pk=list_id)
    form = ItemForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            services.add_item(found, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("equipment_list", list_id=found.id)
    return _form(request, form, "Add an Item", equipment_list=found)


@never_cache
@requires(Action.LINK_LIST_DEFERRAL)
@require_http_methods(["GET", "POST"])
def link_list_deferral(request: HttpRequest, list_id: UUID) -> HttpResponse:
    """Link a deferral under ML.A.403(b)(2) to an item of the list (REQ-482)."""
    found = get_object_or_404(EquipmentList, pk=list_id)
    form = DeferralForm(request.POST if request.method == "POST" else None, equipment_list=found)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        defect = data.pop("defect")
        try:
            services.link_deferral(defect, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("equipment_list", list_id=found.id)
    return _form(request, form, "Link a Deferral", equipment_list=found)
