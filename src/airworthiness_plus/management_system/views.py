"""Pages of the Management System: Hazard Log, Actions and Compliance Monitoring.

Every view names the action it takes, and the role matrix is checked on
the server before it runs (REQ-006). A record of another organisation is
not found, because the database does not show it (REQ-003). A form is shown
only to a role that may send it; the check on the server stays the control.
"""

import uuid
from collections.abc import Callable
from typing import Any

from django import forms as django_forms
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import ActionRefusedError, requires
from airworthiness_plus.accounts.roles import Action as Act
from airworthiness_plus.management_system import findings, forms, services
from airworthiness_plus.management_system.models import Action, Audit, AuditCycle, Finding, Hazard


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


def _may(request: HttpRequest, *actions: Act) -> dict[str, bool]:
    user = _user(request)
    return {action.name.lower(): user.may(action) for action in actions}


Handler = Callable[[dict[str, Any]], object]


def _send(
    request: HttpRequest,
    form_class: type[django_forms.Form],
    handle: Handler,
    *,
    done: str,
    page: Callable[[HttpRequest, dict[str, django_forms.Form]], HttpResponse],
    name: str,
) -> HttpResponse:
    """Run a form through its service; show the page again with the reason if refused."""
    form = form_class(request.POST)
    if form.is_valid():
        try:
            handle(form.cleaned_data)
        except (services.RefusedError, ValueError) as error:
            form.add_error(None, str(error))
        else:
            return redirect(done)
    return page(request, {name: form})


def _message(bound: dict[str, django_forms.Form]) -> str:
    """Return the reason a form was refused, to be shown at the top of the page."""
    for form in bound.values():
        if form.non_field_errors():
            return ", ".join(str(error) for error in form.non_field_errors())
    return ""


# Hazard Log (REQ-511 to REQ-517)


@never_cache
@requires(Act.VIEW_RECORDS)
def hazard_log(request: HttpRequest) -> HttpResponse:
    """Every hazard, with its risk before and after mitigation (REQ-516)."""
    lines = services.hazard_lines(_user(request).organisation)
    return render(
        request,
        "management_system/hazard_log.html",
        {"lines": lines, **_may(request, Act.RECORD_HAZARD)},
    )


@never_cache
@requires(Act.RECORD_HAZARD)
@require_http_methods(["GET", "POST"])
def add_hazard(request: HttpRequest) -> HttpResponse:
    """Record a hazard and its risk (REQ-511)."""
    form = forms.HazardForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            hazard = services.add_hazard(
                organisation=_user(request).organisation, **form.cleaned_data
            )
        except (services.RefusedError, ValueError) as error:
            form.add_error(None, str(error))
        else:
            return redirect("hazard", hazard_id=hazard.id)
    return render(request, "management_system/add_hazard.html", {"form": form})


def _hazard_page(
    request: HttpRequest, hazard: Hazard, bound: dict[str, django_forms.Form]
) -> HttpResponse:
    organisation = _user(request).organisation
    line = services.hazard_line(hazard, services.today(), organisation.due_soon_days)
    context: dict[str, Any] = {
        "line": line,
        "hazard": hazard,
        "actions": [(action, services.action_status(action)) for action in line.actions],
        "second_form": bound.get("second_form") or forms.PersonDayForm(),
        "endorse_form": bound.get("endorse_form") or forms.PersonDayForm(),
        "review_form": bound.get("review_form") or forms.ReviewForm(),
        "action_form": bound.get("action_form") or forms.ActionForm(),
        **_may(request, Act.RECORD_HAZARD, Act.RECORD_ACTION),
        "message": _message(bound),
    }
    status = 400 if bound else 200
    return render(request, "management_system/hazard.html", context, status=status)


@never_cache
@requires(Act.VIEW_RECORDS)
def hazard_page(request: HttpRequest, hazard_id: uuid.UUID) -> HttpResponse:
    """One hazard: its assessment, verification, endorsement, reviews and actions."""
    return _hazard_page(request, get_object_or_404(Hazard, pk=hazard_id), {})


def _hazard_post(
    request: HttpRequest,
    hazard_id: uuid.UUID,
    form_class: type[django_forms.Form],
    name: str,
    handle: Callable[[Hazard, dict[str, Any]], object],
) -> HttpResponse:
    hazard = get_object_or_404(Hazard, pk=hazard_id)
    return _send(
        request,
        form_class,
        lambda data: handle(hazard, data),
        done=reverse("hazard", args=[hazard.id]),
        page=lambda req, bound: _hazard_page(req, hazard, bound),
        name=name,
    )


@requires(Act.RECORD_HAZARD)
@require_POST
def second_assessment(request: HttpRequest, hazard_id: uuid.UUID) -> HttpResponse:
    """Record the second assessment of a hazard (REQ-513)."""
    return _hazard_post(
        request,
        hazard_id,
        forms.PersonDayForm,
        "second_form",
        lambda hazard, data: services.record_second_assessment(
            hazard, by=data["by"], on=data["on"]
        ),
    )


@requires(Act.RECORD_HAZARD)
@require_POST
def endorse_hazard(request: HttpRequest, hazard_id: uuid.UUID) -> HttpResponse:
    """Record the endorsement of a risk left in Review (REQ-514)."""
    return _hazard_post(
        request,
        hazard_id,
        forms.PersonDayForm,
        "endorse_form",
        lambda hazard, data: services.endorse(hazard, by=data["by"], on=data["on"]),
    )


@requires(Act.RECORD_HAZARD)
@require_POST
def review_hazard(request: HttpRequest, hazard_id: uuid.UUID) -> HttpResponse:
    """Record a review of a hazard and the day of the next (REQ-515)."""
    return _hazard_post(
        request,
        hazard_id,
        forms.ReviewForm,
        "review_form",
        lambda hazard, data: services.record_review(hazard, **data),
    )


@requires(Act.RECORD_ACTION)
@require_POST
def add_hazard_action(request: HttpRequest, hazard_id: uuid.UUID) -> HttpResponse:
    """Add an action to a hazard (REQ-520)."""
    organisation = _user(request).organisation
    return _hazard_post(
        request,
        hazard_id,
        forms.ActionForm,
        "action_form",
        lambda hazard, data: services.add_action(organisation=organisation, hazard=hazard, **data),
    )


# Actions (REQ-520 to REQ-523)


@never_cache
@requires(Act.VIEW_RECORDS)
def actions_page(request: HttpRequest) -> HttpResponse:
    """Every action not Closed, with the four counts of the board (REQ-523)."""
    lines = services.action_lines(_user(request).organisation)
    return render(
        request,
        "management_system/actions.html",
        {"lines": lines, "counts": services.action_counts(lines)},
    )


def _action_page(
    request: HttpRequest, action: Action, bound: dict[str, django_forms.Form]
) -> HttpResponse:
    return render(
        request,
        "management_system/action.html",
        {
            "action": action,
            "status": services.action_status(action),
            "done_form": bound.get("done_form") or forms.DoneForm(),
            "verify_form": bound.get("verify_form") or forms.DayForm(),
            **_may(request, Act.VERIFY_ACTION),
            "record_action": _user(request).may(Act.RECORD_ACTION)
            and action.owner.user_id == _user(request).pk,
            "message": _message(bound),
        },
        status=400 if bound else 200,
    )


@never_cache
@requires(Act.VIEW_RECORDS)
def action_page(request: HttpRequest, action_id: uuid.UUID) -> HttpResponse:
    """One action: where it comes from, its owner, and whether it is done and verified."""
    return _action_page(request, get_object_or_404(Action, pk=action_id), {})


@requires(Act.RECORD_ACTION)
@require_POST
def action_done(request: HttpRequest, action_id: uuid.UUID) -> HttpResponse:
    """Record an action done (REQ-520, REQ-522)."""
    action = get_object_or_404(Action, pk=action_id)
    if action.owner.user_id != _user(request).pk:
        raise ActionRefusedError(Act.RECORD_ACTION)
    return _send(
        request,
        forms.DoneForm,
        lambda data: services.record_done(action, on=data["on"], note=data["note"]),
        done=reverse("action", args=[action.id]),
        page=lambda req, bound: _action_page(req, action, bound),
        name="done_form",
    )


@requires(Act.VERIFY_ACTION)
@require_POST
def verify_action(request: HttpRequest, action_id: uuid.UUID) -> HttpResponse:
    """Verify an action done (REQ-521, REQ-522)."""
    action = get_object_or_404(Action, pk=action_id)
    user = _user(request)
    return _send(
        request,
        forms.DayForm,
        lambda data: services.verify_action(action, user=user, on=data["on"]),
        done=reverse("action", args=[action.id]),
        page=lambda req, bound: _action_page(req, action, bound),
        name="verify_form",
    )


# Compliance Monitoring (REQ-524 to REQ-531)

_SHOWN = {
    "open": findings.OPEN,
    "verify": findings.AWAITING_VERIFICATION,
    "closed": findings.CLOSED,
}


def _compliance_page(request: HttpRequest, bound: dict[str, django_forms.Form]) -> HttpResponse:
    organisation = _user(request).organisation
    cycle = services.current_cycle()
    audits = []
    if cycle is not None:
        audits = [
            services.audit_line(audit, services.today(), organisation.due_soon_days)
            for audit in cycle.audits.select_related("auditor", "responsible").prefetch_related(
                "findings"
            )
        ]
    lines = services.finding_lines()
    show = request.GET.get("show", "")
    shown = [line for line in lines if show not in _SHOWN or line.status.word == _SHOWN[show]]
    filters = [
        ("", "All", len(lines)),
        *(
            (key, word, sum(line.status.word == word for line in lines))
            for key, word in _SHOWN.items()
        ),
    ]
    return render(
        request,
        "management_system/compliance_monitoring.html",
        {
            "cycle": cycle,
            "audits": audits,
            "complete": sum(line.status == "Completed" for line in audits),
            "lines": shown,
            "open": sum(line.status.word != findings.CLOSED for line in lines),
            "level_1": sum(
                line.finding.level == findings.Level.LEVEL_1 and line.status.word != findings.CLOSED
                for line in lines
            ),
            "filters": filters,
            "show": show if show in _SHOWN else "",
            "levels": findings.LEVELS,
            "post": services.compliance_post(organisation),
            "cycle_form": bound.get("cycle_form") or forms.CycleForm(),
            "audit_form": bound.get("audit_form") or forms.AuditForm(),
            **_may(request, Act.RECORD_AUDIT_PROGRAMME),
            "message": _message(bound),
        },
        status=400 if bound else 200,
    )


@never_cache
@requires(Act.VIEW_RECORDS)
def compliance_monitoring(request: HttpRequest) -> HttpResponse:
    """The audit cycle, the findings and the audit programme (REQ-531)."""
    return _compliance_page(request, {})


@requires(Act.RECORD_AUDIT_PROGRAMME)
@require_POST
def add_audit_cycle(request: HttpRequest) -> HttpResponse:
    """Record an audit cycle (REQ-524)."""
    organisation = _user(request).organisation
    return _send(
        request,
        forms.CycleForm,
        lambda data: services.add_cycle(organisation=organisation, **data),
        done=reverse("compliance_monitoring"),
        page=_compliance_page,
        name="cycle_form",
    )


@requires(Act.RECORD_AUDIT_PROGRAMME)
@require_POST
def plan_audit(request: HttpRequest, cycle_id: uuid.UUID) -> HttpResponse:
    """Plan an audit in a cycle (REQ-524, REQ-525)."""
    cycle = get_object_or_404(AuditCycle, pk=cycle_id)
    return _send(
        request,
        forms.AuditForm,
        lambda data: services.plan_audit(cycle=cycle, **data),
        done=reverse("compliance_monitoring"),
        page=_compliance_page,
        name="audit_form",
    )


def _audit_page(
    request: HttpRequest, audit: Audit, bound: dict[str, django_forms.Form]
) -> HttpResponse:
    organisation = _user(request).organisation
    return render(
        request,
        "management_system/audit.html",
        {
            "line": services.audit_line(audit, services.today(), organisation.due_soon_days),
            "audit": audit,
            "complete_form": bound.get("complete_form") or forms.CompleteAuditForm(),
            "finding_form": bound.get("finding_form") or forms.FindingForm(),
            **_may(request, Act.RECORD_AUDIT_PROGRAMME, Act.RAISE_OR_VERIFY_FINDING),
            "message": _message(bound),
        },
        status=400 if bound else 200,
    )


@never_cache
@requires(Act.VIEW_RECORDS)
def audit_page(request: HttpRequest, audit_id: uuid.UUID) -> HttpResponse:
    """One audit: its area, auditor, completion and findings."""
    return _audit_page(request, get_object_or_404(Audit, pk=audit_id), {})


@requires(Act.RECORD_AUDIT_PROGRAMME)
@require_POST
def complete_audit(request: HttpRequest, audit_id: uuid.UUID) -> HttpResponse:
    """Record an audit completed (REQ-526)."""
    audit = get_object_or_404(Audit, pk=audit_id)
    return _send(
        request,
        forms.CompleteAuditForm,
        lambda data: services.complete_audit(audit, **data),
        done=reverse("audit", args=[audit.id]),
        page=lambda req, bound: _audit_page(req, audit, bound),
        name="complete_form",
    )


@requires(Act.RAISE_OR_VERIFY_FINDING)
@require_POST
def raise_finding(request: HttpRequest, audit_id: uuid.UUID) -> HttpResponse:
    """Raise a finding from an audit (REQ-527)."""
    audit = get_object_or_404(Audit, pk=audit_id)
    return _send(
        request,
        forms.FindingForm,
        lambda data: services.raise_finding(audit=audit, **data),
        done=reverse("audit", args=[audit.id]),
        page=lambda req, bound: _audit_page(req, audit, bound),
        name="finding_form",
    )


def _finding_page(
    request: HttpRequest, finding: Finding, bound: dict[str, django_forms.Form]
) -> HttpResponse:
    return render(
        request,
        "management_system/finding.html",
        {
            "finding": finding,
            "status": findings.status(finding, services.today()),
            "actions": [
                (action, services.action_status(action)) for action in finding.actions.all()
            ],
            "response_form": bound.get("response_form")
            or forms.ResponseForm(
                initial={
                    "root_cause": finding.root_cause,
                    "correction": finding.correction,
                    "corrective_action_plan": finding.corrective_action_plan,
                }
            ),
            "accept_form": bound.get("accept_form") or forms.DayForm(),
            "verify_form": bound.get("verify_form") or forms.DayForm(),
            "action_form": bound.get("action_form") or forms.ActionForm(),
            "post": services.compliance_post(_user(request).organisation),
            "record_finding_response": _user(request).may(Act.RECORD_FINDING_RESPONSE)
            and finding.owner.user_id == _user(request).pk,
            **_may(request, Act.RAISE_OR_VERIFY_FINDING, Act.RECORD_ACTION),
            "message": _message(bound),
        },
        status=400 if bound else 200,
    )


@never_cache
@requires(Act.VIEW_RECORDS)
def finding_page(request: HttpRequest, finding_id: uuid.UUID) -> HttpResponse:
    """One finding: its root cause, correction, plan, actions and verification."""
    return _finding_page(request, get_object_or_404(Finding, pk=finding_id), {})


def _finding_post(
    request: HttpRequest,
    finding_id: uuid.UUID,
    form_class: type[django_forms.Form],
    name: str,
    handle: Callable[[Finding, dict[str, Any]], object],
) -> HttpResponse:
    finding = get_object_or_404(Finding, pk=finding_id)
    return _send(
        request,
        form_class,
        lambda data: handle(finding, data),
        done=reverse("finding", args=[finding.id]),
        page=lambda req, bound: _finding_page(req, finding, bound),
        name=name,
    )


@requires(Act.RECORD_FINDING_RESPONSE)
@require_POST
def finding_response(request: HttpRequest, finding_id: uuid.UUID) -> HttpResponse:
    """Record the root cause, correction and corrective action plan (REQ-528)."""
    finding = get_object_or_404(Finding, pk=finding_id)
    if finding.owner.user_id != _user(request).pk:
        raise ActionRefusedError(Act.RECORD_FINDING_RESPONSE)
    return _finding_post(
        request,
        finding_id,
        forms.ResponseForm,
        "response_form",
        lambda finding, data: services.record_response(finding, **data),
    )


@requires(Act.RAISE_OR_VERIFY_FINDING)
@require_POST
def accept_finding_plan(request: HttpRequest, finding_id: uuid.UUID) -> HttpResponse:
    """Record the corrective action plan accepted (REQ-528)."""
    return _finding_post(
        request,
        finding_id,
        forms.DayForm,
        "accept_form",
        lambda finding, data: services.accept_plan(finding, on=data["on"]),
    )


@requires(Act.RAISE_OR_VERIFY_FINDING)
@require_POST
def verify_finding(request: HttpRequest, finding_id: uuid.UUID) -> HttpResponse:
    """Close a finding by verification (REQ-529)."""
    user = _user(request)
    return _finding_post(
        request,
        finding_id,
        forms.DayForm,
        "verify_form",
        lambda finding, data: services.verify_finding(
            finding, by=services.person_of(user), on=data["on"]
        ),
    )


@requires(Act.RECORD_ACTION)
@require_POST
def add_finding_action(request: HttpRequest, finding_id: uuid.UUID) -> HttpResponse:
    """Add an action to a finding (REQ-520)."""
    organisation = _user(request).organisation
    return _finding_post(
        request,
        finding_id,
        forms.ActionForm,
        "action_form",
        lambda finding, data: services.add_action(
            organisation=organisation, finding=finding, **data
        ),
    )
