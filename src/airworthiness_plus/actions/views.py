"""Views for Management System Actions (REQ-430, REQ-431)."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.actions import services


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


@never_cache
@require_GET
@requires(Action.VIEW_RECORDS)
def actions_overview(request: HttpRequest) -> HttpResponse:
    """Overview of open actions from Hazards, Compliance Findings, and CAPA items."""
    user = _user(request)
    org = user.organisation
    show = request.GET.get("show", "all")
    if show not in ("all", "soon", "hazard", "finding", "capa"):
        show = "all"
    layout = request.GET.get("layout", "table")
    if layout not in ("table", "board"):
        layout = "table"

    all_items = services.open_actions(org, show="all")
    filtered = services.open_actions(org, show=show)
    board_columns = [
        (
            "Overdue",
            [i for i in filtered if not i.awaiting_verification and i.days_remaining < 0],
        ),
        (
            "Due in 30 Days",
            [
                i
                for i in filtered
                if not i.awaiting_verification and 0 <= i.days_remaining <= services.SOON_DAYS
            ],
        ),
        (
            "On Track",
            [
                i
                for i in filtered
                if not i.awaiting_verification and i.days_remaining > services.SOON_DAYS
            ],
        ),
        ("Awaiting Verification", [i for i in filtered if i.awaiting_verification]),
    ]

    return render(
        request,
        "actions/overview.html",
        {
            "actions": filtered,
            "show": show,
            "layout": layout,
            "board_columns": board_columns,
            "open_count": len(all_items),
            "soon_count": sum(1 for i in all_items if i.days_remaining <= services.SOON_DAYS),
            "overdue_count": sum(1 for i in all_items if i.days_remaining < 0),
            "awaiting_count": sum(1 for i in all_items if i.awaiting_verification),
        },
    )
