"""Maintenance Check Flights, a view of Aircraft (REQ-484 to REQ-488)."""

from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.check_flights import services
from airworthiness_plus.check_flights.forms import PlanForm, ResultForm
from airworthiness_plus.check_flights.models import CheckFlight, CheckFlightResult


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    return user


def _form(request: HttpRequest, form: Any, title: str, **extra: Any) -> HttpResponse:
    return render(request, "check_flights/form.html", {"form": form, "title": title, **extra})


@never_cache
@requires(Action.VIEW_RECORDS)
def check_flights(request: HttpRequest) -> HttpResponse:
    """List the maintenance check flights of the fleet (REQ-488)."""
    user = _user(request)
    flights = CheckFlight.objects.filter(organisation=user.organisation).select_related(
        "aircraft", "release", "permit"
    )
    return render(
        request,
        "check_flights/flights.html",
        {
            "rows": [(flight, services.status(flight)) for flight in flights],
            "may_record": user.may(Action.RECORD_CHECK_FLIGHT),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def check_flight(request: HttpRequest, flight_id: UUID) -> HttpResponse:
    """Show one flight, what it rests on and its result (REQ-484 to REQ-487)."""
    user = _user(request)
    flight = get_object_or_404(
        CheckFlight.objects.select_related("aircraft", "release", "permit"), pk=flight_id
    )
    result = (
        CheckFlightResult.objects.filter(flight=flight)
        .select_related("final_release", "defect")
        .first()
    )
    return render(
        request,
        "check_flights/flight.html",
        {
            "flight": flight,
            "result": result,
            "status": services.status(flight),
            "may_record": user.may(Action.RECORD_CHECK_FLIGHT) and result is None,
        },
    )


@never_cache
@requires(Action.RECORD_CHECK_FLIGHT)
@require_http_methods(["GET", "POST"])
def plan_check_flight(request: HttpRequest) -> HttpResponse:
    """Record a maintenance check flight by its scenario (REQ-484, REQ-485)."""
    user = _user(request)
    form = PlanForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            flight = services.plan(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("check_flight", flight_id=flight.id)
    return _form(request, form, "Plan a Maintenance Check Flight")


@never_cache
@requires(Action.RECORD_CHECK_FLIGHT)
@require_http_methods(["GET", "POST"])
def record_check_flight_result(request: HttpRequest, flight_id: UUID) -> HttpResponse:
    """Record what the flight found and the release that followed (REQ-486, REQ-487)."""
    flight = get_object_or_404(CheckFlight.objects.select_related("aircraft"), pk=flight_id)
    form = ResultForm(request.POST if request.method == "POST" else None, aircraft=flight.aircraft)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_result(flight, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("check_flight", flight_id=flight.id)
    return _form(request, form, "Record the Result", flight=flight)
