"""Approval and Scope: privileges and the scope of work (REQ-680 to REQ-684).

The page itself is the Organisation page of ``acceptance.views``, which
shows each approval's certificate with what this module gives it. Every
view names the action it takes, and the role matrix is checked on the
server before it runs (REQ-006): the Administrator changes the
organisation record. A record of another organisation is not found,
because the database does not show it (REQ-003).
"""

import uuid
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.organisations import approvals, scope
from airworthiness_plus.organisations.forms import (
    PrivilegesForm,
    RemoveScopeLineForm,
    ScopeLineForm,
)
from airworthiness_plus.organisations.models import Approval, Organisation, ScopeLine


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


def _privilege_choices(approval: Approval) -> list[tuple[str, str]]:
    return [
        (str(one.recorded), one.name)
        for one in scope.CATALOGUE[approval.approval]
        if one.recorded is not None
    ]


def _privileges_form(approval: Approval, data: Any = None) -> PrivilegesForm:
    return PrivilegesForm(
        data,
        choices=_privilege_choices(approval),
        initial={"privileges": list(approval.privileges)},
        auto_id=f"privileges-{approval.id}-%s",
    )


def _scope_form(organisation: Organisation, data: Any = None) -> ScopeLineForm:
    held = approvals.held(organisation)
    classes = list(dict.fromkeys(name for one in held for name in scope.CLASSES[one.approval]))
    return ScopeLineForm(
        data,
        approvals=[(str(one.id), f"{one.approval}, {one.reference}") for one in held],
        classes=classes,
    )


def context(organisation: Organisation, user: User, **forms: Any) -> dict[str, Any]:
    """Return what Approval and Scope shows of each approval held."""
    may_change = user.may(Action.CHANGE_ORGANISATION_RECORD)
    refused_privileges = forms.pop("privileges_form", None)
    certificates = []
    for certificate in scope.certificates(organisation):
        form = None
        if may_change and certificate.may_record_privileges:
            form = (
                refused_privileges
                if refused_privileges is not None
                and refused_privileges.auto_id == f"privileges-{certificate.approval.id}-%s"
                else _privileges_form(certificate.approval)
            )
        certificates.append((certificate, form))
        if form is refused_privileges:
            refused_privileges = None
    message = forms.pop("scope_message", "")
    if refused_privileges is not None:
        # Refused for an approval that shows no form, such as a Part-CAO.
        message = ", ".join(refused_privileges.non_field_errors()) or message
    return {
        "certificates": certificates,
        "may_change_scope": may_change,
        "scope_form": forms.pop("scope_form", None) or _scope_form(organisation),
        "remove_form": RemoveScopeLineForm(),
        "scope_message": message,
    }


def _organisation(request: HttpRequest) -> Organisation:
    return Organisation.objects.get(pk=_user(request).organisation_id)


def _again(request: HttpRequest, **forms: Any) -> HttpResponse:
    from airworthiness_plus.acceptance.views import organisation_page_with

    return organisation_page_with(request, **forms)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
def set_privileges(request: HttpRequest, approval_id: uuid.UUID) -> HttpResponse:
    """Record the privileges of a Part-CAMO or Part-145 that need specific approval (REQ-682)."""
    approval = get_object_or_404(Approval, pk=approval_id)
    form = _privileges_form(approval, request.POST)
    if form.is_valid():
        try:
            scope.set_privileges(approval, form.cleaned_data["privileges"])
        except scope.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("organisation")
    return _again(request, privileges_form=form)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
def add_line(request: HttpRequest) -> HttpResponse:
    """Add a line to the scope of work of an approval held (REQ-683)."""
    organisation = _organisation(request)
    form = _scope_form(organisation, request.POST)
    if form.is_valid():
        values = dict(form.cleaned_data)
        approval = get_object_or_404(Approval, pk=values.pop("approval"))
        try:
            scope.add_line(approval, **values)
        except scope.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("organisation")
    return _again(request, scope_form=form)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
def remove_line(request: HttpRequest, line_id: uuid.UUID) -> HttpResponse:
    """Record that a line was taken out of the scope of work (REQ-684)."""
    line = get_object_or_404(ScopeLine, pk=line_id)
    form = RemoveScopeLineForm(request.POST)
    message = "Give the Day the Line Was Removed From the Scope"
    if form.is_valid():
        try:
            scope.remove_line(line, on=form.cleaned_data["on"])
        except scope.RefusedError as error:
            message = str(error)
        else:
            return redirect("organisation")
    return _again(request, scope_message=message)
