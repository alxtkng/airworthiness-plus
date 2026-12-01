"""Views for Compliance Monitoring (REQ-420 to REQ-425)."""

from datetime import date
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.compliance import services
from airworthiness_plus.compliance.forms import (
    AuditEngagementForm,
    AuditReportForm,
    CompleteAuditForm,
    ControlClauseLinkForm,
    ControlForm,
    EvidenceArtefactForm,
    PlanAuditForm,
    RaiseFindingForm,
    UpdateFindingForm,
    VerifyFindingForm,
    WorkpaperForm,
)
from airworthiness_plus.compliance.models import (
    AccountableManagerReview,
    AuditEngagement,
    AuditItem,
    AuditScope,
    AuditType,
    AuditUniverseItem,
    Control,
    Finding,
    FindingLevel,
    FindingStatus,
    Workpaper,
)


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


def _build_gantt_rows(
    audits: list[services.AuditLine], *, year: int, scope: str
) -> list[dict[str, object]]:
    """Build 12-month Gantt rows for Vertical or Horizontal audits in a given year."""
    rows: list[dict[str, object]] = []
    for line in audits:
        audit = line.audit
        if audit.audit_scope != scope or audit.planned_on.year != year:
            continue
        if audit.completed_on is not None:
            block_cls = "block-done"
        elif line.status_text.startswith("Overdue"):
            block_cls = "block-stop"
        elif line.status_text.startswith("Due"):
            block_cls = "block-active"
        else:
            block_cls = "block-planned"
        months = [block_cls if month == audit.planned_on.month else "" for month in range(1, 13)]
        rows.append({"line": line, "months": months})
    return rows


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def compliance_monitoring(request: HttpRequest) -> HttpResponse:
    """Overview of Compliance Monitoring: audit programme, matrix, AM feedback, and findings."""
    user = _user(request)
    org = user.organisation
    may_manage = user.may(Action.MANAGE_COMPLIANCE_MONITORING)
    as_of = services.today()

    if request.method == "POST":
        if not may_manage:
            return HttpResponse(status=403)
        form_kind = request.POST.get("form_kind", "")
        if form_kind == "add_audit":
            area = request.POST.get("area", "").strip()
            scope = request.POST.get("audit_scope", AuditScope.VERTICAL)
            month = int(request.POST.get("month", as_of.month))
            year_val = int(request.POST.get("year", as_of.year))
            auditor = request.POST.get("auditor", "Independent Auditor").strip()
            if area and 1 <= month <= 12:
                services.plan_audit(
                    org,
                    area=area,
                    audit_type=AuditType.PLANNED,
                    planned_on=date(year_val, month, 1),
                    auditor=auditor or "Independent Auditor",
                    audit_scope=scope,
                )
            return redirect("compliance_monitoring")
        if form_kind == "add_am_review":
            review_date_raw = request.POST.get("review_date", "")
            review_date = date.fromisoformat(review_date_raw) if review_date_raw else as_of
            services.add_accountable_manager_review(
                org,
                review_date=review_date,
                period_covered=request.POST.get("period_covered", ""),
                cm_manager=request.POST.get("cm_manager", "Compliance Monitoring Manager"),
                accountable_manager=request.POST.get("accountable_manager", "Accountable Manager"),
                summary=request.POST.get("summary", ""),
                signed_off=True,
            )
            return redirect(f"{request.path}?tab=feedback")

    tab = request.GET.get("tab", "programme")
    if tab not in ("programme", "findings", "reports", "feedback"):
        tab = "programme"

    view = request.GET.get("view", "all")
    if view not in ("all", "open", "closed"):
        view = "all"

    try:
        year = int(request.GET.get("year", as_of.year))
    except ValueError:
        year = as_of.year

    audits = services.audit_programme_lines(org)
    findings = services.finding_lines(org, view=view)
    all_findings = list(Finding.objects.filter(organisation=org))
    open_count = sum(
        1
        for f in all_findings
        if f.status
        in (FindingStatus.OPEN, FindingStatus.EXTENDED, FindingStatus.AWAITING_VERIFICATION)
    )
    level_1_open = sum(
        1
        for f in all_findings
        if f.level == FindingLevel.LEVEL_1 and f.status != FindingStatus.CLOSED
    )
    audits_done = sum(1 for line in audits if line.audit.completed_on is not None)

    vertical_rows = _build_gantt_rows(audits, year=year, scope=AuditScope.VERTICAL)
    horizontal_rows = _build_gantt_rows(audits, year=year, scope=AuditScope.HORIZONTAL)

    escalated_findings = [
        line
        for line in services.finding_lines(org, view="open")
        if line.finding.level == FindingLevel.LEVEL_1 or line.status_text.startswith("Overdue")
    ]
    am_reviews = list(AccountableManagerReview.objects.filter(organisation=org))
    am_check = services.accountable_manager_check_status(org)
    engagements = list(
        AuditEngagement.objects.filter(organisation=org, superseded_by__isnull=True).select_related(
            "audit_item", "audit_report"
        )
    )

    return render(
        request,
        "compliance/overview.html",
        {
            "tab": tab,
            "year": year,
            "year_choices": [as_of.year - 1, as_of.year, as_of.year + 1],
            "months": [
                (1, "Jan"),
                (2, "Feb"),
                (3, "Mar"),
                (4, "Apr"),
                (5, "May"),
                (6, "Jun"),
                (7, "Jul"),
                (8, "Aug"),
                (9, "Sep"),
                (10, "Oct"),
                (11, "Nov"),
                (12, "Dec"),
            ],
            "audits": audits,
            "vertical_rows": vertical_rows,
            "horizontal_rows": horizontal_rows,
            "audits_done": audits_done,
            "audits_total": len(audits),
            "findings": findings,
            "open_count": open_count,
            "level_1_open": level_1_open,
            "view": view,
            "escalated_findings": escalated_findings,
            "am_reviews": am_reviews,
            "am_check": am_check,
            "engagements": engagements,
            "may_manage": may_manage,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.MANAGE_COMPLIANCE_MONITORING)
def plan_audit(request: HttpRequest) -> HttpResponse:
    """Add an audit to the Compliance Monitoring audit programme."""
    user = _user(request)
    if request.method == "POST":
        form = PlanAuditForm(request.POST)
        if form.is_valid():
            try:
                services.plan_audit(
                    user.organisation,
                    area=form.cleaned_data["area"],
                    audit_type=form.cleaned_data["audit_type"],
                    planned_on=form.cleaned_data["planned_on"],
                    auditor=form.cleaned_data["auditor"],
                )
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("compliance_monitoring")
    else:
        form = PlanAuditForm(initial={"planned_on": services.today()})
    return render(request, "compliance/plan_audit.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.MANAGE_COMPLIANCE_MONITORING)
def complete_audit(request: HttpRequest, audit_id: UUID) -> HttpResponse:
    """Record completion of an audit in the programme."""
    user = _user(request)
    audit = get_object_or_404(AuditItem, id=audit_id, organisation=user.organisation)
    if request.method == "POST":
        form = CompleteAuditForm(request.POST)
        if form.is_valid():
            try:
                services.complete_audit(audit, completed_on=form.cleaned_data["completed_on"])
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("compliance_monitoring")
    else:
        form = CompleteAuditForm(initial={"completed_on": services.today()})
    return render(request, "compliance/complete_audit.html", {"audit": audit, "form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.MANAGE_COMPLIANCE_MONITORING)
def raise_finding(request: HttpRequest) -> HttpResponse:
    """Raise a Level 1 or Level 2 compliance finding."""
    user = _user(request)
    if request.method == "POST":
        form = RaiseFindingForm(request.POST, organisation=user.organisation)
        if form.is_valid():
            try:
                finding = services.raise_finding(
                    user.organisation,
                    reference=form.cleaned_data["reference"],
                    title=form.cleaned_data["title"],
                    regulation=form.cleaned_data["regulation"],
                    level=form.cleaned_data["level"],
                    risk_tier=form.cleaned_data["risk_tier"] or "Low",
                    raised_on=form.cleaned_data["raised_on"],
                    owner=form.cleaned_data["owner"],
                    due_on=form.cleaned_data["due_on"],
                    audit_item=form.cleaned_data["audit_item"],
                    source=form.cleaned_data["source"],
                    immediate_action=form.cleaned_data["immediate_action"],
                )
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("compliance_finding", finding_id=finding.id)
    else:
        form = RaiseFindingForm(
            organisation=user.organisation,
            initial={"raised_on": services.today()},
        )
    return render(request, "compliance/raise_finding.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def finding_detail(request: HttpRequest, finding_id: UUID) -> HttpResponse:
    """View a compliance finding and, if permitted and open, update its response."""
    user = _user(request)
    finding = get_object_or_404(Finding, id=finding_id, organisation=user.organisation)
    may_manage = user.may(Action.MANAGE_COMPLIANCE_MONITORING)

    if request.method == "POST":
        if not may_manage:
            return HttpResponse(status=403)
        form = UpdateFindingForm(request.POST)
        if form.is_valid():
            try:
                services.update_finding_response(
                    finding,
                    root_cause=form.cleaned_data["root_cause"],
                    immediate_action=form.cleaned_data["immediate_action"],
                    corrective_action_plan=form.cleaned_data["corrective_action_plan"],
                    plan_accepted_on=form.cleaned_data["plan_accepted_on"],
                    action_submitted_on=form.cleaned_data["action_submitted_on"],
                    due_on=form.cleaned_data["due_on"],
                )
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("compliance_finding", finding_id=finding.id)
    else:
        form = UpdateFindingForm(
            initial={
                "root_cause": finding.root_cause,
                "immediate_action": finding.immediate_action,
                "corrective_action_plan": finding.corrective_action_plan,
                "due_on": finding.due_on,
                "plan_accepted_on": finding.plan_accepted_on,
                "action_submitted_on": finding.action_submitted_on,
            }
        )

    return render(
        request,
        "compliance/finding.html",
        {
            "finding": finding,
            "form": form,
            "may_manage": may_manage,
            "is_closed": finding.status == FindingStatus.CLOSED,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.MANAGE_COMPLIANCE_MONITORING)
def verify_finding(request: HttpRequest, finding_id: UUID) -> HttpResponse:
    """Verify corrective action and close a compliance finding."""
    user = _user(request)
    finding = get_object_or_404(Finding, id=finding_id, organisation=user.organisation)
    if request.method == "POST":
        form = VerifyFindingForm(request.POST)
        if form.is_valid():
            try:
                services.verify_and_close_finding(
                    finding,
                    verified_on=form.cleaned_data["verified_on"],
                    verified_by=form.cleaned_data["verified_by"],
                    verification_notes=form.cleaned_data["verification_notes"],
                )
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("compliance_finding", finding_id=finding.id)
    else:
        form = VerifyFindingForm(
            initial={"verified_on": services.today(), "verified_by": user.full_name}
        )
    return render(request, "compliance/verify_finding.html", {"finding": finding, "form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def compliance_controls(request: HttpRequest) -> HttpResponse:
    """List internal controls with linked clauses and hazards; add or link controls."""
    user = _user(request)
    org = user.organisation
    may_manage = user.may(Action.MANAGE_CONTROLS_AND_CLAUSES)

    control_form = ControlForm()
    link_form = ControlClauseLinkForm(organisation=org)

    if request.method == "POST":
        if not may_manage:
            return HttpResponse(status=403)
        action = request.POST.get("action", "add_control")
        if action == "link_clause":
            link_form = ControlClauseLinkForm(request.POST, organisation=org)
            if link_form.is_valid():
                try:
                    services.link_control_to_clause(
                        link_form.cleaned_data["control"],
                        link_form.cleaned_data["clause"],
                    )
                except services.RefusedError as error:
                    link_form.add_error(None, str(error))
                else:
                    return redirect("compliance_controls")
        else:
            control_form = ControlForm(request.POST)
            if control_form.is_valid():
                try:
                    services.add_control(
                        org,
                        reference=control_form.cleaned_data["reference"],
                        title=control_form.cleaned_data["title"],
                        control_type=control_form.cleaned_data["control_type"],
                        owner=control_form.cleaned_data["owner"],
                        description=control_form.cleaned_data["description"],
                    )
                except services.RefusedError as error:
                    control_form.add_error(None, str(error))
                else:
                    return redirect("compliance_controls")

    controls = (
        Control.objects.filter(organisation=org, superseded_by__isnull=True)
        .prefetch_related("clause_links__clause", "hazard_links__hazard")
        .order_by("reference", "id")
    )

    return render(
        request,
        "compliance/controls.html",
        {
            "controls": controls,
            "control_form": control_form,
            "link_form": link_form,
            "may_manage": may_manage,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def compliance_engagements(request: HttpRequest) -> HttpResponse:
    """List the audit universe and audit engagements; start a new engagement."""
    user = _user(request)
    org = user.organisation
    may_execute = user.may(Action.EXECUTE_AUDIT_ENGAGEMENT)

    if request.method == "POST":
        if not may_execute:
            return HttpResponse(status=403)
        form = AuditEngagementForm(request.POST)
        if form.is_valid():
            try:
                engagement = services.start_audit_engagement(
                    org,
                    reference=form.cleaned_data["reference"],
                    title=form.cleaned_data["title"],
                    lead_auditor=form.cleaned_data["lead_auditor"],
                    planned_start=form.cleaned_data["planned_start"],
                    planned_end=form.cleaned_data["planned_end"],
                    scope=form.cleaned_data["scope"],
                )
            except services.RefusedError as error:
                form.add_error(None, str(error))
            else:
                return redirect("compliance_engagement_detail", engagement_id=engagement.id)
    else:
        today_date = services.today()
        form = AuditEngagementForm(
            initial={
                "planned_start": today_date,
                "planned_end": today_date,
                "lead_auditor": user.full_name,
            }
        )

    universe_items = AuditUniverseItem.objects.filter(organisation=org, superseded_by__isnull=True)
    engagements = AuditEngagement.objects.filter(organisation=org, superseded_by__isnull=True)

    return render(
        request,
        "compliance/engagements.html",
        {
            "universe_items": universe_items,
            "engagements": engagements,
            "form": form,
            "may_execute": may_execute,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def compliance_engagement_detail(request: HttpRequest, engagement_id: UUID) -> HttpResponse:
    """View an audit engagement, workpapers, and evidence drawers; add workpapers or evidence."""
    user = _user(request)
    org = user.organisation
    engagement = get_object_or_404(AuditEngagement, id=engagement_id, organisation=org)
    may_execute = user.may(Action.EXECUTE_AUDIT_ENGAGEMENT)

    today_date = services.today()
    audit_report = services.get_or_init_audit_report(engagement)
    workpaper_form = WorkpaperForm(
        initial={"prepared_on": today_date, "prepared_by": user.full_name}
    )
    evidence_form = EvidenceArtefactForm(
        initial={"collected_on": today_date, "collected_by": user.full_name}
    )
    report_form = AuditReportForm(
        initial={
            "audit_objectives": audit_report.audit_objectives,
            "audit_client": audit_report.audit_client,
            "operational_area": audit_report.operational_area,
            "functional_areas": audit_report.functional_areas,
            "audit_mode": audit_report.audit_mode,
            "night_shift": audit_report.night_shift,
            "audit_method": audit_report.audit_method,
            "is_remote": audit_report.is_remote,
            "remote_methodology_statement": audit_report.remote_methodology_statement,
            "audit_team": audit_report.audit_team,
            "report_writer": audit_report.report_writer,
            "auditees": audit_report.auditees,
            "audit_criteria": audit_report.audit_criteria,
            "undocumented_practices_found": audit_report.undocumented_practices_found,
            "undocumented_practices_notes": audit_report.undocumented_practices_notes,
            "conclusion_rating": audit_report.conclusion_rating,
            "criteria_fulfilment": audit_report.criteria_fulfilment,
            "scope_limitations": audit_report.scope_limitations,
            "diverging_opinions": audit_report.diverging_opinions,
            "sampling_disclaimer": audit_report.sampling_disclaimer,
            "report_issued_on": audit_report.report_issued_on or today_date,
        }
    )
    active_workpaper_id: str | None = None

    if request.method == "POST":
        if not may_execute:
            return HttpResponse(status=403)
        action = request.POST.get("action", "add_workpaper")
        if action in ("save_report", "issue_report"):
            report_form = AuditReportForm(request.POST)
            if report_form.is_valid():
                try:
                    services.save_audit_report(
                        engagement,
                        audit_objectives=report_form.cleaned_data["audit_objectives"],
                        audit_client=report_form.cleaned_data["audit_client"],
                        operational_area=report_form.cleaned_data["operational_area"],
                        functional_areas=report_form.cleaned_data["functional_areas"],
                        audit_mode=report_form.cleaned_data["audit_mode"],
                        night_shift=report_form.cleaned_data["night_shift"],
                        audit_method=report_form.cleaned_data["audit_method"],
                        is_remote=report_form.cleaned_data["is_remote"],
                        remote_methodology_statement=report_form.cleaned_data[
                            "remote_methodology_statement"
                        ],
                        audit_team=report_form.cleaned_data["audit_team"],
                        report_writer=report_form.cleaned_data["report_writer"],
                        auditees=report_form.cleaned_data["auditees"],
                        audit_criteria=report_form.cleaned_data["audit_criteria"],
                        undocumented_practices_found=report_form.cleaned_data[
                            "undocumented_practices_found"
                        ],
                        undocumented_practices_notes=report_form.cleaned_data[
                            "undocumented_practices_notes"
                        ],
                        conclusion_rating=report_form.cleaned_data["conclusion_rating"],
                        criteria_fulfilment=report_form.cleaned_data["criteria_fulfilment"],
                        scope_limitations=report_form.cleaned_data["scope_limitations"],
                        diverging_opinions=report_form.cleaned_data["diverging_opinions"],
                        sampling_disclaimer=report_form.cleaned_data["sampling_disclaimer"],
                    )
                    if action == "issue_report":
                        issued_on = report_form.cleaned_data["report_issued_on"] or today_date
                        services.issue_audit_report(engagement, issued_on=issued_on)
                except services.RefusedError as error:
                    report_form.add_error(None, str(error))
                else:
                    return redirect("compliance_engagement_detail", engagement_id=engagement.id)
        elif action == "attach_evidence":
            active_workpaper_id = request.POST.get("workpaper_id", "").strip() or None
            evidence_form = EvidenceArtefactForm(request.POST)
            if evidence_form.is_valid():
                workpaper = None
                if active_workpaper_id is not None:
                    workpaper = get_object_or_404(
                        Workpaper, id=active_workpaper_id, engagement=engagement, organisation=org
                    )
                try:
                    services.attach_evidence_artefact(
                        org,
                        reference=evidence_form.cleaned_data["reference"],
                        title=evidence_form.cleaned_data["title"],
                        artefact_type=evidence_form.cleaned_data["artefact_type"],
                        collected_by=evidence_form.cleaned_data["collected_by"],
                        collected_on=evidence_form.cleaned_data["collected_on"],
                        sha256_digest=evidence_form.cleaned_data["sha256_digest"],
                        workpaper=workpaper,
                    )
                except services.RefusedError as error:
                    evidence_form.add_error(None, str(error))
                else:
                    return redirect("compliance_engagement_detail", engagement_id=engagement.id)
        else:
            workpaper_form = WorkpaperForm(request.POST)
            if workpaper_form.is_valid():
                try:
                    services.add_workpaper(
                        engagement,
                        reference=workpaper_form.cleaned_data["reference"],
                        title=workpaper_form.cleaned_data["title"],
                        procedure=workpaper_form.cleaned_data["procedure"],
                        conclusion=workpaper_form.cleaned_data["conclusion"],
                        prepared_by=workpaper_form.cleaned_data["prepared_by"],
                        prepared_on=workpaper_form.cleaned_data["prepared_on"],
                    )
                except services.RefusedError as error:
                    workpaper_form.add_error(None, str(error))
                else:
                    return redirect("compliance_engagement_detail", engagement_id=engagement.id)

    workpapers = Workpaper.objects.filter(
        engagement=engagement, organisation=org, superseded_by__isnull=True
    ).prefetch_related("evidence")
    findings = services.engagement_findings(engagement)

    return render(
        request,
        "compliance/engagement_detail.html",
        {
            "engagement": engagement,
            "workpapers": workpapers,
            "findings": findings,
            "audit_report": audit_report,
            "workpaper_form": workpaper_form,
            "evidence_form": evidence_form,
            "report_form": report_form,
            "active_workpaper_id": active_workpaper_id,
            "may_execute": may_execute,
        },
    )
