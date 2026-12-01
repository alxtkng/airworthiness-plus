"""Compliance Monitoring tests: audit programme and findings (REQ-420 to REQ-425)."""

from datetime import date, timedelta

import pytest

from airworthiness_plus.compliance import services
from airworthiness_plus.compliance.models import (
    AuditItem,
    AuditType,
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
    html = page(reader_client, "/management-system/compliance-monitoring/")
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
