"""Changes to the organisation, including the evidence of each submission."""

import uuid
from typing import Any

from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.organisations import approvals, changes
from airworthiness_plus.organisations.forms import ChangeEvidenceForm, OrganisationChangeForm
from airworthiness_plus.organisations.models import (
    Approval,
    ChangeCategory,
    Organisation,
    OrganisationChange,
)
from airworthiness_rules.dates import uk_today, utc_now


def _organisation(request: HttpRequest) -> Organisation:
    assert isinstance(request.user, User)  # noqa: S101
    return Organisation.objects.get(pk=request.user.organisation_id)


def _form(organisation: Organisation, data: Any = None) -> OrganisationChangeForm:
    return OrganisationChangeForm(
        data,
        approvals=[
            (str(a.pk), f"{a.approval}, {a.reference}") for a in approvals.held(organisation)
        ],
    )


def _page(
    request: HttpRequest,
    form: OrganisationChangeForm | None = None,
    refused: tuple[uuid.UUID, ChangeEvidenceForm] | None = None,
) -> HttpResponse:
    organisation = _organisation(request)
    today = uk_today(utc_now())
    assert isinstance(request.user, User)  # noqa: S101
    rows = []
    for change in OrganisationChange.objects.filter(organisation=organisation).select_related(
        "approval"
    ):
        evidence = (
            refused[1]
            if refused and change.pk == refused[0]
            else ChangeEvidenceForm(auto_id=f"evidence-{change.pk}-%s")
        )
        label, day = changes.status(change, today)
        rows.append((change, label, day, evidence))
    return render(
        request,
        "organisations/changes.html",
        {
            "rows": rows,
            "form": form or _form(organisation),
            "may_change": request.user.may(Action.CHANGE_ORGANISATION_RECORD),
            "own": ChangeCategory.OWN,
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_GET
def changes_page(request: HttpRequest) -> HttpResponse:
    return _page(request)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
@transaction.atomic
def add_change(request: HttpRequest) -> HttpResponse:
    """Record a change and its basis under the approval held (REQ-685)."""
    organisation = _organisation(request)
    form = _form(organisation, request.POST)
    if form.is_valid():
        values = dict(form.cleaned_data)
        approval = get_object_or_404(
            Approval.objects.select_for_update(),
            organisation=organisation,
            pk=values.pop("approval"),
        )
        change = OrganisationChange(organisation=organisation, approval=approval, **values)
        try:
            if not approval.held:
                raise ValueError("This Approval Is No Longer Held")
            changes.validate_change(change, uk_today(utc_now()))
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            change.save()
            return redirect("organisation_changes")
    return _page(request, form)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
@transaction.atomic
def record_change_evidence(request: HttpRequest, change_id: uuid.UUID) -> HttpResponse:
    """Add dated evidence to the change (REQ-686 to REQ-688)."""
    change = get_object_or_404(
        OrganisationChange.objects.select_for_update().select_related("approval"),
        pk=change_id,
        organisation=_organisation(request),
    )
    form = ChangeEvidenceForm(request.POST, auto_id=f"evidence-{change.pk}-%s")
    if form.is_valid():
        try:
            fields = changes.add_evidence(change, form.cleaned_data, uk_today(utc_now()))
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            if fields:
                change.save(update_fields=fields)
            return redirect("organisation_changes")
    return _page(request, refused=(change.pk, form))
