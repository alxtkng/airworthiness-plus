"""The affected-work investigation under its original calibration episode."""

from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.permissions import signed_in_user as _user
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.tooling import impact, impact_forms
from airworthiness_plus.tooling.calibration_models import ToolImpactCase
from airworthiness_plus.tooling.calibration_views import _form
from airworthiness_plus.tooling.impact_models import ImpactCandidate, ImpactFollowUp, TransitionKind


def _case(request: HttpRequest, case_id: UUID) -> ToolImpactCase:
    return get_object_or_404(
        ToolImpactCase.objects.select_related("order__tool", "trigger__certificate"),
        pk=case_id,
        organisation_id=_user(request).organisation_id,
    )


def _candidate(request: HttpRequest, case_id: UUID, candidate_id: UUID) -> ImpactCandidate:
    return get_object_or_404(
        ImpactCandidate,
        pk=candidate_id,
        case_id=case_id,
        organisation_id=_user(request).organisation_id,
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_http_methods(["GET", "HEAD"])
def case_detail(request: HttpRequest, case_id: UUID) -> HttpResponse:
    case = _case(request, case_id)
    closed = impact.is_closed(case)
    return render(
        request,
        "tooling/impact_case.html",
        {
            "case": case,
            "closed": closed,
            "new_sources": closed and impact.has_new_sources(case),
            "may_record": _user(request).may(impact.WRITE),
            "candidates": [
                (candidate, *impact.work_links(candidate), candidate.dispositions.all())
                for candidate in case.candidates.select_related(
                    "use__card__work",
                    "use__card__package",
                    "issue__work_approval__package",
                    "claim__work",
                    "claim__card__work",
                    "claim__card__package",
                    "work",
                ).prefetch_related("dispositions__delegation__person", "follow_ups__verification")
            ],
        },
    )


@never_cache
@requires(impact.WRITE)
@require_http_methods(["GET", "POST"])
def record_search(request: HttpRequest, case_id: UUID) -> HttpResponse:
    """Save the inclusive affected-work scope and run the lookback."""
    case = _case(request, case_id)

    def save(user: User, **fields: Any) -> HttpResponse:
        impact.record_search(user, case, **fields)
        return redirect("tool_impact_case", case_id=case.pk)

    return _form(request, impact_forms.SearchForm, "Record Inclusive Search", save, case.order.tool)


@never_cache
@requires(impact.WRITE)
@require_http_methods(["GET", "POST"])
def record_candidate(request: HttpRequest, case_id: UUID) -> HttpResponse:
    """Retain externally sourced work or a documented coverage gap."""
    case = _case(request, case_id)

    def save(user: User, **fields: Any) -> HttpResponse:
        candidate = impact.record_candidate(user, case, **fields)
        return redirect("tool_impact_candidate", case_id=case.pk, candidate_id=candidate.pk)

    return _form(
        request,
        impact_forms.CandidateForm,
        "Record External Evidence or Gap",
        save,
        case.order.tool,
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_http_methods(["GET", "HEAD"])
def candidate_detail(request: HttpRequest, case_id: UUID, candidate_id: UUID) -> HttpResponse:
    case = _case(request, case_id)
    _candidate(request, case_id, candidate_id)
    return redirect(f"{_case_url(case)}#candidate-{candidate_id}")


def _case_url(case: ToolImpactCase) -> str:
    from django.urls import reverse

    return reverse("tool_impact_case", kwargs={"case_id": case.pk})


@never_cache
@requires(impact.WRITE)
@require_http_methods(["GET", "POST"])
def record_disposition(request: HttpRequest, case_id: UUID, candidate_id: UUID) -> HttpResponse:
    """Record a technical disposition and its supporting evidence."""
    candidate = _candidate(request, case_id, candidate_id)

    def save(user: User, **fields: Any) -> HttpResponse:
        impact.record_disposition(user, candidate, **fields)
        return redirect("tool_impact_candidate", case_id=case_id, candidate_id=candidate.pk)

    return _form(
        request, impact_forms.DispositionForm, "Record a Technical Disposition", save, candidate
    )


@never_cache
@requires(impact.WRITE)
@require_http_methods(["GET", "POST"])
def record_follow_up(request: HttpRequest, case_id: UUID, candidate_id: UUID) -> HttpResponse:
    """Identify required follow-up for a candidate."""
    candidate = _candidate(request, case_id, candidate_id)

    def save(user: User, **fields: Any) -> HttpResponse:
        impact.record_follow_up(user, candidate, **fields)
        return redirect("tool_impact_candidate", case_id=case_id, candidate_id=candidate.pk)

    return _form(request, impact_forms.FollowUpForm, "Require a Follow-Up", save, candidate)


@never_cache
@requires(impact.WRITE)
@require_http_methods(["GET", "POST"])
def verify_follow_up(
    request: HttpRequest,
    case_id: UUID,
    candidate_id: UUID,
    follow_up_id: UUID,
) -> HttpResponse:
    """Verify a required action and link corrective work or release evidence."""
    candidate = _candidate(request, case_id, candidate_id)
    follow_up = get_object_or_404(ImpactFollowUp, pk=follow_up_id, candidate=candidate)

    def save(user: User, **fields: Any) -> HttpResponse:
        impact.verify_follow_up(user, follow_up, **fields)
        return redirect("tool_impact_candidate", case_id=case_id, candidate_id=candidate.pk)

    return _form(
        request, impact_forms.VerifyFollowUpForm, "Verify the Follow-Up", save, follow_up.kind
    )


def _transition(
    request: HttpRequest, case_id: UUID, kind: TransitionKind, title: str
) -> HttpResponse:
    case = _case(request, case_id)

    def save(user: User, **fields: Any) -> HttpResponse:
        impact.transition(user, case, kind=kind, **fields)
        return redirect("tool_impact_case", case_id=case.pk)

    return _form(request, impact_forms.TransitionForm, title, save, case.order.tool)


@never_cache
@requires(impact.WRITE)
@require_http_methods(["GET", "POST"])
def close_case(request: HttpRequest, case_id: UUID) -> HttpResponse:
    """Sign closure after all candidates and actions are accounted for."""
    return _transition(request, case_id, TransitionKind.CLOSED, "Close Affected-Work Review")


@never_cache
@requires(impact.WRITE)
@require_http_methods(["GET", "POST"])
def reopen_case(request: HttpRequest, case_id: UUID) -> HttpResponse:
    """Reopen the investigation against signed new evidence."""
    return _transition(request, case_id, TransitionKind.REOPENED, "Reopen Affected-Work Review")
