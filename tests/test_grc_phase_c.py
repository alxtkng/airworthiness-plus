"""Tests for Phase C GRC & Audit UI/UX patterns and WCAG 2.2 AA compliance (REQ-383 to REQ-441)."""

from datetime import date

import pytest

from airworthiness_plus.compliance import services as compliance_services
from airworthiness_plus.compliance.models import (
    ArtefactType,
    ClauseType,
    ControlType,
    EffectivenessRating,
    RegulatoryFramework,
)
from airworthiness_plus.hazards import services as hazard_services
from airworthiness_plus.hazards.models import TreatmentStrategy
from airworthiness_plus.history.session import working_for
from tests.support import Sample, signed_in

pytestmark = pytest.mark.django_db


def test_grc_ui_patterns_and_wcag_structure(sample: Sample) -> None:
    """Verify all 5 GRC/Audit UX patterns render with WCAG 2.2 AA structural attributes."""
    with working_for(sample.ours.id, sample.administrator.id):
        clause = compliance_services.add_regulatory_clause(
            sample.ours,
            framework=RegulatoryFramework.PART_CAO,
            reference="CAO.A.100(b)",
            title="Independent Quality Audits",
            clause_type=ClauseType.IR,
        )
        control = compliance_services.add_control(
            sample.ours,
            reference="CTRL-UI-1",
            title="Annual Quality Audit",
            owner="Compliance Monitoring Manager",
            control_type=ControlType.DETECTIVE,
        )
        compliance_services.link_control_to_clause(control, clause=clause)
        compliance_services.assess_control(
            control,
            assessed_on=date(2026, 11, 18),
            assessor="Independent Auditor",
            design_effectiveness=EffectivenessRating.EFFECTIVE,
            operating_effectiveness=EffectivenessRating.EFFECTIVE,
        )
        hazard = hazard_services.add_hazard(
            sample.ours,
            reference="HAZ-UI-1",
            title="Unverified Rigging",
            source="Safety Report",
            raised_on=date(2026, 11, 18),
            current_severity=4,
            current_likelihood=3,
            further_mitigation="Dual inspection",
            action_due_on=date(2026, 12, 1),
            owner="CAM",
            treatment_strategy=TreatmentStrategy.TREAT,
        )
        hazard_services.link_hazard_control(hazard, control=control)
        eng = compliance_services.start_audit_engagement(
            sample.ours,
            reference="ENG-UI-1",
            title="Part-CAO Quality Audit",
            lead_auditor="Independent Auditor",
            planned_start=date(2026, 11, 10),
            planned_end=date(2026, 11, 18),
        )
        wp = compliance_services.add_workpaper(
            eng,
            reference="WP-UI-1",
            title="Sampling Plan",
            prepared_by="Independent Auditor",
            prepared_on=date(2026, 11, 15),
        )
        compliance_services.attach_evidence_artefact(
            sample.ours,
            reference="EV-UI-1",
            title="Signed Checklist",
            collected_by="Independent Auditor",
            collected_on=date(2026, 11, 15),
            artefact_type=ArtefactType.DOCUMENT,
            workpaper=wp,
            content_bytes=b"evidence",
        )

    client = signed_in(sample.administrator)

    # 1 & 3. 5x5 Risk Matrix Heatmap, Appetite/Tolerance, and High-Density Risk Register
    hazards_resp = client.get("/management-system/hazards/", secure=True)
    assert hazards_resp.status_code == 200
    hazards_html = hazards_resp.content.decode()
    assert 'class="risk-cell-unacceptable"' in hazards_html
    assert "Risk Appetite" in hazards_html
    assert "Risk Tolerance" in hazards_html
    assert 'role="status"' in hazards_html
    assert 'scope="col"' in hazards_html

    # 2. Control-to-Regulation Cross-Mapping View
    controls_resp = client.get("/management-system/compliance-monitoring/controls/", secure=True)
    assert controls_resp.status_code == 200
    controls_html = controls_resp.content.decode()
    assert "CTRL-UI-1" in controls_html
    assert "CAO.A.100(b)" in controls_html
    assert "Effective" in controls_html

    # 4. Evidence & Workpaper Drawer on Engagement Detail
    eng_resp = client.get(
        f"/management-system/compliance-monitoring/engagements/{eng.id}/", secure=True
    )
    assert eng_resp.status_code == 200
    eng_html = eng_resp.content.decode()
    assert 'class="evidence-drawer"' in eng_html
    assert "WP-UI-1" in eng_html
    assert "EV-UI-1" in eng_html

    # 5. CAPA / Finding Remediation Kanban & Table Toggle
    board_resp = client.get("/management-system/actions/?layout=board", secure=True)
    assert board_resp.status_code == 200
    board_html = board_resp.content.decode()
    assert 'class="capa-board"' in board_html
    assert 'role="status"' in board_html
    assert "HAZ-UI-1" in board_html
