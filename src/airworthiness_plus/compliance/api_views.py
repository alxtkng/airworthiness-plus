"""Versioned JSON API endpoints for GRC resources (ADR-0017, ADR-0018, REQ-433 to REQ-441)."""

import json
from datetime import date
from typing import Any
from uuid import UUID

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import ActionRefusedError, requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.compliance import services as compliance_services
from airworthiness_plus.compliance.models import (
    AuditEngagement,
    AuditItem,
    AuditUniverseItem,
    CAPAActionType,
    CAPAItem,
    CAPAStatus,
    ClauseType,
    Control,
    ControlType,
    EffectivenessRating,
    EngagementStatus,
    Finding,
    RegulatoryClause,
)
from airworthiness_plus.hazards import services as hazard_services
from airworthiness_plus.hazards.models import Hazard, HazardStatus, TreatmentStrategy


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


def _require_write_action(user: User, action: Action) -> None:
    if not user.may(action):
        raise ActionRefusedError(action)


def _parse_json_body(request: HttpRequest) -> dict[str, Any]:
    if not request.body:
        return {}
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object.")
    return data


def _parse_date(payload: dict[str, Any], key: str, *, required: bool = False) -> date | None:
    raw = payload.get(key)
    if raw is None or raw == "":
        if required:
            raise ValueError(f"Missing required date field '{key}'.")
        return None
    return date.fromisoformat(str(raw))


def _parse_int(payload: dict[str, Any], key: str) -> int | None:
    raw = payload.get(key)
    if raw is None or raw == "":
        return None
    return int(raw)


def _serialize_hazard(hazard: Hazard) -> dict[str, Any]:
    rating = hazard_services.risk_assessment(hazard.current_severity, hazard.current_likelihood)
    return {
        "id": str(hazard.id),
        "reference": hazard.reference,
        "title": hazard.title,
        "source": hazard.source,
        "scope_context": hazard.scope_context,
        "raised_on": hazard.raised_on.isoformat(),
        "inherent_severity": hazard.inherent_severity,
        "inherent_likelihood": hazard.inherent_likelihood,
        "current_severity": hazard.current_severity,
        "current_likelihood": hazard.current_likelihood,
        "risk_index": rating.index,
        "risk_class": rating.risk_class,
        "appetite_status": hazard_services.appetite_status(hazard.organisation, rating.index),
        "revised_severity": hazard.revised_severity,
        "revised_likelihood": hazard.revised_likelihood,
        "residual_severity": hazard.residual_severity,
        "residual_likelihood": hazard.residual_likelihood,
        "treatment_strategy": hazard.treatment_strategy,
        "owner": hazard.owner,
        "status": hazard.status,
        "closed_on": hazard.closed_on.isoformat() if hazard.closed_on else None,
        "superseded_by_id": str(hazard.superseded_by_id) if hazard.superseded_by_id else None,
    }


def _serialize_control(control: Control) -> dict[str, Any]:
    return {
        "id": str(control.id),
        "reference": control.reference,
        "title": control.title,
        "description": control.description,
        "control_type": control.control_type,
        "owner": control.owner,
        "design_effectiveness": control.design_effectiveness,
        "operating_effectiveness": control.operating_effectiveness,
        "last_assessed_on": (
            control.last_assessed_on.isoformat() if control.last_assessed_on else None
        ),
        "next_review_on": control.next_review_on.isoformat() if control.next_review_on else None,
        "superseded_by_id": str(control.superseded_by_id) if control.superseded_by_id else None,
    }


def _serialize_clause(clause: RegulatoryClause) -> dict[str, Any]:
    return {
        "id": str(clause.id),
        "framework": clause.framework,
        "reference": clause.reference,
        "title": clause.title,
        "clause_type": clause.clause_type,
        "parent_reference": clause.parent_reference,
        "source_amendment": clause.source_amendment,
        "text": clause.text,
        "superseded_by_id": str(clause.superseded_by_id) if clause.superseded_by_id else None,
    }


def _serialize_engagement(engagement: AuditEngagement) -> dict[str, Any]:
    return {
        "id": str(engagement.id),
        "reference": engagement.reference,
        "title": engagement.title,
        "scope": engagement.scope,
        "sampling_plan": engagement.sampling_plan,
        "lead_auditor": engagement.lead_auditor,
        "planned_start": engagement.planned_start.isoformat(),
        "planned_end": engagement.planned_end.isoformat(),
        "actual_start": engagement.actual_start.isoformat() if engagement.actual_start else None,
        "actual_end": engagement.actual_end.isoformat() if engagement.actual_end else None,
        "status": engagement.status,
        "audit_item_id": str(engagement.audit_item_id) if engagement.audit_item_id else None,
        "universe_item_id": (
            str(engagement.universe_item_id) if engagement.universe_item_id else None
        ),
        "superseded_by_id": (
            str(engagement.superseded_by_id) if engagement.superseded_by_id else None
        ),
    }


def _serialize_capa(capa: CAPAItem) -> dict[str, Any]:
    return {
        "id": str(capa.id),
        "reference": capa.reference,
        "action_type": capa.action_type,
        "description": capa.description,
        "owner": capa.owner,
        "due_on": capa.due_on.isoformat(),
        "status": capa.status,
        "completed_on": capa.completed_on.isoformat() if capa.completed_on else None,
        "verified_by": capa.verified_by,
        "verified_on": capa.verified_on.isoformat() if capa.verified_on else None,
        "finding_id": str(capa.finding_id) if capa.finding_id else None,
        "hazard_id": str(capa.hazard_id) if capa.hazard_id else None,
        "superseded_by_id": str(capa.superseded_by_id) if capa.superseded_by_id else None,
    }


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def hazards_collection(request: HttpRequest) -> HttpResponse:
    """List or create hazards for the signed-in user's organisation."""
    user = _user(request)
    org = user.organisation
    if request.method == "GET":
        items = Hazard.objects.filter(organisation=org).select_related("organisation")
        return JsonResponse({"hazards": [_serialize_hazard(h) for h in items]})

    _require_write_action(user, Action.MANAGE_HAZARD_LOG)
    try:
        payload = _parse_json_body(request)
        raised_on = _parse_date(payload, "raised_on", required=True)
        assert raised_on is not None  # noqa: S101
        hazard = hazard_services.add_hazard(
            org,
            reference=str(payload.get("reference", "")),
            title=str(payload.get("title", "")),
            source=str(payload.get("source", "")),
            raised_on=raised_on,
            existing_mitigation=str(payload.get("existing_mitigation", "")),
            current_severity=_parse_int(payload, "current_severity"),
            current_likelihood=_parse_int(payload, "current_likelihood"),
            further_mitigation=str(payload.get("further_mitigation", "")),
            revised_severity=_parse_int(payload, "revised_severity"),
            revised_likelihood=_parse_int(payload, "revised_likelihood"),
            owner=str(payload.get("owner", "")),
            action_due_on=_parse_date(payload, "action_due_on"),
            next_review_on=_parse_date(payload, "next_review_on"),
            scope_context=str(payload.get("scope_context", "")),
            inherent_severity=_parse_int(payload, "inherent_severity"),
            inherent_likelihood=_parse_int(payload, "inherent_likelihood"),
            residual_severity=_parse_int(payload, "residual_severity"),
            residual_likelihood=_parse_int(payload, "residual_likelihood"),
            treatment_strategy=str(payload.get("treatment_strategy", TreatmentStrategy.TREAT)),
            toleration_endorsed_by=str(payload.get("toleration_endorsed_by", "")),
            toleration_endorsed_on=_parse_date(payload, "toleration_endorsed_on"),
            bowtie_causes=str(payload.get("bowtie_causes", "")),
            bowtie_top_event=str(payload.get("bowtie_top_event", "")),
            bowtie_consequences=str(payload.get("bowtie_consequences", "")),
        )
    except (hazard_services.RefusedError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"hazard": _serialize_hazard(hazard)}, status=201)


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def controls_collection(request: HttpRequest) -> HttpResponse:
    """List or create internal controls for the signed-in user's organisation."""
    user = _user(request)
    org = user.organisation
    if request.method == "GET":
        items = Control.objects.filter(organisation=org)
        return JsonResponse({"controls": [_serialize_control(c) for c in items]})

    _require_write_action(user, Action.MANAGE_CONTROLS_AND_CLAUSES)
    try:
        payload = _parse_json_body(request)
        control = compliance_services.add_control(
            org,
            reference=str(payload.get("reference", "")),
            title=str(payload.get("title", "")),
            owner=str(payload.get("owner", "")),
            description=str(payload.get("description", "")),
            control_type=str(payload.get("control_type", ControlType.PREVENTIVE)),
            next_review_on=_parse_date(payload, "next_review_on"),
        )
    except (compliance_services.RefusedError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"control": _serialize_control(control)}, status=201)


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def clauses_collection(request: HttpRequest) -> HttpResponse:
    """List or create regulatory clauses for the signed-in user's organisation."""
    user = _user(request)
    org = user.organisation
    if request.method == "GET":
        items = RegulatoryClause.objects.filter(organisation=org)
        return JsonResponse({"clauses": [_serialize_clause(c) for c in items]})

    _require_write_action(user, Action.MANAGE_CONTROLS_AND_CLAUSES)
    try:
        payload = _parse_json_body(request)
        clause = compliance_services.add_regulatory_clause(
            org,
            framework=str(payload.get("framework", "")),
            reference=str(payload.get("reference", "")),
            title=str(payload.get("title", "")),
            clause_type=str(payload.get("clause_type", ClauseType.IR)),
            parent_reference=str(payload.get("parent_reference", "")),
            source_amendment=str(payload.get("source_amendment", "")),
            text=str(payload.get("text", "")),
        )
    except (compliance_services.RefusedError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"clause": _serialize_clause(clause)}, status=201)


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def engagements_collection(request: HttpRequest) -> HttpResponse:
    """List or start audit engagements for the signed-in user's organisation."""
    user = _user(request)
    org = user.organisation
    if request.method == "GET":
        items = AuditEngagement.objects.filter(organisation=org)
        return JsonResponse({"engagements": [_serialize_engagement(e) for e in items]})

    _require_write_action(user, Action.EXECUTE_AUDIT_ENGAGEMENT)
    try:
        payload = _parse_json_body(request)
        planned_start = _parse_date(payload, "planned_start", required=True)
        planned_end = _parse_date(payload, "planned_end", required=True)
        assert planned_start is not None and planned_end is not None  # noqa: S101
        audit_item = None
        if payload.get("audit_item_id"):
            audit_item = AuditItem.objects.filter(
                organisation=org, pk=UUID(str(payload["audit_item_id"]))
            ).first()
            if audit_item is None:
                raise compliance_services.RefusedError("Audit item not found.")
        universe_item = None
        if payload.get("universe_item_id"):
            universe_item = AuditUniverseItem.objects.filter(
                organisation=org, pk=UUID(str(payload["universe_item_id"]))
            ).first()
            if universe_item is None:
                raise compliance_services.RefusedError("Audit universe item not found.")

        engagement = compliance_services.start_audit_engagement(
            org,
            reference=str(payload.get("reference", "")),
            title=str(payload.get("title", "")),
            lead_auditor=str(payload.get("lead_auditor", "")),
            planned_start=planned_start,
            planned_end=planned_end,
            audit_item=audit_item,
            universe_item=universe_item,
            scope=str(payload.get("scope", "")),
            sampling_plan=str(payload.get("sampling_plan", "")),
            actual_start=_parse_date(payload, "actual_start"),
            status=str(payload.get("status", EngagementStatus.FIELDWORK)),
        )
    except (compliance_services.RefusedError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"engagement": _serialize_engagement(engagement)}, status=201)


@never_cache
@require_http_methods(["GET", "POST"])
@requires(Action.VIEW_RECORDS)
def capa_items_collection(request: HttpRequest) -> HttpResponse:
    """List or create CAPA items for the signed-in user's organisation."""
    user = _user(request)
    org = user.organisation
    if request.method == "GET":
        items = CAPAItem.objects.filter(organisation=org)
        return JsonResponse({"capa_items": [_serialize_capa(c) for c in items]})

    _require_write_action(user, Action.MANAGE_COMPLIANCE_MONITORING)
    try:
        payload = _parse_json_body(request)
        due_on = _parse_date(payload, "due_on", required=True)
        assert due_on is not None  # noqa: S101
        finding = None
        if payload.get("finding_id"):
            finding = Finding.objects.filter(
                organisation=org, pk=UUID(str(payload["finding_id"]))
            ).first()
            if finding is None:
                raise compliance_services.RefusedError("Finding not found.")
        hazard = None
        if payload.get("hazard_id"):
            hazard = Hazard.objects.filter(
                organisation=org, pk=UUID(str(payload["hazard_id"]))
            ).first()
            if hazard is None:
                raise compliance_services.RefusedError("Hazard not found.")

        capa = compliance_services.create_capa_item(
            org,
            reference=str(payload.get("reference", "")),
            description=str(payload.get("description", "")),
            owner=str(payload.get("owner", "")),
            due_on=due_on,
            action_type=str(payload.get("action_type", CAPAActionType.CORRECTIVE)),
            finding=finding,
            hazard=hazard,
        )
    except (compliance_services.RefusedError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"capa_item": _serialize_capa(capa)}, status=201)


@never_cache
@require_GET
@requires(Action.VIEW_RECORDS)
def grc_summary(request: HttpRequest) -> HttpResponse:
    """Return a versioned GRC summary for iPad and offline hangar sync (REQ-435)."""
    user = _user(request)
    org = user.organisation
    as_of = compliance_services.today()

    open_hazards = list(
        Hazard.objects.filter(organisation=org, superseded_by__isnull=True).exclude(
            status=HazardStatus.CLOSED
        )
    )
    above_appetite = sum(
        1
        for h in open_hazards
        if hazard_services.risk_assessment(h.current_severity, h.current_likelihood).index
        > org.risk_appetite_max
    )
    above_tolerance = sum(
        1
        for h in open_hazards
        if hazard_services.risk_assessment(h.current_severity, h.current_likelihood).index
        > org.risk_tolerance_max
    )

    controls = list(Control.objects.filter(organisation=org, superseded_by__isnull=True))
    capas = list(
        CAPAItem.objects.filter(organisation=org, superseded_by__isnull=True).exclude(
            status=CAPAStatus.CLOSED
        )
    )
    overdue_capas = sum(1 for c in capas if c.due_on < as_of)

    return JsonResponse(
        {
            "api_version": "1.0",
            "organisation_id": str(org.id),
            "as_of": as_of.isoformat(),
            "risk_appetite_max": org.risk_appetite_max,
            "risk_tolerance_max": org.risk_tolerance_max,
            "hazards": {
                "open": len(open_hazards),
                "above_appetite": above_appetite,
                "above_tolerance": above_tolerance,
            },
            "controls": {
                "total": len(controls),
                "operating_effective": sum(
                    1
                    for c in controls
                    if c.operating_effectiveness == EffectivenessRating.EFFECTIVE
                ),
                "operating_ineffective": sum(
                    1
                    for c in controls
                    if c.operating_effectiveness == EffectivenessRating.INEFFECTIVE
                ),
            },
            "capas": {
                "open": len(capas),
                "overdue": overdue_capas,
            },
        }
    )
