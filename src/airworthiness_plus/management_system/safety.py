"""Confidential intake and independent safety assessment (REQ-506 to REQ-510)."""

import json
from datetime import date
from typing import Any
from uuid import UUID

from django.db import connection, transaction

from airworthiness_plus.management_system.models import Hazard, SafetyReport, SafetySubmission
from airworthiness_plus.management_system.occurrences import UK


def submit(fields: dict[str, Any]) -> UUID:
    data = dict(fields)
    data["aircraft"] = str(data["aircraft"].pk) if data.get("aircraft") else None
    data["event_at"] = data["event_at"].isoformat()
    with connection.cursor() as cursor:
        cursor.execute("SELECT safety_submit_report(%s::jsonb)", [json.dumps(data)])
        identifier: UUID = cursor.fetchone()[0]
    return identifier


@transaction.atomic
def assess(
    report: SafetyReport,
    *,
    title: str,
    summary: str,
    assessment: str,
    assessed_on: date,
    hazard: Hazard | None,
) -> None:
    report = SafetyReport.objects.select_for_update().get(pk=report.pk)
    if report.assessed_on:
        raise ValueError("This Report Has Already Been Assessed")
    if assessed_on < report.received_at.astimezone(UK).date():
        raise ValueError("Assessment Cannot Precede Receipt")
    report.title = title
    report.summary = summary
    report.assessment = assessment
    report.assessed_on = assessed_on
    report.hazard = hazard
    report.save(update_fields=["title", "summary", "assessment", "assessed_on", "hazard"])


@transaction.atomic
def record_feedback(report: SafetyReport, *, feedback: str, feedback_on: date) -> None:
    report = SafetyReport.objects.select_for_update().get(pk=report.pk)
    if report.assessed_on is None or feedback_on < report.assessed_on:
        raise ValueError("Feedback Is Given On or After Assessment")
    if report.feedback_on is not None:
        raise ValueError("Feedback Has Already Been Recorded")
    private = SafetySubmission.objects.get(report=report)
    private.feedback = feedback
    private.save(update_fields=["feedback"])
    report.feedback_on = feedback_on
    report.save(update_fields=["feedback_on"])
