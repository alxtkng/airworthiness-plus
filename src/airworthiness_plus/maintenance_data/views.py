"""Pages for maintenance data.

Every view names the action it takes, and the role matrix is checked on
the server before it runs (REQ-006). Data of another organisation is not
found (REQ-003).
"""

import uuid
from collections.abc import Callable
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import ActionRefusedError, requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.maintenance_data import queries, services
from airworthiness_plus.maintenance_data.forms import (
    CheckForm,
    CorrespondenceForm,
    CustomerStatusForm,
    DataQueryForm,
    DataSetForm,
    EndHoldingForm,
    HoldingBasisForm,
    RevisionForm,
)
from airworthiness_plus.maintenance_data.models import (
    DataQuery,
    DataSet,
    Evidence,
    Holding,
    Kind,
    QueryStep,
)
from airworthiness_rules.programme import Flag


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


@never_cache
@requires(Action.VIEW_RECORDS)
def data_page(request: HttpRequest) -> HttpResponse:
    """Every set of maintenance data, those needing attention first (REQ-083, REQ-084)."""
    user = _user(request)
    lines = services.data_lines(user.organisation, aircraft_services.today())
    holds_part_145 = queries.part_145(user.organisation)
    queries_in_register = queries.query_rows(user.organisation, holds_part_145)
    held = [
        line
        for line in lines
        if line.data_set.holding == Holding.HELD and not line.data_set.customer_provided
    ]
    attention = sum(line.flag != Flag.NONE or line.data_set.check_due is None for line in held)
    missing = [line.data_set for line in lines if line.data_set.holding == Holding.NOT_HELD]
    aircraft = list(Aircraft.objects.values_list("registration", "type_rating"))
    needed = [
        (data, [registration for registration, rating in aircraft if rating in data.applies_to])
        for data in missing
    ]
    return render(
        request,
        "maintenance_data/data.html",
        {
            "lines": lines,
            "queries": queries_in_register,
            "open_queries": sum(line.open for line in queries_in_register),
            "held_current": len(held) - attention,
            "amendments": attention,
            "needed": needed,
            "customer_data": DataSet.objects.filter(customer_provided=True).select_related(
                "customer_aircraft"
            ),
            "part_145": holds_part_145,
            "may_record": user.may(Action.RECORD_MAINTENANCE_DATA),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def data_set_page(request: HttpRequest, data_set_id: uuid.UUID) -> HttpResponse:
    """One set of data: every revision and every amendment check."""
    return _data_set_page(request, get_object_or_404(DataSet, pk=data_set_id))


def _data_set_page(
    request: HttpRequest, data_set: DataSet, submitted: Form | None = None
) -> HttpResponse:
    return render(
        request,
        "maintenance_data/data_set.html",
        {
            "data_set": data_set,
            "may_record": _user(request).may(Action.RECORD_MAINTENANCE_DATA),
            "part_145": queries.part_145(_user(request).organisation),
            "basis_form": submitted
            if isinstance(submitted, HoldingBasisForm)
            else HoldingBasisForm(
                initial={
                    "aircraft": data_set.customer_aircraft_id,
                    "held_until": data_set.held_until,
                }
            ),
            "revisions": data_set.revisions.all(),
            "checks": data_set.checks.select_related("checked_by"),
            "revision_form": submitted if isinstance(submitted, RevisionForm) else RevisionForm(),
            "check_form": submitted if isinstance(submitted, CheckForm) else CheckForm(),
            "customer_form": submitted
            if isinstance(submitted, CustomerStatusForm)
            else CustomerStatusForm(),
            "end_form": submitted if isinstance(submitted, EndHoldingForm) else EndHoldingForm(),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def aircraft_data_page(request: HttpRequest, aircraft_id: uuid.UUID) -> HttpResponse:
    """Whether the data for an aircraft's type rating is held and current (REQ-089)."""
    aircraft = get_object_or_404(Aircraft, pk=aircraft_id)
    data = services.data_for(aircraft, aircraft_services.today())
    return render(request, "maintenance_data/aircraft.html", {"aircraft": aircraft, "data": data})


@never_cache
@requires(Action.RECORD_MAINTENANCE_DATA)
@require_http_methods(["GET", "POST"])
def add_data(request: HttpRequest) -> HttpResponse:
    """Record a set of maintenance data (REQ-080)."""
    form = DataSetForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        data["kind"] = Kind(data["kind"])
        data["evidence"] = Evidence(data["evidence"]) if data["evidence"] else None
        try:
            data_set = services.record_data(organisation=_user(request).organisation, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("data_set", data_set_id=data_set.id)
    return render(request, "maintenance_data/add.html", {"form": form})


def _act(
    request: HttpRequest,
    data_set_id: uuid.UUID,
    form_class: type[Form],
    act: Callable[[DataSet, dict[str, Any]], object],
) -> HttpResponse:
    """Run one change to a set of data from a small form on its page."""
    data_set = get_object_or_404(DataSet, pk=data_set_id)
    form = form_class(request.POST)
    if form.is_valid():
        try:
            act(data_set, form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("data_set", data_set_id=data_set.id)
    return _data_set_page(request, data_set, form)


@requires(Action.RECORD_MAINTENANCE_DATA)
@require_POST
def add_revision(request: HttpRequest, data_set_id: uuid.UUID) -> HttpResponse:
    """Record a new revision, superseding the current one (REQ-085)."""
    return _act(
        request,
        data_set_id,
        RevisionForm,
        lambda data_set, data: services.add_revision(data_set, **data),
    )


@requires(Action.RECORD_AMENDMENT_CHECK)
@require_POST
def record_check(request: HttpRequest, data_set_id: uuid.UUID) -> HttpResponse:
    """Record a check of the amendment status (REQ-082)."""
    user = _user(request)
    return _act(
        request,
        data_set_id,
        CheckForm,
        lambda data_set, data: services.record_check(data_set, checked_by=user, **data),
    )


@requires(Action.RECORD_MAINTENANCE_DATA)
@require_POST
def customer_status(request: HttpRequest, data_set_id: uuid.UUID) -> HttpResponse:
    """Record how the customer showed the amendment status of their data (REQ-086)."""
    return _act(
        request,
        data_set_id,
        CustomerStatusForm,
        lambda data_set, data: services.confirm_customer_status(
            data_set, evidence=Evidence(data["evidence"]), dated=data["dated"]
        ),
    )


@requires(Action.RECORD_MAINTENANCE_DATA)
@require_POST
def end_holding(request: HttpRequest, data_set_id: uuid.UUID) -> HttpResponse:
    """Mark data as No Longer Held (REQ-087)."""
    return _act(
        request,
        data_set_id,
        EndHoldingForm,
        lambda data_set, data: services.end_holding(data_set, data["on"]),
    )


@never_cache
@requires(Action.RECORD_MAINTENANCE_DATA)
@require_POST
def holding_basis(request: HttpRequest, data_set_id: uuid.UUID) -> HttpResponse:
    """Record the aircraft and holding period for customer data (REQ-569)."""
    return _act(
        request,
        data_set_id,
        HoldingBasisForm,
        lambda data, values: services.record_holding_basis(data, **values),
    )


@never_cache
@requires(Action.RECORD_MAINTENANCE_DATA)
@require_http_methods(["GET", "POST"])
def add_data_query(request: HttpRequest, data_set_id: uuid.UUID) -> HttpResponse:
    """Record a maintenance data query and its safety report reference (REQ-567)."""
    data_set = get_object_or_404(DataSet, pk=data_set_id)
    if queries.part_145(_user(request).organisation):
        raise ActionRefusedError(Action.RECORD_MAINTENANCE_DATA)
    form = DataQueryForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            query = queries.add_query(data_set, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("data_query", query_id=query.pk)
    return render(
        request,
        "documentation/form.html",
        {"form": form, "title": f"Record a Query About {data_set.title}", "button": "Record Query"},
    )


def _query_page(request: HttpRequest, query: DataQuery, form: CorrespondenceForm) -> HttpResponse:
    steps = list(query.correspondence.all())
    status = queries.query_status(steps)
    return render(
        request,
        "maintenance_data/query.html",
        {
            "query": query,
            "steps": steps,
            "status": status,
            "form": form,
            "may_record": _user(request).may(Action.RECORD_MAINTENANCE_DATA)
            and status != QueryStep.CLARIFIED,
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def data_query(request: HttpRequest, query_id: uuid.UUID) -> HttpResponse:
    return _query_page(request, get_object_or_404(DataQuery, pk=query_id), CorrespondenceForm())


@never_cache
@requires(Action.RECORD_MAINTENANCE_DATA)
@require_POST
def follow_up_query(request: HttpRequest, query_id: uuid.UUID) -> HttpResponse:
    """Retain notification to the author or the author's clarification (REQ-568)."""
    query = get_object_or_404(DataQuery, pk=query_id)
    form = CorrespondenceForm(request.POST)
    if form.is_valid():
        try:
            queries.follow_up(query, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("data_query", query_id=query.pk)
    return _query_page(request, query, form)
