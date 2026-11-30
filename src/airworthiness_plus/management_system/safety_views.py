"""Safety reports. The database scopes original submissions independently of the views."""

from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.permissions import signed_in_user as _user
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.management_system import safety
from airworthiness_plus.management_system.models import SafetyReport, SafetySubmission
from airworthiness_plus.management_system.report_forms import (
    SafetyAssessmentForm,
    SafetyFeedbackForm,
    SafetyIssueForm,
)


@never_cache
@requires(Action.VIEW_RECORDS)
def register(request: HttpRequest) -> HttpResponse:
    """List public receipts and de-identified safety assessments."""
    reports = SafetyReport.objects.select_related("hazard")
    pending = reports.filter(assessed_on__isnull=True).count()
    feedback = reports.filter(assessed_on__isnull=False, feedback_on__isnull=True).count()
    selected = request.GET.get("show", "")
    if selected == "pending":
        reports = reports.filter(assessed_on__isnull=True)
    elif selected == "hazard":
        reports = reports.filter(hazard__isnull=False)
    elif selected == "closed":
        reports = reports.filter(assessed_on__isnull=False, hazard__isnull=True)
    return render(
        request,
        "management_system/safety_reports.html",
        {
            "reports": reports,
            "pending": pending,
            "feedback": feedback,
            "may_report": _user(request).may(Action.REPORT_SAFETY_ISSUE),
        },
    )


@never_cache
@requires(Action.REPORT_SAFETY_ISSUE)
@require_http_methods(["GET", "POST"])
def report_issue(request: HttpRequest) -> HttpResponse:
    """Submit a confidential safety issue."""
    form = SafetyIssueForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        return redirect("safety_report", safety.submit(form.cleaned_data))
    mine = SafetyReport.objects.filter(submission__reporter=_user(request))
    return render(
        request,
        "management_system/report_issue.html",
        {"form": form, "mine": mine},
        status=400 if form.is_bound else 200,
    )


def _page(
    request: HttpRequest,
    report: SafetyReport,
    assessment: SafetyAssessmentForm | None = None,
    feedback: SafetyFeedbackForm | None = None,
) -> HttpResponse:
    original = SafetySubmission.objects.select_related("aircraft").filter(report=report).first()
    return render(
        request,
        "management_system/safety_report.html",
        {
            "report": report,
            "original": original,
            "may_assess": _user(request).may(Action.ASSESS_SAFETY_REPORT),
            "assessment": assessment or SafetyAssessmentForm(),
            "feedback": feedback or SafetyFeedbackForm(),
        },
        status=400 if assessment or feedback else 200,
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def detail(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Show the receipt, its assessment and any permitted original submission."""
    return _page(request, get_object_or_404(SafetyReport, pk=report_id))


@never_cache
@requires(Action.ASSESS_SAFETY_REPORT)
@require_POST
def assess(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Assess a safety report and record its de-identified outcome."""
    report = get_object_or_404(SafetyReport, pk=report_id)
    form = SafetyAssessmentForm(request.POST)
    if form.is_valid():
        try:
            safety.assess(report, **form.cleaned_data)
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            return redirect("safety_report", report.pk)
    return _page(request, report, assessment=form)


@never_cache
@requires(Action.ASSESS_SAFETY_REPORT)
@require_POST
def give_feedback(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Record private feedback given to the reporter."""
    report = get_object_or_404(SafetyReport, pk=report_id)
    form = SafetyFeedbackForm(request.POST)
    if form.is_valid():
        try:
            safety.record_feedback(report, **form.cleaned_data)
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            return redirect("safety_report", report.pk)
    return _page(request, report, feedback=form)
