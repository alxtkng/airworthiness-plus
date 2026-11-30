"""Historical, entirely fictitious reports for the marked sample site."""

import json
from datetime import datetime
from typing import Any

from django.db import connection

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.session import working_for
from airworthiness_plus.management_system.models import Hazard, SafetyReport
from airworthiness_plus.management_system.occurrences import UK
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.sample.models import Added, Part

# SampleData.md. Three historical paper reports have no matching sign-in. Their
# names are confidential and no other user's sign-in is assigned to their record.
CASES = [
    (
        11,
        "Near Miss",
        "2026-09-09",
        "Torque Wrench Without Its Calibration Label",
        "[Planning and Records Name]",
        "2026-09-10",
        "2026-09-11",
    ),
    (
        12,
        "Concern",
        "2026-09-29",
        "Poor Hangar Lighting Over the Inspection Bay",
        "[Certifying Staff Name]",
        "2026-10-01",
        "2026-10-06",
    ),
    (
        13,
        "Near Miss",
        "2026-10-14",
        "Fuel Sample Cup Left in the Cabin",
        "Sam Patel",
        "2026-10-15",
        "2026-10-16",
    ),
    (
        14,
        "Hazard",
        "2026-11-02",
        "Logbook Hours Did Not Match the Technical Log",
        "[Planning and Records Name]",
        "2026-11-04",
        "2026-11-04",
    ),
    (
        15,
        "Error",
        "2026-11-17",
        "Torque Value on the Work Card Differed From the Maintenance Manual",
        "Chris Moore",
        None,
        None,
    ),
]


def top_up(organisation: Organisation, by: User) -> None:
    with working_for(organisation.pk, by.pk):
        Organisation.objects.select_for_update().get(pk=organisation.pk)
        if Added.objects.filter(organisation=organisation, part=Part.SAFETY_REPORTS).exists():
            return
        if SafetyReport.objects.filter(organisation=organisation).exists():
            return
        if not Added.objects.filter(organisation=organisation, part=Part.MANAGEMENT).exists():
            return
        hazard = Hazard.objects.filter(
            organisation=organisation, reference="2026-0007", source="Safety Report SR-2026-014"
        ).first()
        if hazard is None:
            return
        planner = User.objects.filter(
            organisation=organisation,
            username="planning@your-organisation.example",
            full_name="[Planning and Records Name]",
        ).first()
        for number, kind, day, title, name, assessed, feedback in CASES:
            received = datetime.fromisoformat(day + "T12:00").replace(tzinfo=UK)
            values: dict[str, Any] = {
                "reporter_name": name,
                "section": "Maintenance",
                "kind": kind,
                "event_at": received.isoformat(),
                "location": "Hangar",
                "description": title,
                "likelihood": "Probable",
                "outcome": "Serious Incident",
            }
            if assessed:
                values.update(
                    title=title,
                    summary=title,
                    assessment="Reviewed by the Safety Manager",
                    assessed_on=assessed,
                    feedback_on=feedback,
                    feedback="The assessment was shared with the reporter.",
                )
            if planner is not None and number in (11, 14):
                values["sample_reporter_id"] = str(planner.pk)
            if number == 14:
                values["hazard_id"] = str(hazard.pk)
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT safety_store_report(%s::jsonb,%s,%s)",
                    [json.dumps(values), received, f"SR-2026-{number:03d}"],
                )
        Added.objects.create(organisation=organisation, part=Part.SAFETY_REPORTS)
