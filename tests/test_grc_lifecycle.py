"""Tests for GRC governance, controls, risk lifecycle, audit, and API v1 (REQ-434 to REQ-441)."""

import hashlib
import json
from datetime import date

import pytest

from airworthiness_plus.compliance import services as compliance_services
from airworthiness_plus.compliance.models import (
    ArtefactType,
    CAPAActionType,
    CAPAStatus,
    ClauseType,
    ControlType,
    EffectivenessRating,
    FindingLevel,
    LineOfDefence,
    RCAMethod,
    RegulatoryFramework,
    RiskTier,
)
from airworthiness_plus.hazards import services as hazard_services
from airworthiness_plus.hazards.models import HazardStatus, TreatmentStrategy
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations import services as org_services
from tests.support import Sample, signed_in

pytestmark = pytest.mark.django_db


def test_risk_appetite_and_toleration_enforcement(sample: Sample) -> None:
    """REQ-436, REQ-437: Risk appetite bounds and toleration endorsement above appetite."""
    with working_for(sample.ours.id, sample.lucy.id):
        with pytest.raises(ValueError):
            org_services.set_risk_appetite(sample.ours, risk_appetite_max=12, risk_tolerance_max=8)
        org = org_services.set_risk_appetite(sample.ours, risk_appetite_max=4, risk_tolerance_max=9)
        assert hazard_services.appetite_status(org, 4) == "Within Appetite"
        assert hazard_services.appetite_status(org, 6) == "Within Tolerance"
        assert hazard_services.appetite_status(org, 12) == "Exceeds Tolerance"

        hazard = hazard_services.add_hazard(
            org,
            reference="2026-H90",
            title="Unapproved tooling calibration drift",
            source="Safety Report",
            scope_context="Part-145 Base Maintenance",
            raised_on=date(2026, 11, 18),
            inherent_severity=3,
            inherent_likelihood=2,
            treatment_strategy=TreatmentStrategy.TOLERATE,
            bowtie_causes="Missed calibration recall",
            bowtie_top_event="Out-of-calibration torque wrench used",
            bowtie_consequences="Incorrect fastener torque",
            owner="Safety Manager",
        )
        assert hazard.current_severity == 3
        assert hazard.inherent_severity == 3

        hazard_services.record_second_assessment(
            hazard,
            second_assessor="Independent Reviewer",
            residual_severity=3,
            residual_likelihood=2,
            endorsed_by="Accountable Manager",
            endorsed_on=date(2026, 11, 18),
        )
        with pytest.raises(hazard_services.RefusedError, match="toleration"):
            hazard_services.close_hazard(hazard, closed_on=date(2026, 11, 18))

        hazard.toleration_endorsed_by = "Accountable Manager"
        hazard.toleration_endorsed_on = date(2026, 11, 18)
        hazard.save()
        closed = hazard_services.close_hazard(hazard, closed_on=date(2026, 11, 18))
        assert closed.status == HazardStatus.CLOSED


def test_controls_clauses_and_hazard_cross_mapping(sample: Sample) -> None:
    """REQ-437, REQ-438, REQ-439: Clauses, Controls, Assessments, and Hazard links."""
    with working_for(sample.ours.id, sample.lucy.id):
        clause = compliance_services.add_regulatory_clause(
            sample.ours,
            framework=RegulatoryFramework.PART_CAO,
            reference="CAO.A.100(b)",
            title="Independent compliance monitoring",
            clause_type=ClauseType.IR,
        )
        control = compliance_services.add_control(
            sample.ours,
            reference="CTRL-001",
            title="Annual independent audit programme",
            control_type=ControlType.DETECTIVE,
            owner="Compliance Monitoring Manager",
        )
        link = compliance_services.link_control_to_clause(control, clause)
        assert link.clause_id == clause.id

        with pytest.raises(compliance_services.RefusedError, match="independent"):
            compliance_services.assess_control(
                control,
                assessed_on=date(2026, 11, 18),
                assessed_by="Compliance Monitoring Manager",
                design_effectiveness=EffectivenessRating.EFFECTIVE,
                operating_effectiveness=EffectivenessRating.EFFECTIVE,
            )

        assessment = compliance_services.assess_control(
            control,
            assessed_on=date(2026, 11, 18),
            assessed_by="Independent Auditor",
            design_effectiveness=EffectivenessRating.EFFECTIVE,
            operating_effectiveness=EffectivenessRating.PARTIALLY_EFFECTIVE,
            notes="Sampled 10 work packages.",
        )
        control.refresh_from_db()
        assert assessment.operating_effectiveness == EffectivenessRating.PARTIALLY_EFFECTIVE
        assert control.design_effectiveness == EffectivenessRating.EFFECTIVE

        hazard = hazard_services.add_hazard(
            sample.ours,
            reference="2026-H91",
            title="Audit schedule slip",
            source="Compliance Monitoring",
            raised_on=date(2026, 11, 18),
            current_severity=2,
            current_likelihood=2,
            owner="Safety Manager",
        )
        hcl = hazard_services.link_hazard_control(hazard, control, barrier_role="Detective")
        assert hcl.barrier_role == "Detective"


def test_audit_engagement_workpaper_evidence_and_capa_separation_of_duties(
    sample: Sample,
) -> None:
    """REQ-434, REQ-440, REQ-441: Full ISO 19011/IIA audit lifecycle and CAPA SoD."""
    with working_for(sample.ours.id, sample.lucy.id):
        universe = compliance_services.add_audit_universe_item(
            sample.ours,
            reference="AU-01",
            process_area="Part-ML Airworthiness Reviews",
            owner="Continuing Airworthiness Manager",
            risk_tier=RiskTier.HIGH,
            line_of_defence=LineOfDefence.THIRD,
        )
        with pytest.raises(compliance_services.RefusedError, match="independent"):
            compliance_services.start_audit_engagement(
                sample.ours,
                reference="ENG-2026-01",
                title="2026 ARC Audit",
                lead_auditor="Continuing Airworthiness Manager",
                planned_start=date(2026, 11, 18),
                planned_end=date(2026, 11, 25),
                universe_item=universe,
            )

        engagement = compliance_services.start_audit_engagement(
            sample.ours,
            reference="ENG-2026-01",
            title="2026 ARC Audit",
            lead_auditor="Independent Auditor",
            planned_start=date(2026, 11, 18),
            planned_end=date(2026, 11, 25),
            universe_item=universe,
        )
        workpaper = compliance_services.add_workpaper(
            engagement,
            reference="WP-01",
            title="Sampled 5 ARC files",
            procedure="Verify Form 15c issuance and 90-day window.",
            conclusion="One minor documentation observation.",
            prepared_by="Independent Auditor",
            prepared_on=date(2026, 11, 18),
        )
        raw_bytes = b"ARC-evidence-sample-2026"
        expected_digest = hashlib.sha256(raw_bytes).hexdigest()
        artefact = compliance_services.attach_evidence_artefact(
            sample.ours,
            reference="EV-01",
            title="Form 15c scan",
            artefact_type=ArtefactType.DOCUMENT,
            collected_by="Independent Auditor",
            collected_on=date(2026, 11, 18),
            workpaper=workpaper,
            content_bytes=raw_bytes,
        )
        assert artefact.sha256_digest == expected_digest

        finding = compliance_services.raise_finding(
            sample.ours,
            reference="2026-OBS1",
            title="Checklist cross-reference formatting",
            level=FindingLevel.OBSERVATION,
            raised_on=date(2026, 11, 18),
            owner="Continuing Airworthiness Manager",
            due_on=date(2026, 12, 18),
            engagement=engagement,
            rca_method=RCAMethod.FIVE_WHYS,
            preventive_action_plan="Standardise template header.",
        )
        capa = compliance_services.create_capa_item(
            sample.ours,
            reference="CAPA-2026-01",
            description="Update ARC checklist template",
            action_type=CAPAActionType.PREVENTIVE,
            owner="Continuing Airworthiness Manager",
            due_on=date(2026, 12, 10),
            finding=finding,
        )
        compliance_services.submit_capa_for_verification(
            capa,
            completed_on=date(2026, 11, 20),
        )
        with pytest.raises(compliance_services.RefusedError, match="independent"):
            compliance_services.verify_and_close_capa_item(
                capa,
                verified_on=date(2026, 11, 21),
                verified_by="Continuing Airworthiness Manager",
            )
        closed_capa = compliance_services.verify_and_close_capa_item(
            capa,
            verified_on=date(2026, 11, 21),
            verified_by="Independent Auditor",
        )
        assert closed_capa.status == CAPAStatus.CLOSED


def test_grc_api_v1_endpoints(sample: Sample) -> None:
    """REQ-435: Versioned /api/v1/grc/ endpoints enforce roles and return JSON."""
    client = signed_in(sample.lucy)

    resp = client.post(
        "/api/v1/grc/hazards/",
        data=json.dumps(
            {
                "reference": "2026-API1",
                "title": "API hazard test",
                "source": "Audit",
                "raised_on": "2026-11-18",
                "current_severity": 2,
                "current_likelihood": 2,
                "owner": "Safety Manager",
            }
        ),
        content_type="application/json",
        secure=True,
    )
    assert resp.status_code == 201
    assert resp.json()["hazard"]["reference"] == "2026-API1"

    get_resp = client.get("/api/v1/grc/hazards/", secure=True)
    assert get_resp.status_code == 200
    assert any(item["reference"] == "2026-API1" for item in get_resp.json()["hazards"])

    # Administrator cannot manage controls/clauses (Three Lines REQ-433)
    clause_resp = client.post(
        "/api/v1/grc/clauses/",
        data=json.dumps(
            {
                "framework": "Part-CAO",
                "reference": "CAO.A.100",
                "title": "Quality system",
            }
        ),
        content_type="application/json",
        secure=True,
    )
    assert clause_resp.status_code == 403


def test_grc_phase_c_ui_views(sample: Sample) -> None:
    """Phase C UI: Controls cross-mapping, Audit Engagements/Evidence, and CAPA board."""
    with working_for(sample.ours.id, sample.lucy.id):
        hazard_services.add_hazard(
            sample.ours,
            reference="2026-UI1",
            title="UI board hazard",
            source="Safety Report",
            raised_on=date(2026, 11, 18),
            current_severity=3,
            current_likelihood=3,
            further_mitigation="Inspect fastener torque.",
            action_due_on=date(2026, 12, 10),
            owner="Safety Manager",
        )
    client = signed_in(sample.lucy)

    controls_resp = client.get("/management-system/compliance-monitoring/controls/", secure=True)
    assert controls_resp.status_code == 200
    assert "Controls and Clauses" in controls_resp.content.decode()

    eng_resp = client.get("/management-system/compliance-monitoring/engagements/", secure=True)
    assert eng_resp.status_code == 200
    assert "Audit Engagements" in eng_resp.content.decode()

    hazards_resp = client.get("/management-system/hazards/", secure=True)
    assert hazards_resp.status_code == 200
    assert "Risk Appetite" in hazards_resp.content.decode()

    actions_board_resp = client.get("/management-system/actions/?layout=board", secure=True)
    assert actions_board_resp.status_code == 200
    assert "capa-board" in actions_board_resp.content.decode()
