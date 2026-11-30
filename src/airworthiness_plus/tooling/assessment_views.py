"""Alternative Tooling and Tooling Need Evaluations, tabs of Tools and Equipment."""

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
from airworthiness_plus.logistics.services import maintenance_approvals
from airworthiness_plus.tooling import assessments
from airworthiness_plus.tooling.assessment_forms import (
    AssessmentForm,
    DecisionForm,
    EvaluationForm,
    NeedForm,
    StepForm,
)
from airworthiness_plus.tooling.assessment_models import (
    STEPS,
    AlternativeToolAssessment,
    ToolingEvaluation,
)


def _access(request: HttpRequest, action: Action) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    if not maintenance_approvals(user.organisation, aircraft_services.today()):
        raise ActionRefusedError(action)
    return user


def _form(request: HttpRequest, form: Any, title: str, **extra: Any) -> HttpResponse:
    return render(request, "tooling/assessment_form.html", {"form": form, "title": title, **extra})


@never_cache
@requires(Action.VIEW_RECORDS)
def alternative_tooling(request: HttpRequest) -> HttpResponse:
    """List the assessments of alternative tools (REQ-464)."""
    user = _access(request, Action.VIEW_RECORDS)
    today = aircraft_services.today()
    rows = []
    for assessment in AlternativeToolAssessment.objects.filter(
        organisation=user.organisation
    ).select_related("approval", "decision"):
        rows.append(
            (
                assessment,
                assessments.assessment_status(assessment),
                assessments.notice(assessment, today, user.organisation.due_soon_days),
            )
        )
    return render(
        request,
        "tooling/alternatives.html",
        {"rows": rows, "may_record": user.may(Action.RECORD_TOOLING_ASSESSMENT)},
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def alternative_tool(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Show one assessment, each step and its evidence (REQ-464, REQ-465)."""
    user = _access(request, Action.VIEW_RECORDS)
    assessment = get_object_or_404(
        AlternativeToolAssessment.objects.select_related("approval"), pk=assessment_id
    )
    done = assessments.recorded_steps(assessment)
    steps = [
        (assessments.step_label(step, assessment.approval.approval), done.get(step))
        for step in STEPS
    ]
    decision = getattr(assessment, "decision", None)
    return render(
        request,
        "tooling/alternative.html",
        {
            "assessment": assessment,
            "steps": steps,
            "status": assessments.assessment_status(assessment),
            "decision": decision,
            "notice": assessments.notice(
                assessment, aircraft_services.today(), user.organisation.due_soon_days
            ),
            "next_step": assessments.next_step(assessment),
            "may_record": user.may(Action.RECORD_TOOLING_ASSESSMENT) and decision is None,
        },
    )


@never_cache
@requires(Action.RECORD_TOOLING_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def start_alternative(request: HttpRequest) -> HttpResponse:
    """Start the assessment of an alternative tool (REQ-464)."""
    user = _access(request, Action.RECORD_TOOLING_ASSESSMENT)
    form = AssessmentForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            assessment = assessments.start(user.organisation, **form.cleaned_data)
        except assessments.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("alternative_tool", assessment_id=assessment.id)
    return _form(request, form, "Start an Assessment")


@never_cache
@requires(Action.RECORD_TOOLING_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def alternative_step(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Record the next step of an assessment with its evidence (REQ-464)."""
    user = _access(request, Action.RECORD_TOOLING_ASSESSMENT)
    assessment = get_object_or_404(
        AlternativeToolAssessment.objects.select_related("approval"), pk=assessment_id
    )
    form = StepForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            assessments.record_step(assessment, **form.cleaned_data)
        except assessments.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("alternative_tool", assessment_id=assessment.id)
    step = assessments.next_step(assessment)
    label = assessments.step_label(step, assessment.approval.approval) if step else ""
    return _form(request, form, "Record a Step", assessment=assessment, step=label)


@never_cache
@requires(Action.RECORD_TOOLING_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def alternative_decision(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Release the alternative for use, or reject it (REQ-465)."""
    _access(request, Action.RECORD_TOOLING_ASSESSMENT)
    assessment = get_object_or_404(
        AlternativeToolAssessment.objects.select_related("approval"), pk=assessment_id
    )
    form = DecisionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            assessments.decide(assessment, **form.cleaned_data)
        except assessments.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("alternative_tool", assessment_id=assessment.id)
    return _form(request, form, "Record the Decision", assessment=assessment)


@never_cache
@requires(Action.VIEW_RECORDS)
def tooling_needs(request: HttpRequest) -> HttpResponse:
    """Show each type rating and how the tools its tasks need are met (REQ-466, REQ-467)."""
    user = _access(request, Action.VIEW_RECORDS)
    today = aircraft_services.today()
    return render(
        request,
        "tooling/needs.html",
        {
            "types": assessments.by_type_rating(user.organisation, today),
            "availability_on": today,
            "may_record": user.may(Action.RECORD_TOOLING_ASSESSMENT),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def tooling_evaluation(request: HttpRequest, evaluation_id: UUID) -> HttpResponse:
    """Show one evaluation and each task's tool (REQ-466)."""
    user = _access(request, Action.VIEW_RECORDS)
    evaluation = get_object_or_404(
        ToolingEvaluation.objects.select_related("approval"), pk=evaluation_id
    )
    today = aircraft_services.today()
    lines = [
        assessments.need_line(need, today, user.organisation.due_soon_days)
        for need in evaluation.needs.select_related("tool", "assessment")
    ]
    current = assessments.current_evaluation(user.organisation, evaluation.type_rating)
    return render(
        request,
        "tooling/evaluation.html",
        {
            "evaluation": evaluation,
            "availability_on": today,
            "lines": lines,
            "current": current == evaluation,
            "may_record": user.may(Action.RECORD_TOOLING_ASSESSMENT) and current == evaluation,
        },
    )


@never_cache
@requires(Action.RECORD_TOOLING_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def start_evaluation(request: HttpRequest) -> HttpResponse:
    """Start an evaluation of the tools a type rating needs (REQ-466)."""
    user = _access(request, Action.RECORD_TOOLING_ASSESSMENT)
    initial = {"type_rating": request.GET.get("type_rating", "")[:200]}
    form = EvaluationForm(
        request.POST if request.method == "POST" else None,
        organisation=user.organisation,
        initial=initial,
    )
    if request.method == "POST" and form.is_valid():
        try:
            evaluation = assessments.evaluate(user.organisation, **form.cleaned_data)
        except assessments.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("tooling_evaluation", evaluation_id=evaluation.id)
    return _form(request, form, "Start an Evaluation")


@never_cache
@requires(Action.RECORD_TOOLING_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def add_tooling_need(request: HttpRequest, evaluation_id: UUID) -> HttpResponse:
    """Add a task, its tool and how it is met to an evaluation (REQ-466)."""
    user = _access(request, Action.RECORD_TOOLING_ASSESSMENT)
    evaluation = get_object_or_404(ToolingEvaluation, pk=evaluation_id)
    form = NeedForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            assessments.add_need(evaluation, **form.cleaned_data)
        except assessments.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("tooling_evaluation", evaluation_id=evaluation.id)
    return _form(request, form, "Add a Task", evaluation=evaluation)
