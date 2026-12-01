"""Tests for Phase A GRC governance, controls, and audit models (REQ-433 to REQ-442)."""

from datetime import date

import pytest
from django.db import IntegrityError, transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import MATRIX, Action, Role, permitted
from airworthiness_plus.compliance.models import (
    ArtefactType,
    AuditEngagement,
    AuditUniverseItem,
    CAPAActionType,
    CAPAItem,
    CAPAStatus,
    ClauseType,
    Control,
    ControlAssessment,
    ControlClauseLink,
    ControlType,
    EffectivenessRating,
    EvidenceArtefact,
    Finding,
    FindingLevel,
    LineOfDefence,
    RCAMethod,
    RegulatoryClause,
    RegulatoryFramework,
    RiskTier,
    Workpaper,
)
from airworthiness_plus.hazards.models import Hazard, HazardControlLink, TreatmentStrategy
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation, Privilege
from airworthiness_plus.organisations.provisioning import provision_organisation
from tests.conftest import as_owner


@pytest.fixture
def org_and_user(db: None) -> tuple[Organisation, User]:
    with as_owner():
        organisation, user = provision_organisation(
            name="GRC Test Organisation",
            approval_reference="UK.CAO.0099",
            privileges=[
                Privilege.MAINTENANCE,
                Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT,
                Privilege.AIRWORTHINESS_REVIEW,
            ],
            scope_of_work="Aeroplanes 2,730 Kilograms Maximum Take-Off Mass or Less",
            first_user_username="grc-admin@example.test",
            first_user_full_name="GRC Admin",
        )
    return organisation, user


def test_three_lines_roles_and_actions() -> None:
    """REQ-433: Three Lines roles and granular GRC actions exist in Role and MATRIX."""
    assert Role.COMPLIANCE_MONITORING_MANAGER in Role.values
    assert Role.SAFETY_MANAGER in Role.values
    assert Role.INDEPENDENT_AUDITOR in Role.values
    assert Action.MANAGE_CONTROLS_AND_CLAUSES in MATRIX
    assert Action.EXECUTE_AUDIT_ENGAGEMENT in MATRIX
    assert Action.VERIFY_COMPLIANCE_FINDING in MATRIX
    assert permitted([Role.SAFETY_MANAGER], Action.MANAGE_HAZARD_LOG)
    assert permitted([Role.COMPLIANCE_MONITORING_MANAGER], Action.MANAGE_COMPLIANCE_MONITORING)
    assert permitted([Role.INDEPENDENT_AUDITOR], Action.EXECUTE_AUDIT_ENGAGEMENT)


def test_only_independent_lines_verify_findings() -> None:
    """REQ-434: First-line operational roles cannot verify compliance findings."""
    allowed = MATRIX[Action.VERIFY_COMPLIANCE_FINDING]
    assert allowed == frozenset({Role.COMPLIANCE_MONITORING_MANAGER, Role.INDEPENDENT_AUDITOR})
    assert not permitted([Role.CONTINUING_AIRWORTHINESS_MANAGER], Action.VERIFY_COMPLIANCE_FINDING)
    assert not permitted([Role.ADMINISTRATOR], Action.VERIFY_COMPLIANCE_FINDING)


def test_organisation_risk_appetite_and_tolerance_constraints(
    org_and_user: tuple[Organisation, User],
) -> None:
    """REQ-436: Risk appetite and tolerance stay within 1..25 and appetite <= tolerance."""
    org, user = org_and_user
    assert org.risk_appetite_max == 4
    assert org.risk_tolerance_max == 9
    with working_for(org.pk, user.pk):
        with pytest.raises(IntegrityError), transaction.atomic():
            Organisation.objects.filter(pk=org.pk).update(
                risk_appetite_max=12, risk_tolerance_max=8
            )
        with pytest.raises(IntegrityError), transaction.atomic():
            Organisation.objects.filter(pk=org.pk).update(risk_tolerance_max=26)


def test_regulatory_clause_and_control_cross_mapping(
    org_and_user: tuple[Organisation, User],
) -> None:
    """REQ-438, REQ-439: Clauses, controls, M2M links, and effectiveness assessments."""
    org, user = org_and_user
    with working_for(org.pk, user.pk):
        clause = RegulatoryClause.objects.create(
            organisation=org,
            framework=RegulatoryFramework.PART_CAO,
            reference="CAO.A.100(b)",
            title="Quality System Independent Audits",
            clause_type=ClauseType.IR,
        )
        control = Control.objects.create(
            organisation=org,
            reference="CTRL-001",
            title="Independent Compliance Audit Schedule",
            control_type=ControlType.DETECTIVE,
            owner="Compliance Monitoring Manager",
            design_effectiveness=EffectivenessRating.EFFECTIVE,
            operating_effectiveness=EffectivenessRating.PARTIALLY_EFFECTIVE,
        )
        link = ControlClauseLink.objects.create(
            organisation=org,
            control=control,
            clause=clause,
            rationale="Satisfies annual independent audit requirement",
        )
        assessment = ControlAssessment.objects.create(
            organisation=org,
            control=control,
            assessed_on=date(2026, 11, 18),
            assessor="Independent Auditor",
            design_effectiveness=EffectivenessRating.EFFECTIVE,
            operating_effectiveness=EffectivenessRating.EFFECTIVE,
        )
        assert link.control == control
        assert link.clause == clause
        assert assessment.control == control


def test_hazard_inherent_residual_bowtie_and_control_link(
    org_and_user: tuple[Organisation, User],
) -> None:
    """REQ-437: Hazard supports Inherent/Residual risk, 4 Ts, Bowtie, and Control links."""
    org, user = org_and_user
    with working_for(org.pk, user.pk):
        control = Control.objects.create(
            organisation=org,
            reference="CTRL-002",
            title="Dual Independent Inspection on Flight Controls",
            control_type=ControlType.PREVENTIVE,
            owner="Maintenance Manager",
        )
        hazard = Hazard.objects.create(
            organisation=org,
            reference="HAZ-2026-010",
            title="Unverified Flight Control Rigging",
            source="Safety Report SR-2026-015",
            scope_context="Base maintenance Part-ML aircraft",
            raised_on=date(2026, 11, 18),
            inherent_severity=5,
            inherent_likelihood=3,
            current_severity=5,
            current_likelihood=3,
            residual_severity=5,
            residual_likelihood=1,
            treatment_strategy=TreatmentStrategy.TREAT,
            bowtie_causes="Single-person rigging without independent check",
            bowtie_top_event="Incorrect control surface travel",
            bowtie_consequences="Loss of control in flight",
            owner="Continuing Airworthiness Manager",
        )
        link = HazardControlLink.objects.create(
            organisation=org,
            hazard=hazard,
            control=control,
            barrier_role="Preventive Barrier",
        )
        assert link.hazard == hazard
        assert hazard.treatment_strategy == TreatmentStrategy.TREAT


def test_audit_universe_engagement_workpaper_and_evidence(
    org_and_user: tuple[Organisation, User],
) -> None:
    """REQ-440: Full ISO 19011 audit lifecycle records are created and protected."""
    org, user = org_and_user
    with working_for(org.pk, user.pk):
        universe = AuditUniverseItem.objects.create(
            organisation=org,
            reference="AU-01",
            process_area="Airworthiness Directives",
            line_of_defence=LineOfDefence.FIRST,
            risk_tier=RiskTier.HIGH,
            frequency_months=12,
            owner="Continuing Airworthiness Manager",
        )
        engagement = AuditEngagement.objects.create(
            organisation=org,
            universe_item=universe,
            reference="ENG-2026-01",
            title="Annual Airworthiness Directive Compliance Audit",
            scope="All Part-ML aircraft in fleet",
            sampling_plan="100% of mandatory directives issued in 2026",
            lead_auditor="Independent Auditor",
            planned_start=date(2026, 11, 10),
            planned_end=date(2026, 11, 18),
        )
        workpaper = Workpaper.objects.create(
            organisation=org,
            engagement=engagement,
            reference="WP-01",
            title="Directive Assessment Sampling",
            prepared_by="Independent Auditor",
            prepared_on=date(2026, 11, 15),
        )
        artefact = EvidenceArtefact.objects.create(
            organisation=org,
            workpaper=workpaper,
            reference="EV-01",
            title="Signed Directive Assessment Export",
            artefact_type=ArtefactType.RECORD_EXPORT,
            sha256_digest="a" * 64,
            collected_by="Independent Auditor",
            collected_on=date(2026, 11, 15),
        )
        assert artefact.workpaper == workpaper


def test_finding_observation_and_capa_lifecycle_constraints(
    org_and_user: tuple[Organisation, User],
) -> None:
    """REQ-441: Finding supports Observation and RCA; CAPAItem enforces verification on closure."""
    org, user = org_and_user
    with working_for(org.pk, user.pk):
        finding = Finding.objects.create(
            organisation=org,
            reference="2026-OBS-01",
            title="Minor delay in logging pilot-owner tyre change",
            level=FindingLevel.OBSERVATION,
            raised_on=date(2026, 11, 18),
            owner="Planning and Records",
            due_on=date(2026, 12, 18),
            rca_method=RCAMethod.FIVE_WHYS,
            preventive_action_plan="Add automated 21-day reminder",
        )
        assert finding.level == FindingLevel.OBSERVATION

        with pytest.raises(IntegrityError), transaction.atomic():
            CAPAItem.objects.create(
                organisation=org,
                finding=finding,
                reference="CAPA-001",
                action_type=CAPAActionType.PREVENTIVE,
                description="Add automated reminder",
                owner="Planning and Records",
                due_on=date(2026, 12, 18),
                status=CAPAStatus.CLOSED,
            )

        capa = CAPAItem.objects.create(
            organisation=org,
            finding=finding,
            reference="CAPA-002",
            action_type=CAPAActionType.PREVENTIVE,
            description="Add automated reminder",
            owner="Planning and Records",
            due_on=date(2026, 12, 18),
            status=CAPAStatus.CLOSED,
            verified_by="Independent Auditor",
            verified_on=date(2026, 11, 20),
        )
        assert capa.status == CAPAStatus.CLOSED
