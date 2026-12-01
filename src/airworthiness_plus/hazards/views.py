"""Views for the Hazard Log (REQ-426 to REQ-430)."""

from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.hazards import services
from airworthiness_plus.hazards.forms import AddHazardForm, CloseHazardForm, SecondAssessmentForm
from airworthiness_plus.hazards.models import Hazard, HazardStatus


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


def _effective_index(
    hazard: Hazard, current: services.RiskRating, revised: services.RiskRating | None
) -> int:
    if hazard.residual_severity is not None and hazard.residual_likelihood is not None:
        return hazard.residual_severity * hazard.residual_likelihood
    if revised is not None:
        return revised.index
    return current.index


@never_cache
@require_GET
@requires(Action.VIEW_RECORDS)
def hazard_log(request: HttpRequest) -> HttpResponse:
    """Overview of Hazard Log: open hazards, 5x5 CAP 795 matrix, and risk classes."""
    user = _user(request)
    org = user.organisation
    risk_filter = request.GET.get("risk", "all")
    if risk_filter not in ("all", "Unacceptable", "Review", "Acceptable"):
        risk_filter = "all"
    matrix_view = request.GET.get("matrix", "now")
    if matrix_view not in ("now", "after"):
        matrix_view = "now"

    all_lines = services.hazard_lines(org, risk_filter="all")
    lines = [
        {
            "hazard": line.hazard,
            "current": line.current,
            "revised": line.revised,
            "status_text": line.status_text,
            "appetite_status": services.appetite_status(
                org, _effective_index(line.hazard, line.current, line.revised)
            ),
        }
        for line in services.hazard_lines(org, risk_filter=risk_filter)
    ]
    unacceptable_count = sum(
        1
        for line in all_lines
        if line.hazard.status != HazardStatus.CLOSED and line.current.risk_class == "Unacceptable"
    )
    awaiting_count = sum(
        1 for line in all_lines if line.hazard.status == HazardStatus.AWAITING_SECOND_ASSESSMENT
    )

    return render(
        request,
        "hazards/overview.html",
        {
            "hazards": lines,
            "risk_filter": risk_filter,
            "matrix_view": matrix_view,
            "matrix": services.risk_matrix(org, view=matrix_view),
            "likelihoods": [(k, services.LIKELIHOOD_LABELS[k]) for k in (1, 2, 3, 4, 5)],
            "class_defs": services.RISK_CLASS_DETAILS,
            "unacceptable_count": unacceptable_count,
            "awaiting_count": awaiting_count,
            "risk_appetite_max": org.risk_appetite_max,
            "risk_tolerance_max": org.risk_tolerance_max,
            "may_manage": user.may(Action.MANAGE_HAZARD_LOG),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.MANAGE_HAZARD_LOG)
def add_hazard(request: HttpRequest) -> HttpResponse:
    """Add a hazard to the Hazard Log."""
    user = _user(request)
    if request.method == "POST":
        form = AddHazardForm(request.POST)
        if form.is_valid():
            try:
                hazard = services.add_hazard(
                    user.organisation,
                    reference=form.cleaned_data["reference"],
                    title=form.cleaned_data["title"],
                    source=form.cleaned_data["source"],
                    raised_on=form.cleaned_data["raised_on"],
                    existing_mitigation=form.cleaned_data["existing_mitigation"],
                    current_severity=form.cleaned_data["current_severity"],
                    current_likelihood=form.cleaned_data["current_likelihood"],
                    further_mitigation=form.cleaned_data["further_mitigation"],
                    revised_severity=form.cleaned_data["revised_severity"],
                    revised_likelihood=form.cleaned_data["revised_likelihood"],
                    owner=form.cleaned_data["owner"],
                    action_due_on=form.cleaned_data["action_due_on"],
                    next_review_on=form.cleaned_data["next_review_on"],
                )
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("hazard_detail", hazard_id=hazard.id)
    else:
        form = AddHazardForm(initial={"raised_on": services.today()})
    return render(request, "hazards/add.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def hazard_detail(request: HttpRequest, hazard_id: UUID) -> HttpResponse:
    """View a hazard and, if permitted and open, record second assessment."""
    user = _user(request)
    hazard = get_object_or_404(Hazard, id=hazard_id, organisation=user.organisation)
    may_manage = user.may(Action.MANAGE_HAZARD_LOG)

    if request.method == "POST":
        if not may_manage:
            return HttpResponse(status=403)
        form = SecondAssessmentForm(request.POST)
        if form.is_valid():
            try:
                services.record_second_assessment(
                    hazard,
                    second_assessor=form.cleaned_data["second_assessor"],
                    further_mitigation=form.cleaned_data["further_mitigation"],
                    revised_severity=form.cleaned_data["revised_severity"],
                    revised_likelihood=form.cleaned_data["revised_likelihood"],
                    action_due_on=form.cleaned_data["action_due_on"],
                    endorsed_by=form.cleaned_data["endorsed_by"],
                    endorsed_on=form.cleaned_data["endorsed_on"],
                    next_review_on=form.cleaned_data["next_review_on"],
                )
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("hazard_detail", hazard_id=hazard.id)
    else:
        form = SecondAssessmentForm(
            initial={
                "second_assessor": hazard.second_assessor,
                "further_mitigation": hazard.further_mitigation,
                "revised_severity": hazard.revised_severity,
                "revised_likelihood": hazard.revised_likelihood,
                "action_due_on": hazard.action_due_on,
                "endorsed_by": hazard.endorsed_by,
                "endorsed_on": hazard.endorsed_on,
                "next_review_on": hazard.next_review_on,
            }
        )

    current = services.risk_assessment(hazard.current_severity, hazard.current_likelihood)
    revised = (
        services.risk_assessment(hazard.revised_severity, hazard.revised_likelihood)
        if hazard.revised_severity is not None and hazard.revised_likelihood is not None
        else None
    )
    org = user.organisation
    return render(
        request,
        "hazards/detail.html",
        {
            "hazard": hazard,
            "current": current,
            "revised": revised,
            "appetite_status": services.appetite_status(
                org, _effective_index(hazard, current, revised)
            ),
            "risk_appetite_max": org.risk_appetite_max,
            "risk_tolerance_max": org.risk_tolerance_max,
            "control_links": hazard.control_links.select_related("control"),
            "form": form,
            "may_manage": may_manage,
            "is_closed": hazard.status == HazardStatus.CLOSED,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.MANAGE_HAZARD_LOG)
def close_hazard(request: HttpRequest, hazard_id: UUID) -> HttpResponse:
    """Close a mitigated hazard."""
    user = _user(request)
    hazard = get_object_or_404(Hazard, id=hazard_id, organisation=user.organisation)
    if request.method == "POST":
        form = CloseHazardForm(request.POST)
        if form.is_valid():
            try:
                services.close_hazard(hazard, closed_on=form.cleaned_data["closed_on"])
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("hazard_detail", hazard_id=hazard.id)
    else:
        form = CloseHazardForm(initial={"closed_on": services.today()})
    return render(request, "hazards/close.html", {"hazard": hazard, "form": form})
