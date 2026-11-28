"""Unverified canvas claims for the fictitious 0142 investigation."""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.sample.tools import submission
from airworthiness_plus.tooling.custody_models import HistoricalToolClaim
from airworthiness_plus.tooling.models import Tool

CLAIMS = (
    (
        date(2026, 5, 14),
        "G-FMNO",
        "Wheel axle nut use reported",
        "No signed independent evidence substantiates the task tolerance, method and conclusion.",
    ),
    (
        date(2026, 8, 2),
        "G-BXYZ",
        "Propeller bolt tool use reported",
        "Verify the remedy, signed propeller logbook entry and follow-up requirements.",
    ),
    (
        date(2026, 9, 12),
        "G-ABCD",
        "Cylinder base nut use disputed",
        "The 1 September despatch conflicts with the date. Verify the setting, custody, "
        "historical label and any recheck using 0143.",
    ),
)


def add(organisation: Organisation, administrator: User) -> int:
    """Record the three reported claims without giving them the status of actual use."""
    if organisation.approval_reference != "UK.CAO.[Number]":
        return 0
    with working_for(organisation.pk, administrator.pk), transaction.atomic():
        tool = Tool.objects.filter(
            organisation=organisation, submission=submission("0142"), asset_id="0142"
        ).first()
        if not tool:
            return 0
        return sum(
            HistoricalToolClaim.objects.get_or_create(
                organisation=organisation,
                submission=submission(f"affected-work-claim-{subject}"),
                defaults={
                    "tool": tool,
                    "occurred_on": day,
                    "claim": claim,
                    "subject": subject,
                    "attributed_to": "Fictitious Tool Record board",
                    "source": "Phase 4 Tool Record, 0142, reported affected work",
                    "gaps": gaps,
                },
            )[1]
            for day, subject, claim, gaps in CLAIMS
        )
