"""Maintenance Data links to internal safety reports and records correspondence with the author."""

import importlib
from dataclasses import dataclass
from datetime import date

from django.apps import apps
from django.db import transaction
from django.urls import NoReverseMatch, get_resolver, reverse

from airworthiness_plus.aircraft import services as aircraft
from airworthiness_plus.maintenance_data.models import (
    DataQuery,
    DataSet,
    QueryCorrespondence,
    QueryStep,
)
from airworthiness_plus.maintenance_data.services import RefusedError
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType, Organisation


def part_145(organisation: Organisation) -> bool:
    return any(
        a.approval == ApprovalType.PART_145 and a.held_on(aircraft.today())
        for a in approvals.every(organisation)
    )


def _public_reports(organisation: Organisation) -> dict[str, str]:
    """Phase 5 supplies the public assessment. Confidential submissions are outside this board."""
    try:
        model = apps.get_model("management_system", "SafetyReport")
    except LookupError:
        return {}
    records = model.objects.filter(organisation=organisation).values_list("reference", "pk")
    try:
        return {ref: reverse("safety_report", args=[pk]) for ref, pk in records}
    except NoReverseMatch:
        return {}


@transaction.atomic
def add_query(
    data_set: DataSet, *, safety_reference: str, subject: str, raised_on: date
) -> DataQuery:
    if part_145(data_set.organisation):
        raise RefusedError("Record Part-145 Reports in Data Inaccuracies")
    if raised_on > aircraft.today():
        raise RefusedError("A Query Cannot Be Raised in the Future")
    subject = subject.strip()
    safety_reference = safety_reference.strip()
    if not subject or not safety_reference:
        raise RefusedError("Give the Query and Its Existing Safety Report Reference")
    DataSet.objects.select_for_update().get(pk=data_set.pk)
    query, created = DataQuery.objects.get_or_create(
        organisation=data_set.organisation,
        data_set=data_set,
        safety_reference=safety_reference,
        defaults={"subject": subject, "raised_on": raised_on},
    )
    if not created and (query.subject != subject or query.raised_on != raised_on):
        raise RefusedError("This Safety Report Already Has a Query for This Data")
    return query


@transaction.atomic
def follow_up(query: DataQuery, *, kind: str, dated: date, evidence: str) -> None:
    DataSet.objects.select_for_update().get(pk=query.data_set_id)
    if kind not in QueryStep.values or not evidence.strip():
        raise RefusedError("Give the Action and Its Correspondence")
    if not query.raised_on <= dated <= aircraft.today():
        raise RefusedError("The Correspondence Date Is Between the Query and Today")
    if (
        kind == QueryStep.CLARIFIED
        and not query.correspondence.filter(kind=QueryStep.NOTIFIED, dated__lte=dated).exists()
    ):
        raise RefusedError("Record Notification to the Author Before the Clarification")
    row, created = QueryCorrespondence.objects.get_or_create(
        organisation_id=query.organisation_id,
        query=query,
        kind=kind,
        defaults={"dated": dated, "evidence": evidence.strip()},
    )
    if not created and (row.dated != dated or row.evidence != evidence.strip()):
        raise RefusedError("This Correspondence Step Is Already Recorded")


@dataclass(frozen=True)
class QueryLine:
    reference: str
    url: str
    data: DataSet
    subject: str
    raised: date
    status: str
    safety_reference: str
    report_url: str
    open: bool


def query_status(steps: list[QueryCorrespondence]) -> str:
    kinds = {step.kind for step in steps}
    if QueryStep.CLARIFIED in kinds:
        return QueryStep.CLARIFIED
    return QueryStep.NOTIFIED if QueryStep.NOTIFIED in kinds else "To Assess"


def query_rows(organisation: Organisation, holds_part_145: bool) -> list[QueryLine]:
    links = _public_reports(organisation)
    rows = []
    for query in (
        DataQuery.objects.filter(organisation=organisation)
        .select_related("data_set")
        .prefetch_related("correspondence")
    ):
        status = query_status(list(query.correspondence.all()))
        rows.append(
            QueryLine(
                query.safety_reference,
                reverse("data_query", args=[query.pk]),
                query.data_set,
                query.subject,
                query.raised_on,
                status,
                query.safety_reference,
                links.get(query.safety_reference, ""),
                status != QueryStep.CLARIFIED,
            )
        )
    if holds_part_145 and "data_inaccuracy" in get_resolver().reverse_dict:
        # Phase 10 owns Part-145 evidence and the interpretation of its follow-up state.
        procedures = importlib.import_module("airworthiness_plus.approval_procedures.services")
        for line in procedures.inaccuracies(organisation):
            report = line.report
            rows.append(
                QueryLine(
                    report.reference,
                    reverse("data_inaccuracy", args=[report.pk]),
                    report.data_set,
                    report.description,
                    report.found_on,
                    line.status,
                    report.safety_report,
                    links.get(report.safety_report, ""),
                    line.status != "Clarified by the Author",
                )
            )
    return sorted(rows, key=lambda row: (not row.open, -row.raised.toordinal(), row.reference))
