"""Compliance Monitoring tests: audit programme and findings (REQ-420 to REQ-425)."""

from datetime import date, timedelta

import pytest

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Role
from airworthiness_plus.compliance import services
from airworthiness_plus.compliance.models import (
    AuditItem,
    AuditMethod,
    AuditReport,
    AuditType,
    ConclusionRating,
    Finding,
    FindingLevel,
    FindingStatus,
)
from airworthiness_plus.history.models import RecordsAreNeverDeletedError
from airworthiness_plus.history.session import working_for
from tests.support import Sample, get, page, post, signed_in

pytestmark = pytest.mark.django_db


def test_audit_programme_plan_and_complete(sample: Sample, monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-420: Audit programme tracks plan, completion, and 12-month next due."""
    monkeypatch.setattr(services, "today", lambda: date(2026, 11, 18))
    client = signed_in(sample.lucy)

    response = post(
        client,
        "/management-system/compliance-monitoring/audits/plan/",
        area="Maintenance Records",
        audit_type=AuditType.PLANNED,
        planned_on="2026-12-01",
        auditor="Compliance Monitoring Manager",
    )
    assert response.status_code == 302

    with working_for(sample.ours.id, sample.lucy.id):
        audit = AuditItem.objects.get(area="Maintenance Records")
        assert audit.auditor == "Compliance Monitoring Manager"
        assert audit.completed_on is None

    complete_response = post(
        client,
        f"/management-system/compliance-monitoring/audits/{audit.id}/complete/",
        completed_on="2026-11-18",
    )
    assert complete_response.status_code == 302

    with working_for(sample.ours.id, sample.lucy.id):
        audit.refresh_from_db()
        assert audit.completed_on == date(2026, 11, 18)
        assert audit.next_due_on == date(2027, 11, 18)


def test_compliance_monitoring_system_requires_independent_auditor(sample: Sample) -> None:
    """REQ-421: Auditing Compliance Monitoring System requires an independent auditor."""
    with working_for(sample.ours.id, sample.lucy.id):
        with pytest.raises(services.RefusedError, match="independent auditor"):
            services.plan_audit(
                sample.ours,
                area="Compliance Monitoring System",
                audit_type=AuditType.PLANNED,
                planned_on=date(2026, 11, 25),
                auditor="Compliance Monitoring Manager",
            )


def test_level_1_and_level_2_finding_rules(sample: Sample) -> None:
    """REQ-422, REQ-423: Level 1 requires immediate action; Level 2 due within 3 months."""
    with working_for(sample.ours.id, sample.lucy.id):
        with pytest.raises(services.RefusedError, match="immediate action"):
            services.raise_finding(
                sample.ours,
                reference="2026-F01",
                title="Uncalibrated Torque Wrench in Use",
                level=FindingLevel.LEVEL_1,
                raised_on=date(2026, 11, 18),
                owner="Continuing Airworthiness Manager",
                due_on=date(2026, 11, 20),
            )

        with pytest.raises(services.RefusedError, match="within 3 months"):
            services.raise_finding(
                sample.ours,
                reference="2026-F02",
                title="Late Work Pack Filing",
                level=FindingLevel.LEVEL_2,
                raised_on=date(2026, 11, 18),
                owner="Planning and Records",
                due_on=date(2026, 11, 18) + timedelta(days=120),
            )

        finding = services.raise_finding(
            sample.ours,
            reference="2026-F03",
            title="Subcontractor Audit Overdue",
            level=FindingLevel.LEVEL_2,
            raised_on=date(2026, 11, 18),
            owner="Continuing Airworthiness Manager",
            due_on=date(2027, 1, 18),
            source="Contracted Maintenance Audit",
        )
        assert finding.status == FindingStatus.OPEN


def test_finding_lifecycle_and_immutability(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-424: Findings move Open -> Awaiting Verification -> Closed and stay immutable."""
    monkeypatch.setattr(services, "today", lambda: date(2026, 11, 18))
    client = signed_in(sample.lucy)

    with working_for(sample.ours.id, sample.lucy.id):
        finding = services.raise_finding(
            sample.ours,
            reference="2026-F05",
            title="Tool Register Missing Certificate",
            level=FindingLevel.LEVEL_2,
            raised_on=date(2026, 11, 1),
            owner="Continuing Airworthiness Manager",
            due_on=date(2026, 12, 1),
        )

    update_resp = post(
        client,
        f"/management-system/compliance-monitoring/findings/{finding.id}/",
        root_cause="Certificate filed locally instead of uploaded",
        immediate_action="Quarantined tool until certificate checked",
        corrective_action_plan="Upload certificate and add check to stores intake",
        due_on="2026-12-01",
        plan_accepted_on="2026-11-10",
        action_submitted_on="2026-11-14",
    )
    assert update_resp.status_code == 302

    with working_for(sample.ours.id, sample.lucy.id):
        finding.refresh_from_db()
        assert finding.status == FindingStatus.AWAITING_VERIFICATION

    verify_resp = post(
        client,
        f"/management-system/compliance-monitoring/findings/{finding.id}/verify/",
        verified_on="2026-11-18",
        verified_by="Compliance Monitoring Manager",
        verification_notes="Certificate verified in register",
    )
    assert verify_resp.status_code == 302

    with working_for(sample.ours.id, sample.lucy.id):
        finding.refresh_from_db()
        assert finding.status == FindingStatus.CLOSED
        with pytest.raises(services.RefusedError, match="Closed findings"):
            services.update_finding_response(
                finding,
                root_cause="Changed",
                immediate_action="Changed",
                corrective_action_plan="Changed",
            )
        with pytest.raises(RecordsAreNeverDeletedError):
            finding.delete()


def test_compliance_roles_and_organisation_isolation(sample: Sample) -> None:
    """REQ-425: Only Administrator and CAM may manage; stranger sees 404."""
    with working_for(sample.ours.id, sample.lucy.id):
        finding = services.raise_finding(
            sample.ours,
            reference="2026-F06",
            title="Incomplete Maintenance Data Check",
            level=FindingLevel.LEVEL_2,
            raised_on=date(2026, 11, 18),
            owner="Continuing Airworthiness Manager",
            due_on=date(2026, 12, 18),
        )

    # Read-only user can view overview and finding detail, but cannot plan/raise/verify.
    reader_client = signed_in(sample.reader)
    html = page(reader_client, "/management-system/compliance-monitoring/?tab=findings")
    assert "Compliance Monitoring" in html
    assert "2026-F06" in html
    assert (
        get(reader_client, "/management-system/compliance-monitoring/audits/plan/").status_code
        == 403
    )
    assert (
        get(reader_client, "/management-system/compliance-monitoring/findings/raise/").status_code
        == 403
    )
    assert (
        post(
            reader_client,
            f"/management-system/compliance-monitoring/findings/{finding.id}/",
            root_cause="Attempt",
            due_on="2026-12-18",
        ).status_code
        == 403
    )

    # Stranger in another organisation gets 404 on finding detail.
    stranger_client = signed_in(sample.stranger)
    assert (
        get(
            stranger_client,
            f"/management-system/compliance-monitoring/findings/{finding.id}/",
        ).status_code
        == 404
    )


def test_part145_tabs_matrix_feedback_and_level3(sample: Sample) -> None:
    """Part-145 tabs, 28-clause Regulatory Matrix, AM Feedback, and Level 3 findings."""
    with working_for(sample.ours.id, sample.lucy.id):
        services.plan_audit(
            sample.ours,
            area="A2 Aeroplanes 5,700 Kilograms or Less",
            audit_type="Planned",
            planned_on=date(2026, 4, 1),
            auditor="Independent Auditor",
            audit_scope="Vertical",
        )
        services.plan_audit(
            sample.ours,
            area="Management System",
            audit_type="Planned",
            planned_on=date(2026, 1, 1),
            auditor="Independent Auditor",
            audit_scope="Horizontal",
        )
        services.raise_finding(
            sample.ours,
            reference="2026-F99",
            title="Tool Store Calibration Queue Delay",
            regulation="145.A.40(b)",
            level=FindingLevel.LEVEL_3,
            raised_on=date(2026, 10, 12),
            owner="Stores Supervisor",
            due_on=date(2027, 1, 12),
        )
        services.add_accountable_manager_review(
            sample.ours,
            review_date=date(2026, 10, 15),
            period_covered="Quarter 3 2026",
            cm_manager="Compliance Monitoring Manager",
            accountable_manager="Accountable Manager",
            summary="Reviewed 2026 compliance monitoring progress.",
            signed_off=True,
        )

    client = signed_in(sample.lucy)
    prog_html = page(client, "/management-system/compliance-monitoring/?tab=programme&year=2026")
    assert "Vertical Audits" in prog_html
    assert "Horizontal Audits" in prog_html

    findings_html = page(client, "/management-system/compliance-monitoring/?tab=findings")
    assert "2026-F99" in findings_html
    assert "145.A.40(b)" in findings_html
    assert "Level 3" in findings_html

    fb_html = page(client, "/management-system/compliance-monitoring/?tab=feedback")
    assert "Accountable Manager Feedback" in fb_html
    assert "Accountable Manager Check (Minimum Every 6 Months)" in fb_html
    assert "Compliant" in fb_html
    assert "Quarter 3 2026" in fb_html

    # Other organisation has no AM review yet -> Overdue indicator.
    other_client = signed_in(sample.stranger)
    other_fb = page(other_client, "/management-system/compliance-monitoring/?tab=feedback")
    assert "Overdue" in other_fb
    assert "Not Yet Recorded" in other_fb


def test_default_finding_due_date_slas() -> None:
    """Default due dates: L1=1d (24h), L2 High=7d, L2 Med=30d, L2 Low=90d, L3=365d."""
    raised = date(2026, 1, 1)
    assert services.default_finding_due_date(FindingLevel.LEVEL_1, raised) == date(2026, 1, 2)
    assert services.default_finding_due_date(
        FindingLevel.LEVEL_2, raised, risk_tier="High"
    ) == date(2026, 1, 8)
    assert services.default_finding_due_date(
        FindingLevel.LEVEL_2, raised, risk_tier="Medium"
    ) == date(2026, 1, 31)
    assert services.default_finding_due_date(FindingLevel.LEVEL_2, raised, risk_tier="Low") == date(
        2026, 4, 1
    )
    assert services.default_finding_due_date(FindingLevel.LEVEL_3, raised) == date(2027, 1, 1)


def test_raise_finding_auto_calculates_due_date(sample: Sample) -> None:
    """Raising a finding via the form without due_on uses the SLA for level and risk tier."""
    client = signed_in(sample.lucy)
    resp = post(
        client,
        "/management-system/compliance-monitoring/findings/raise/",
        reference="2026-F88",
        title="Missing Calibration Tag",
        regulation="145.A.40(b)",
        level=FindingLevel.LEVEL_2,
        risk_tier="High",
        raised_on="2026-11-01",
        owner="Stores Supervisor",
    )
    assert resp.status_code == 302
    with working_for(sample.ours.id, sample.lucy.id):
        created = Finding.objects.get(organisation=sample.ours, reference="2026-F88")
        assert created.due_on == date(2026, 11, 8)
        assert created.regulation == "145.A.40(b)"


def test_audit_report_builder_remote_validation_and_immutable_snapshot(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Audit Report Builder validates remote statements, locks snapshot, and notifies on L1."""
    monkeypatch.setattr(services, "today", lambda: date(2026, 11, 18))
    digest = "a" * 64

    with working_for(sample.ours.id, sample.lucy.id):
        audit_item = services.plan_audit(
            sample.ours,
            area="Base Maintenance Hangar 1",
            audit_type=AuditType.PLANNED,
            planned_on=date(2026, 11, 10),
            auditor="Independent Auditor",
            functional_area="Base Maintenance",
            audit_method=AuditMethod.SAMPLING,
            is_remote=True,
        )
        engagement = services.start_audit_engagement(
            sample.ours,
            reference="ENG-2026-01",
            title="Base Maintenance Product Sampling Audit",
            lead_auditor="Independent Auditor",
            planned_start=date(2026, 11, 10),
            planned_end=date(2026, 11, 12),
            audit_item=audit_item,
            scope="Verify Part-145.A.50 certification of maintenance.",
        )
        workpaper = services.add_workpaper(
            engagement,
            reference="WP-01",
            title="Release Certificate Sample",
            prepared_by="Independent Auditor",
            prepared_on=date(2026, 11, 11),
            procedure="Inspect 5 work packs for release completeness.",
            sample_tested="WP-101 to WP-105",
            conclusion="One uncalibrated tool used on WP-103.",
        )
        services.attach_evidence_artefact(
            sample.ours,
            reference="EV-01",
            title="Work Pack 103 Release Scan",
            collected_by="Independent Auditor",
            collected_on=date(2026, 11, 11),
            workpaper=workpaper,
            sha256_digest=digest,
        )
        finding = services.raise_finding(
            sample.ours,
            reference="2026-L1-01",
            title="Uncalibrated Torque Wrench Used on Release",
            regulation="145.A.40(b)",
            level=FindingLevel.LEVEL_1,
            raised_on=date(2026, 11, 11),
            owner="Base Maintenance Manager",
            engagement=engagement,
            immediate_action="Quarantined tool and re-inspected affected assembly.",
        )

        # Remote audit without methodology statement must be refused on issue.
        services.save_audit_report(
            engagement,
            audit_objectives="Verify Part-145.A.40 and 145.A.50 compliance.",
            audit_client="Internal Compliance Monitoring Programme",
            operational_area="Base Maintenance Hangar 1",
            functional_areas="Base Maintenance",
            audit_mode=AuditType.PLANNED,
            audit_method=AuditMethod.SAMPLING,
            is_remote=True,
            remote_methodology_statement="",
            report_writer="Independent Auditor",
            auditees="Base Maintenance Manager",
            audit_criteria="145.A.40, 145.A.50, Exposition Part 2.4 and 2.16",
            conclusion_rating=ConclusionRating.UNSATISFACTORY,
            criteria_fulfilment="Non-compliance identified under 145.A.40(b).",
        )
        with pytest.raises(services.RefusedError, match="Remote Audit Methodology Statement"):
            services.issue_audit_report(engagement, issued_on=date(2026, 11, 18))

    # Issue via HTTP POST as an Independent Auditor with complete remote methodology statement.
    with working_for(sample.ours.id, sample.administrator.id):
        auditor_user = User.objects.create_user(
            username="independent.auditor",
            password="test-password-12345",  # noqa: S106
            organisation=sample.ours,
            full_name="Independent Auditor",
            roles=[Role.INDEPENDENT_AUDITOR],
        )
    client = signed_in(auditor_user)
    resp = post(
        client,
        f"/management-system/compliance-monitoring/engagements/{engagement.id}/",
        action="issue_report",
        audit_objectives="Verify Part-145.A.40 and 145.A.50 compliance.",
        audit_client="Internal Compliance Monitoring Programme",
        operational_area="Base Maintenance Hangar 1",
        functional_areas="Base Maintenance",
        audit_mode=AuditType.PLANNED,
        audit_method=AuditMethod.SAMPLING,
        is_remote="on",
        remote_methodology_statement="Live video walkdown and digital document review.",
        audit_team="Independent Auditor",
        report_writer="Independent Auditor",
        auditees="Base Maintenance Manager",
        audit_criteria="145.A.40, 145.A.50, Exposition Part 2.4 and 2.16",
        conclusion_rating=ConclusionRating.UNSATISFACTORY,
        criteria_fulfilment="Non-compliance identified under 145.A.40(b).",
        scope_limitations="None",
        diverging_opinions="None",
        sampling_disclaimer=(
            "Audit conclusions are based on a sample of available objective evidence "
            "rather than 100 per cent inspection."
        ),
        report_issued_on="2026-11-18",
    )
    assert resp.status_code == 302

    with working_for(sample.ours.id, sample.lucy.id):
        report = AuditReport.objects.get(engagement=engagement)
        audit_item.refresh_from_db()
        finding.refresh_from_db()

        assert report.is_issued is True
        assert report.report_issued_on == date(2026, 11, 18)
        assert audit_item.report_issued_on == date(2026, 11, 18)
        assert report.distributed_to_owners_on == date(2026, 11, 18)
        assert report.am_notified_on == date(2026, 11, 18)
        assert report.caa_notified_on == date(2026, 11, 18)
        assert finding.am_notified_on == date(2026, 11, 18)
        assert finding.caa_notified_on == date(2026, 11, 18)
        assert report.retention_until == date(2028, 11, 18)

        snap = report.snapshot
        assert snap["section_2_criteria_and_evidence"]["workpapers"][0]["reference"] == "WP-01"
        assert (
            snap["section_2_criteria_and_evidence"]["workpapers"][0]["evidence"][0]["sha256_digest"]
            == digest
        )
        assert snap["section_3_findings"][0]["reference"] == "2026-L1-01"
        assert snap["section_4_conclusions"]["conclusion_rating"] == ConclusionRating.UNSATISFACTORY

        with pytest.raises(services.RefusedError, match="immutable"):
            services.save_audit_report(engagement, audit_objectives="Tampered")
        with pytest.raises(RecordsAreNeverDeletedError):
            report.delete()

    html = page(client, f"/management-system/compliance-monitoring/engagements/{engagement.id}/")
    body_html = html.split("</head>", 1)[1]
    assert "Issued (Immutable Snapshot)" in body_html
    assert digest in body_html
    assert "2026-L1-01" in body_html
    assert "<code>" not in body_html
    assert "Airworthiness+" not in body_html
    assert "—" not in body_html
    assert "·" not in body_html

    reports_html = page(client, "/management-system/compliance-monitoring/?tab=reports")
    assert "Audit Reports" in reports_html
    assert "ENG-2026-01" in reports_html
    assert "View Issued Report" in reports_html
