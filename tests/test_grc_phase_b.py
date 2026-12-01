"""Tests for Phase B GRC services, xlsx import, CAPA, and /api/v1/grc/ (REQ-433 to REQ-441)."""

import json
from datetime import date
from pathlib import Path

import pytest

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Role
from airworthiness_plus.accounts.users import add_user
from airworthiness_plus.actions.services import open_actions
from airworthiness_plus.compliance import services as compliance_services
from airworthiness_plus.compliance.models import (
    ArtefactType,
    CAPAActionType,
    ClauseType,
    ControlType,
    EffectivenessRating,
    RegulatoryClause,
    RegulatoryFramework,
)
from airworthiness_plus.hazards import services as hazard_services
from airworthiness_plus.hazards.models import TreatmentStrategy
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation, Privilege
from airworthiness_plus.organisations.provisioning import provision_organisation
from tests.conftest import as_owner
from tests.support import signed_in

XLSX_PATH = Path(__file__).resolve().parent.parent.parent / "EU_1321_2014_Regulations.xlsx"


@pytest.fixture
def grc_org(db: None) -> tuple[Organisation, User, User]:
    with as_owner():
        org, admin = provision_organisation(
            name="Phase B Test Org",
            approval_reference="UK.CAO.0123",
            privileges=[
                Privilege.MAINTENANCE,
                Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT,
                Privilege.AIRWORTHINESS_REVIEW,
            ],
            scope_of_work="Aeroplanes 2,730 Kilograms Maximum Take-Off Mass or Less",
            first_user_username="phaseb-admin@example.test",
            first_user_full_name="Phase B Admin",
        )
    with working_for(org.pk, admin.pk):
        auditor = add_user(
            organisation=org,
            username="phaseb-auditor@example.test",
            full_name="Independent Auditor",
            roles=[Role.INDEPENDENT_AUDITOR],
            password="phaseb-auditor-pass-1234",  # noqa: S106
        )
        auditor.password_must_change = False
        auditor.save(update_fields=["password_must_change"])
    return org, admin, auditor


def test_import_part_145_clauses_from_xlsx_is_idempotent(
    grc_org: tuple[Organisation, User, User],
) -> None:
    """REQ-438: Part-145 clauses import from EU_1321_2014_Regulations.xlsx without duplicates."""
    org, admin, _ = grc_org
    if not XLSX_PATH.exists():
        pytest.skip("EU_1321_2014_Regulations.xlsx not present in workspace parent")
    with working_for(org.pk, admin.pk):
        first = compliance_services.import_part_145_clauses_from_xlsx(org, XLSX_PATH)
        assert len(first) > 100
        assert RegulatoryClause.objects.filter(
            organisation=org, framework=RegulatoryFramework.PART_145, reference="145.A.10"
        ).exists()
        second = compliance_services.import_part_145_clauses_from_xlsx(org, XLSX_PATH)
        assert second == []


def test_control_assessment_and_capa_separation_of_duties(
    grc_org: tuple[Organisation, User, User],
) -> None:
    """REQ-434, REQ-439, REQ-441: Assessor and CAPA verifier must be independent of owner."""
    org, admin, _ = grc_org
    with working_for(org.pk, admin.pk):
        clause = compliance_services.add_regulatory_clause(
            org,
            framework=RegulatoryFramework.PART_CAO,
            reference="CAO.A.100(b)",
            title="Independent Audits",
            clause_type=ClauseType.IR,
        )
        control = compliance_services.add_control(
            org,
            reference="CTRL-100",
            title="Annual Quality Audit",
            owner="Lucy Grant",
            control_type=ControlType.DETECTIVE,
        )
        compliance_services.link_control_to_clause(control, clause=clause)

        with pytest.raises(compliance_services.RefusedError, match="independent"):
            compliance_services.assess_control(
                control,
                assessed_on=date(2026, 11, 18),
                assessor="Lucy Grant",
                design_effectiveness=EffectivenessRating.EFFECTIVE,
                operating_effectiveness=EffectivenessRating.EFFECTIVE,
            )

        assessment = compliance_services.assess_control(
            control,
            assessed_on=date(2026, 11, 18),
            assessor="Independent Auditor",
            design_effectiveness=EffectivenessRating.EFFECTIVE,
            operating_effectiveness=EffectivenessRating.PARTIALLY_EFFECTIVE,
        )
        control.refresh_from_db()
        assert control.design_effectiveness == EffectivenessRating.EFFECTIVE
        assert control.operating_effectiveness == EffectivenessRating.PARTIALLY_EFFECTIVE

        hazard = hazard_services.add_hazard(
            org,
            reference="HAZ-100",
            title="Missed AD Check",
            source="Safety Report",
            raised_on=date(2026, 11, 10),
            current_severity=4,
            current_likelihood=3,
            further_mitigation="Weekly AD review",
            action_due_on=date(2026, 12, 1),
            owner="Lucy Grant",
            treatment_strategy=TreatmentStrategy.TREAT,
        )
        hazard_services.link_hazard_control(hazard, control=control)

        capa = compliance_services.create_capa_item(
            org,
            reference="CAPA-100",
            description="Automate AD tracking reminder",
            owner="Lucy Grant",
            due_on=date(2026, 11, 25),
            action_type=CAPAActionType.PREVENTIVE,
            hazard=hazard,
        )
        actions = open_actions(org, show="capa")
        assert any(a.source_label == "CAPA CAPA-100" for a in actions)

        compliance_services.submit_capa_for_verification(capa, completed_on=date(2026, 11, 18))
        with pytest.raises(compliance_services.RefusedError, match="independent"):
            compliance_services.verify_and_close_capa_item(
                capa, verified_by="Lucy Grant", verified_on=date(2026, 11, 19)
            )
        closed = compliance_services.verify_and_close_capa_item(
            capa, verified_by="Independent Auditor", verified_on=date(2026, 11, 19)
        )
        assert closed.verified_by == "Independent Auditor"
        assert assessment.control == control

        eng = compliance_services.start_audit_engagement(
            org,
            reference="ENG-100",
            title="AD Process Audit",
            lead_auditor="Independent Auditor",
            planned_start=date(2026, 11, 1),
            planned_end=date(2026, 11, 18),
        )
        wp = compliance_services.add_workpaper(
            eng,
            reference="WP-100",
            title="AD Sample",
            prepared_by="Independent Auditor",
            prepared_on=date(2026, 11, 15),
        )
        artefact = compliance_services.attach_evidence_artefact(
            org,
            reference="EV-100",
            title="AD Log Export",
            collected_by="Independent Auditor",
            collected_on=date(2026, 11, 15),
            artefact_type=ArtefactType.RECORD_EXPORT,
            workpaper=wp,
            content_bytes=b"sample-evidence",
        )
        assert len(artefact.sha256_digest) == 64


def test_api_v1_grc_summary_and_collections_with_role_isolation(
    grc_org: tuple[Organisation, User, User],
) -> None:
    """REQ-435: Versioned /api/v1/grc/ endpoints enforce roles and organisation isolation."""
    org, admin, auditor = grc_org
    with as_owner():
        other_org, _ = provision_organisation(
            name="Other GRC Org",
            approval_reference="UK.CAO.0999",
            privileges=[Privilege.MAINTENANCE],
            scope_of_work="Aeroplanes 2,730 Kilograms Maximum Take-Off Mass or Less",
            first_user_username="other-admin@example.test",
            first_user_full_name="Other Admin",
        )

    admin_client = signed_in(admin)
    resp = admin_client.post(
        "/api/v1/grc/hazards/",
        data=json.dumps(
            {
                "reference": "HAZ-API-1",
                "title": "API Hazard",
                "source": "Audit",
                "raised_on": "2026-11-18",
                "current_severity": 4,
                "current_likelihood": 3,
                "further_mitigation": "Add check",
                "action_due_on": "2026-12-01",
                "owner": "CAM",
            }
        ),
        content_type="application/json",
        secure=True,
    )
    assert resp.status_code == 201
    assert resp.json()["hazard"]["appetite_status"] == "Exceeds Tolerance"

    # Independent Auditor cannot create hazards (read-only on hazards)
    auditor_client = signed_in(auditor)
    refused = auditor_client.post(
        "/api/v1/grc/hazards/",
        data=json.dumps({"reference": "HAZ-API-2"}),
        content_type="application/json",
        secure=True,
    )
    assert refused.status_code == 403

    summary = auditor_client.get("/api/v1/grc/summary/", secure=True)
    assert summary.status_code == 200
    body = summary.json()
    assert body["api_version"] == "1.0"
    assert body["organisation_id"] == str(org.id)
    assert body["hazards"]["open"] == 1
    assert body["hazards"]["above_tolerance"] == 1
    assert str(other_org.id) != body["organisation_id"]
