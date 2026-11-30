"""The Help page (REQ-660 to REQ-667).

What is written is ``help.content``. What the sidebar says of each item,
its section, who it shows for and its views, is read here from
``navigation.BOARD`` and the role matrix, so Help cannot say otherwise.
"""

import re
from dataclasses import dataclass

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import MATRIX, Action, Role
from airworthiness_plus.help import content
from airworthiness_plus.interface import formatting, navigation
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType, Organisation

APPROVALS = (ApprovalType.PART_CAO, ApprovalType.PART_CAMO, ApprovalType.PART_145)
# navigation.navigation shows Logistics only to an organisation that holds
# Part-145 or a Part-CAO's Maintenance privilege.
NEEDS_MAINTENANCE = "Logistics"

# The meaning of each mark: Decisions.md, Interface. The words come from the system.
MARKS = (
    ("stop", "Red", "Overdue, or Stops the Aircraft", "Any Row, Next to the Date or Status"),
    ("due", "Amber", "Due Soon, Due or Waiting for a Decision", "Any Row, Next to the Date"),
    ("ok", "Green", "Serviceable", "Status Column Only"),
)


def slug(label: str) -> str:
    """Return the anchor of an item: Release to Service is release-to-service."""
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


@dataclass(frozen=True)
class ItemLine:
    """One row of Sidebar Items."""

    item: str
    anchor: str
    address: str | None
    section: str
    holds: str
    shown_for: str
    roles: str
    point: str
    views: str
    not_yet_built: bool
    comes_with: str
    corrections: tuple[content.Correction, ...]


def _shown_for(group: navigation.Group, item: navigation.Item) -> str:
    names = [str(approval) for approval in APPROVALS if str(approval) in item.shown_for]
    if group.label == NEEDS_MAINTENANCE:
        names = [
            f"{name} With the Maintenance Privilege" if name == ApprovalType.PART_CAO else name
            for name in names
        ]
    return ", ".join(names)


def _roles(action: Action) -> str:
    permitted = MATRIX.get(action, frozenset())
    if permitted >= set(Role):
        return "Every Role"
    return ", ".join(str(role.label) for role in Role if role in permitted)


def _views(item: navigation.Item) -> str:
    return "; ".join(
        tab.label if tab.address is not None else f"{tab.label}, Not Yet Built" for tab in item.tabs
    )


def item_lines() -> list[ItemLine]:
    """Return one line for each item of the board, in the order of the sidebar."""
    entries = {entry.item: entry for entry in content.ENTRIES}
    lines = []
    for index, group in enumerate(navigation.BOARD):
        section = group.label or ("Head of the Sidebar" if index == 0 else "Foot of the Sidebar")
        for item in group.items:
            entry = entries[item.label]
            lines.append(
                ItemLine(
                    item=item.label,
                    anchor=f"item-{slug(item.label)}",
                    address=item.address,
                    section=section,
                    holds=entry.holds,
                    shown_for=_shown_for(group, item),
                    roles=_roles(item.action),
                    point=entry.point,
                    views=_views(item),
                    not_yet_built=entry.not_yet_built,
                    comes_with=entry.comes_with,
                    corrections=entry.corrections,
                )
            )
    return lines


@dataclass(frozen=True)
class StatusLine:
    """One mark: its colour, the words that carry it, what it means and where."""

    css: str
    mark: str
    words: tuple[str, ...]
    means: str
    where: str


def status_lines() -> list[StatusLine]:
    """Return the marks with the words the system gives each (``formatting.STATUS_MARKS``)."""
    lines = [
        StatusLine(
            css,
            mark,
            tuple(word for word, given in formatting.STATUS_MARKS.items() if given == css),
            means,
            where,
        )
        for css, mark, means, where in MARKS
    ]
    marked = {css for css, *_ in MARKS}
    others = tuple(word for word, css in formatting.STATUS_MARKS.items() if css not in marked)
    lines.append(
        StatusLine(
            "",
            "No Mark",
            others,
            "Any Other Word, Such as Open or Not Yet Built, Is Written With No Mark",
            "Anywhere",
        )
    )
    return lines


@dataclass(frozen=True)
class LimitLine:
    """One row of a table of time limits."""

    rule: str
    limit: str
    point: str
    source: str
    corrections: tuple[content.Correction, ...]


def limit_lines(organisation: Organisation, *, settings: bool) -> list[LimitLine]:
    """Return the organisation's settings, or every other limit, as the system holds them."""
    return [
        LimitLine(one.rule, one.says(organisation), one.point, one.source, one.corrections)
        for one in content.TIME_LIMITS
        if (one.source is content.Source.SETTING) is settings
    ]


@never_cache
@requires(Action.VIEW_RECORDS)
def help_page(request: HttpRequest) -> HttpResponse:
    """Show Help, with the settings of the organisation signed in."""
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    organisation = Organisation.objects.get(pk=user.organisation_id)
    held = approvals.types_held(organisation)
    return render(
        request,
        "help/help.html",
        {
            "items": item_lines(),
            "held": ", ".join(str(one) for one in APPROVALS if one in held),
            "marks": status_lines(),
            "settings": limit_lines(organisation, settings=True),
            "limits": limit_lines(organisation, settings=False),
            "scale": content.COMPETENCY_SCALE,
            "scale_lands_with": content.COMPETENCY_SCALE_LANDS_WITH,
            "stages": content.ASSESSMENT_STAGES,
            "behaviours": content.BEHAVIOURS,
            "competency_built": not next(
                entry for entry in content.ENTRIES if entry.item == "Competency Assessments"
            ).not_yet_built,
        },
    )
