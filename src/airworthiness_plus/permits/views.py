"""Permits to Fly, a view of Aircraft (REQ-468 to REQ-474)."""

from collections.abc import Callable
from functools import wraps
from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts import sign_in
from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import address_of, requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.permits import services
from airworthiness_plus.permits.forms import AttestationForm, ConditionsForm, IssueForm, NoticeForm
from airworthiness_plus.permits.models import Attestation, FlightConditions, Permit


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    return user


def with_the_privilege(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    """Let a write run only for an organisation approved under CAO.A.095(d).

    Placed under ``requires``, so the role matrix is checked first. A refusal is
    entered in the access log, as one of airworthiness review is (REQ-009).
    """

    @wraps(view)
    def wrapped(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        user = _user(request)
        if reason := services.refusal(user.organisation):
            sign_in.log_action_refused(user, services.REFUSED, address_of(request))
            return render(request, "permits/not_open.html", {"refusal": reason}, status=403)
        return view(request, *args, **kwargs)

    return wrapped


def _form(request: HttpRequest, form: Any, title: str, **extra: Any) -> HttpResponse:
    return render(request, "permits/form.html", {"form": form, "title": title, **extra})


@never_cache
@requires(Action.VIEW_RECORDS)
def permits(request: HttpRequest) -> HttpResponse:
    """List the flight conditions and the permits to fly of the fleet (REQ-474)."""
    user = _user(request)
    today = aircraft_services.today()
    lead = user.organisation.due_soon_days
    issued = [
        (permit, services.status(permit, today), services.copy(permit, today, lead))
        for permit in Permit.objects.filter(organisation=user.organisation)
    ]
    return render(
        request,
        "permits/permits.html",
        {
            "refusal": services.refusal(user.organisation),
            "conditions": FlightConditions.objects.filter(
                organisation=user.organisation
            ).select_related("aircraft"),
            "issued": issued,
            "may_record": user.may(Action.RECORD_FLIGHT_CONDITIONS),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def flight_conditions(request: HttpRequest, conditions_id: UUID) -> HttpResponse:
    """Show approved flight conditions and each attestation of conformity (REQ-468, REQ-469)."""
    user = _user(request)
    conditions = get_object_or_404(
        FlightConditions.objects.select_related("aircraft"), pk=conditions_id
    )
    return render(
        request,
        "permits/conditions.html",
        {
            "conditions": conditions,
            "attestations": conditions.attestations.select_related("release", "permit"),
            "refusal": services.refusal(user.organisation),
            "may_attest": user.may(Action.ATTEST_FLIGHT_CONDITIONS),
            "may_issue": user.may(Action.ISSUE_PERMIT_TO_FLY),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def permit(request: HttpRequest, permit_id: UUID) -> HttpResponse:
    """Show a permit to fly as issued, and what followed (REQ-470 to REQ-473)."""
    user = _user(request)
    found = get_object_or_404(
        Permit.objects.select_related("attestation__conditions"), pk=permit_id
    )
    today = aircraft_services.today()
    return render(
        request,
        "permits/permit.html",
        {
            "permit": found,
            "conditions": found.attestation.conditions,
            "status": services.status(found, today),
            "copy": services.copy(found, today, user.organisation.due_soon_days),
            "notices": found.notices.all(),
            "may_record": user.may(Action.RECORD_PERMIT_NOTICE),
        },
    )


@never_cache
@requires(Action.RECORD_FLIGHT_CONDITIONS)
@with_the_privilege
@require_http_methods(["GET", "POST"])
def add_flight_conditions(request: HttpRequest) -> HttpResponse:
    """Record flight conditions approved under 21.A.710 (REQ-468)."""
    user = _user(request)
    form = ConditionsForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            conditions = services.record_conditions(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("flight_conditions", conditions_id=conditions.id)
    return _form(request, form, "Record Flight Conditions")


@never_cache
@requires(Action.ATTEST_FLIGHT_CONDITIONS)
@with_the_privilege
@require_http_methods(["GET", "POST"])
def attest_conformity(request: HttpRequest, conditions_id: UUID) -> HttpResponse:
    """Attest that the aircraft conforms with the approved flight conditions (REQ-469)."""
    user = _user(request)
    conditions = get_object_or_404(
        FlightConditions.objects.select_related("aircraft"), pk=conditions_id
    )
    form = AttestationForm(
        request.POST if request.method == "POST" else None,
        organisation=user.organisation,
        aircraft=conditions.aircraft,
    )
    if request.method == "POST" and form.is_valid():
        try:
            services.attest(conditions, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("flight_conditions", conditions_id=conditions.id)
    return _form(request, form, "Attest Conformity", conditions=conditions)


@never_cache
@requires(Action.ISSUE_PERMIT_TO_FLY)
@with_the_privilege
@require_http_methods(["GET", "POST"])
def issue_permit(request: HttpRequest, attestation_id: UUID) -> HttpResponse:
    """Issue a permit to fly, CAA Form 20b, on an attestation (REQ-470, REQ-471)."""
    user = _user(request)
    attestation = get_object_or_404(
        Attestation.objects.select_related("conditions__aircraft"), pk=attestation_id
    )
    form = IssueForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            issued = services.issue(attestation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("permit", permit_id=issued.id)
    return _form(request, form, "Issue the Permit to Fly", conditions=attestation.conditions)


@never_cache
@requires(Action.RECORD_PERMIT_NOTICE)
@with_the_privilege
@require_http_methods(["GET", "POST"])
def permit_notice(request: HttpRequest, permit_id: UUID) -> HttpResponse:
    """Record the copy sent, or the revocation, telling and return (REQ-472, REQ-473)."""
    found = get_object_or_404(Permit, pk=permit_id)
    form = NoticeForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_notice(found, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("permit", permit_id=found.id)
    return _form(request, form, "Record What Followed", permit=found)
