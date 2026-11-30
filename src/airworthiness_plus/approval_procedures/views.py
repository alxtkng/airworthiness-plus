"""Pages of the Part-CAMO and Part-145 procedures (REQ-740 to REQ-779).

Each page is for an organisation holding the approval its procedure belongs to, as its
item of the sidebar is shown only to one. Another organisation is refused, and the refusal
is entered in the access log like any other.
"""

from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import ActionRefusedError, requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.approval_procedures import exposition, services
from airworthiness_plus.approval_procedures.forms import (
    ConcessionForm,
    ConcessionStepForm,
    EngineeringDesignForm,
    EngineeringDesignStepForm,
    ExternalTeamForm,
    InaccuracyFollowUpForm,
    InaccuracyForm,
)
from airworthiness_plus.approval_procedures.models import (
    Concession,
    DataInaccuracy,
    EngineeringDesign,
    ExternalTeam,
)
from airworthiness_plus.organisations.models import ApprovalType


def _access(request: HttpRequest, action: Action, kind: ApprovalType) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    if not services.held_now(user.organisation, kind):
        raise ActionRefusedError(action)
    return user


def _form(request: HttpRequest, form: Any, title: str, **extra: Any) -> HttpResponse:
    return render(request, "approval_procedures/form.html", {"form": form, "title": title, **extra})


@never_cache
@requires(Action.VIEW_RECORDS)
def data_inaccuracies(request: HttpRequest) -> HttpResponse:
    """List every report of maintenance data found wrong, and where each stands (REQ-743)."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_145)
    return render(
        request,
        "approval_procedures/inaccuracies.html",
        {
            "lines": services.inaccuracies(user.organisation),
            "may_report": user.may(Action.REPORT_DATA_INACCURACY),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def data_inaccuracy(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Show one report, its notification to the author and the clarification (REQ-742)."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_145)
    report = get_object_or_404(
        DataInaccuracy.objects.select_related("data_set", "package"), pk=report_id
    )
    status = services.inaccuracy_status(report)
    return render(
        request,
        "approval_procedures/inaccuracy.html",
        {
            "report": report,
            "status": status,
            "follow_ups": report.follow_ups.all(),
            "may_follow_up": user.may(Action.FOLLOW_UP_DATA_INACCURACY)
            and status != "Clarified by the Author",
        },
    )


@never_cache
@requires(Action.REPORT_DATA_INACCURACY)
@require_http_methods(["GET", "POST"])
def report_data_inaccuracy(request: HttpRequest) -> HttpResponse:
    """Record maintenance data found inaccurate, incomplete or ambiguous (REQ-741)."""
    user = _access(request, Action.REPORT_DATA_INACCURACY, ApprovalType.PART_145)
    form = InaccuracyForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            report = services.report_inaccuracy(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("data_inaccuracy", report_id=report.id)
    return _form(request, form, "Report a Data Inaccuracy")


@never_cache
@requires(Action.FOLLOW_UP_DATA_INACCURACY)
@require_http_methods(["GET", "POST"])
def follow_up_data_inaccuracy(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Record that the author was told, or that the author clarified the data (REQ-742)."""
    user = _access(request, Action.FOLLOW_UP_DATA_INACCURACY, ApprovalType.PART_145)
    report = get_object_or_404(DataInaccuracy, pk=report_id)
    form = InaccuracyFollowUpForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            services.follow_up_inaccuracy(report, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("data_inaccuracy", report_id=report.id)
    return _form(request, form, "Record a Follow-Up", record=report)


@never_cache
@requires(Action.VIEW_RECORDS)
def external_teams(request: HttpRequest) -> HttpResponse:
    """List external working team agreements (REQ-746)."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_145)
    return render(
        request,
        "approval_procedures/external_teams.html",
        {
            "records": ExternalTeam.objects.filter(organisation=user.organisation),
            "may_record": user.may(Action.RECORD_EXTERNAL_TEAM),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def external_team(request: HttpRequest, record_id: UUID) -> HttpResponse:
    """Read the hazard controls and release responsibilities agreed for this visit."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_145)
    record = get_object_or_404(ExternalTeam, organisation=user.organisation, pk=record_id)
    return render(request, "approval_procedures/external_team.html", {"record": record})


@never_cache
@requires(Action.RECORD_EXTERNAL_TEAM)
@require_http_methods(["GET", "POST"])
def record_external_team(request: HttpRequest) -> HttpResponse:
    """Record the external working team's agreement (REQ-746)."""
    user = _access(request, Action.RECORD_EXTERNAL_TEAM, ApprovalType.PART_145)
    form = ExternalTeamForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            record = services.record_external_team(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("external_team", record_id=record.pk)
    return _form(request, form, "Record an External Working Team")


@never_cache
@requires(Action.VIEW_RECORDS)
def concessions(request: HttpRequest) -> HttpResponse:
    """List concessions and their current status (REQ-747)."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_145)
    records = Concession.objects.filter(organisation=user.organisation).prefetch_related("steps")
    return render(
        request,
        "approval_procedures/concessions.html",
        {
            "lines": [(record, services.concession_status(record)) for record in records],
            "may_record": user.may(Action.RECORD_CONCESSION),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def concession(request: HttpRequest, record_id: UUID) -> HttpResponse:
    """Read the record together with each named decision and its evidence."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_145)
    record = get_object_or_404(
        Concession.objects.prefetch_related("steps"), organisation=user.organisation, pk=record_id
    )
    return render(
        request,
        "approval_procedures/concession.html",
        {
            "record": record,
            "status": services.concession_status(record),
            "may_progress": user.may(Action.PROGRESS_CONCESSION)
            and bool(services.concession_next(record)),
        },
    )


@never_cache
@requires(Action.RECORD_CONCESSION)
@require_http_methods(["GET", "POST"])
def record_concession(request: HttpRequest) -> HttpResponse:
    """Record a Concession Request (REQ-747)."""
    user = _access(request, Action.RECORD_CONCESSION, ApprovalType.PART_145)
    form = ConcessionForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            record = services.record_concession(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("concession", record_id=record.pk)
    return _form(request, form, "Record a Concession Request")


@never_cache
@requires(Action.PROGRESS_CONCESSION)
@require_http_methods(["GET", "POST"])
def progress_concession(request: HttpRequest, record_id: UUID) -> HttpResponse:
    """Record Concession Progress (REQ-747)."""
    user = _access(request, Action.PROGRESS_CONCESSION, ApprovalType.PART_145)
    record = get_object_or_404(Concession, organisation=user.organisation, pk=record_id)
    form = ConcessionStepForm(
        request.POST if request.method == "POST" else None,
        organisation=user.organisation,
        case=record,
    )
    if request.method == "POST" and form.is_valid():
        try:
            services.progress_concession(record, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("concession", record_id=record.pk)
    return _form(request, form, "Record Concession Progress", record=record)


@never_cache
@requires(Action.VIEW_RECORDS)
def designs(request: HttpRequest) -> HttpResponse:
    """List modification and repair designs and their current status (REQ-748)."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_CAMO)
    records = EngineeringDesign.objects.filter(organisation=user.organisation).prefetch_related(
        "steps"
    )
    return render(
        request,
        "approval_procedures/designs.html",
        {
            "lines": [(record, services.design_status(record)) for record in records],
            "may_record": user.may(Action.RECORD_DESIGN),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def design(request: HttpRequest, record_id: UUID) -> HttpResponse:
    """Read the record together with each named decision and its evidence."""
    user = _access(request, Action.VIEW_RECORDS, ApprovalType.PART_CAMO)
    record = get_object_or_404(
        EngineeringDesign.objects.prefetch_related("steps"),
        organisation=user.organisation,
        pk=record_id,
    )
    return render(
        request,
        "approval_procedures/design.html",
        {
            "record": record,
            "status": services.design_status(record),
            "may_progress": user.may(Action.PROGRESS_DESIGN) and bool(services.design_next(record)),
        },
    )


@never_cache
@requires(Action.RECORD_DESIGN)
@require_http_methods(["GET", "POST"])
def record_design(request: HttpRequest) -> HttpResponse:
    """Record a Modification or Repair Design (REQ-748)."""
    user = _access(request, Action.RECORD_DESIGN, ApprovalType.PART_CAMO)
    form = EngineeringDesignForm(
        request.POST if request.method == "POST" else None, organisation=user.organisation
    )
    if request.method == "POST" and form.is_valid():
        try:
            record = services.record_design(user.organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("design", record_id=record.pk)
    return _form(request, form, "Record a Modification or Repair Design")


@never_cache
@requires(Action.PROGRESS_DESIGN)
@require_http_methods(["GET", "POST"])
def progress_design(request: HttpRequest, record_id: UUID) -> HttpResponse:
    """Record Design Progress (REQ-748)."""
    user = _access(request, Action.PROGRESS_DESIGN, ApprovalType.PART_CAMO)
    record = get_object_or_404(EngineeringDesign, organisation=user.organisation, pk=record_id)
    form = EngineeringDesignStepForm(
        request.POST if request.method == "POST" else None,
        organisation=user.organisation,
        case=record,
    )
    if request.method == "POST" and form.is_valid():
        try:
            services.progress_design(record, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("design", record_id=record.pk)
    return _form(request, form, "Record Design Progress", record=record)


@never_cache
@requires(Action.VIEW_RECORDS)
def procedures_by_approval(request: HttpRequest) -> HttpResponse:
    """Show the exposition chapters covered by these procedures for approvals held (REQ-740)."""
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by requires
    sections = [
        (kind.label, exposition.chapters_for(kind))
        for kind in (ApprovalType.PART_CAMO, ApprovalType.PART_145)
        if services.held_now(user.organisation, kind)
    ]
    if not sections:
        raise ActionRefusedError(Action.VIEW_RECORDS)
    return render(request, "approval_procedures/chapters.html", {"sections": sections})
