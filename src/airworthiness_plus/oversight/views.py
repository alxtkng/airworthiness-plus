"""The Oversight board and its authority evidence."""

from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from django.forms import Form
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import Approval, Organisation
from airworthiness_plus.oversight import services
from airworthiness_plus.oversight.forms import AuditEvidence, AuditForm, FindingForm, ResponseForm
from airworthiness_plus.oversight.models import AuthorityAudit, AuthorityFinding
from airworthiness_plus.people.models import Person
from airworthiness_rules.dates import uk_today, utc_now


def organisation_for(request: HttpRequest) -> Organisation:
    assert isinstance(request.user, User)  # noqa: S101
    return Organisation.objects.get(pk=request.user.organisation_id)


def audit_form(org: Organisation, data: Any = None) -> AuditForm:
    form = AuditForm(data)
    form.fields["approval"].choices = [  # type: ignore[attr-defined]
        (str(a.pk), f"{a.approval}, {a.reference}") for a in approvals.held(org)
    ]
    return form


def finding_form(org: Organisation, audit: AuthorityAudit, data: Any = None) -> FindingForm:
    form = FindingForm(data, auto_id=f"finding-{audit.pk}-%s")
    form.fields["owner"].queryset = Person.objects.filter(organisation=org)  # type: ignore[attr-defined]
    return form


def response_form(org: Organisation, finding: AuthorityFinding, data: Any = None) -> ResponseForm:
    form = ResponseForm(data, auto_id=f"response-{finding.pk}-%s")
    form.fields["verified_by"].queryset = Person.objects.filter(organisation=org).exclude(  # type: ignore[attr-defined]
        pk=finding.owner_id
    )
    return form


def board(request: HttpRequest, refused: Form | None = None) -> HttpResponse:
    org = organisation_for(request)
    assert isinstance(request.user, User)  # noqa: S101
    may_change = request.user.may(Action.CHANGE_ORGANISATION_RECORD)
    today = uk_today(utc_now())
    rows = []
    open_findings = 0
    for audit in (
        AuthorityAudit.objects.filter(organisation=org)
        .select_related("approval")
        .prefetch_related("findings__owner", "findings__verified_by")
    ):
        findings = []
        for finding in audit.findings.all():
            deadline = finding.extension_due_on or finding.due_on
            overdue = bool(deadline and deadline < today and not finding.verified_on)
            if not finding.verified_on:
                open_findings += 1
            form = None
            if may_change and not finding.verified_on:
                form = response_form(org, finding)
                if isinstance(refused, ResponseForm) and refused.auto_id == form.auto_id:
                    form = refused
            findings.append((finding, deadline, overdue, form))
        audit_evidence = AuditEvidence(auto_id=f"audit-{audit.pk}-%s")
        finding_entry = finding_form(org, audit)
        if refused is not None:
            if isinstance(refused, AuditEvidence) and refused.auto_id == audit_evidence.auto_id:
                audit_evidence = refused
            if isinstance(refused, FindingForm) and refused.auto_id == finding_entry.auto_id:
                finding_entry = refused
        rows.append((audit, findings, audit_evidence, finding_entry))
    planned = (
        AuthorityAudit.objects.filter(organisation=org, audited_on=None)
        .order_by("planned_month", "id")
        .first()
    )
    return render(
        request,
        "oversight/board.html",
        {
            "rows": rows,
            "open_findings": open_findings,
            "planned": planned,
            "held": [a.approval for a in approvals.held(org)],
            "may_change": may_change,
            "new_audit": refused if isinstance(refused, AuditForm) else audit_form(org),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_GET
def oversight(request: HttpRequest) -> HttpResponse:
    return board(request)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
@transaction.atomic
def add_authority_audit(request: HttpRequest) -> HttpResponse:
    """Record a planned or completed authority audit (REQ-689)."""
    org = organisation_for(request)
    form = audit_form(org, request.POST)
    if form.is_valid():
        values = dict(form.cleaned_data)
        approval = get_object_or_404(
            Approval.objects.select_for_update(), pk=values.pop("approval"), organisation=org
        )
        audit = AuthorityAudit(organisation=org, approval=approval, **values)
        try:
            if not approval.held:
                raise ValueError("This Approval Is No Longer Held")
            services.record_audit(audit, uk_today(utc_now()))
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            audit.save()
            return redirect("authority_oversight")
    return board(request, form)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
@transaction.atomic
def record_audit_evidence(request: HttpRequest, audit_id: UUID) -> HttpResponse:
    """Record the audit report or closure (REQ-690)."""
    audit = get_object_or_404(
        AuthorityAudit.objects.select_for_update(),
        pk=audit_id,
        organisation=organisation_for(request),
    )
    form = AuditEvidence(request.POST, auto_id=f"audit-{audit.pk}-%s")
    if form.is_valid():
        try:
            services.append_facts(audit, form.cleaned_data)
            services.record_audit(audit, uk_today(utc_now()))
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            audit.save()
            return redirect("authority_oversight")
    return board(request, form)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
@transaction.atomic
def raise_authority_finding(request: HttpRequest, audit_id: UUID) -> HttpResponse:
    """Record the authority finding and its initial deadline (REQ-691)."""
    org = organisation_for(request)
    audit = get_object_or_404(
        AuthorityAudit.objects.select_for_update(), pk=audit_id, organisation=org
    )
    form = finding_form(org, audit, request.POST)
    if form.is_valid():
        finding = AuthorityFinding(organisation=org, audit=audit, **form.cleaned_data)
        try:
            services.raise_finding(finding, uk_today(utc_now()))
            with transaction.atomic():
                finding.save()
        except ValueError as error:
            form.add_error(None, str(error))
        except IntegrityError as error:
            if getattr(error.__cause__, "sqlstate", "") != "23505":
                raise
            form.add_error("reference", "This Finding Reference Is Already Recorded")
        else:
            return redirect("authority_oversight")
    return board(request, form)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
@transaction.atomic
def record_authority_response(request: HttpRequest, finding_id: UUID) -> HttpResponse:
    """Record the response, extension or verified authority closure (REQ-692 to REQ-694)."""
    org = organisation_for(request)
    finding = get_object_or_404(
        AuthorityFinding.objects.select_for_update(), pk=finding_id, organisation=org
    )
    form = response_form(org, finding, request.POST)
    if form.is_valid():
        try:
            services.respond(finding, dict(form.cleaned_data), uk_today(utc_now()))
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            finding.save()
            return redirect("authority_oversight")
    return board(request, form)
