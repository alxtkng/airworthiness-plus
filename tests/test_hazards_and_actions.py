"""Hazard Log and Actions tests (REQ-426 to REQ-431)."""

from datetime import date

import pytest

from airworthiness_plus.actions import services as action_services
from airworthiness_plus.compliance import services as compliance_services
from airworthiness_plus.compliance.models import FindingLevel
from airworthiness_plus.hazards import services
from airworthiness_plus.hazards.models import Hazard, HazardStatus
from airworthiness_plus.history.models import RecordsAreNeverDeletedError
from airworthiness_plus.history.session import working_for
from tests.support import Sample, get, page, post, signed_in

pytestmark = pytest.mark.django_db


def test_hazard_log_add_and_sort_by_risk(sample: Sample, monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-426: Hazard Log records hazard fields and sorts highest current risk first."""
    monkeypatch.setattr(services, "today", lambda: date(2026, 11, 18))
    client = signed_in(sample.lucy)

    resp_low = post(
        client,
        "/management-system/hazards/add/",
        reference="2026-0001",
        title="Calibration Overdue on Tooling",
        source="Management of Change",
        raised_on="2026-01-20",
        existing_mitigation="Checked at contract start",
        current_severity="2",
        current_likelihood="2",
        further_mitigation="Check at every visit",
        revised_severity="2",
        revised_likelihood="1",
        owner="Compliance Monitoring Manager",
        action_due_on="2027-02-28",
        next_review_on="2026-12-31",
    )
    assert resp_low.status_code == 302

    resp_high = post(
        client,
        "/management-system/hazards/add/",
        reference="2026-0007",
        title="Hours Carried Forward Incorrectly",
        source="Safety Report SR-2026-014",
        raised_on="2026-11-04",
        existing_mitigation="Second person checks totals",
        current_severity="3",
        current_likelihood="4",
        further_mitigation="Import totals directly from technical log",
        revised_severity="3",
        revised_likelihood="2",
        owner="Continuing Airworthiness Manager",
        action_due_on="2026-12-31",
        next_review_on="2026-12-18",
    )
    assert resp_high.status_code == 302

    html = page(client, "/management-system/hazards/")
    assert html.index("2026-0007") < html.index("2026-0001")


def test_cap_795_risk_matrix_and_classes(sample: Sample) -> None:
    """REQ-427: CAP 795 risk matrix computes index and Unacceptable, Review, Acceptable."""
    assert services.risk_assessment(3, 4).label == "12 Unacceptable"
    assert services.risk_assessment(4, 2).label == "8 Review"
    assert services.risk_assessment(2, 2).label == "4 Acceptable"
    assert services.risk_assessment(5, 1).label == "5 Review"

    with working_for(sample.ours.id, sample.lucy.id):
        services.add_hazard(
            sample.ours,
            reference="2026-0010",
            title="Matrix Test Hazard",
            source="Hazard Report",
            raised_on=date(2026, 11, 18),
            current_severity=4,
            current_likelihood=2,
            owner="Continuing Airworthiness Manager",
        )
        matrix = services.risk_matrix(sample.ours, view="now")
        row_4 = next(r for r in matrix if r.severity == 4)
        cell_4_2 = next(c for c in row_4.cells if c.likelihood == 2)
        assert cell_4_2.count == 1
        assert cell_4_2.risk_class == "Review"


def test_unacceptable_hazard_and_independent_second_assessor(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-428: Unacceptable hazards need mitigation and due date; second assessor independent."""
    monkeypatch.setattr(services, "today", lambda: date(2026, 11, 18))
    with working_for(sample.ours.id, sample.lucy.id):
        with pytest.raises(services.RefusedError, match="Unacceptable"):
            services.add_hazard(
                sample.ours,
                reference="2026-0011",
                title="Unmitigated Unacceptable Hazard",
                source="Safety Report",
                raised_on=date(2026, 11, 18),
                current_severity=3,
                current_likelihood=4,
                owner="Continuing Airworthiness Manager",
            )

        hazard = services.add_hazard(
            sample.ours,
            reference="2026-0011",
            title="Mitigated Unacceptable Hazard",
            source="Safety Report",
            raised_on=date(2026, 11, 18),
            current_severity=3,
            current_likelihood=4,
            further_mitigation="Stop manual entry",
            revised_severity=3,
            revised_likelihood=2,
            owner="Continuing Airworthiness Manager",
            action_due_on=date(2026, 12, 31),
        )
        with pytest.raises(services.RefusedError, match="independent"):
            services.record_second_assessment(
                hazard, second_assessor="Continuing Airworthiness Manager"
            )
        services.record_second_assessment(hazard, second_assessor="Safety Manager")
        assert hazard.status == HazardStatus.MITIGATION_IN_PROGRESS


def test_review_endorsement_and_closed_immutability(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-429: Review hazards require Accountable Manager endorsement; closed is immutable."""
    monkeypatch.setattr(services, "today", lambda: date(2026, 11, 18))
    with working_for(sample.ours.id, sample.lucy.id):
        hazard = services.add_hazard(
            sample.ours,
            reference="2026-0012",
            title="Review Class Hazard",
            source="Internal Safety Investigation",
            raised_on=date(2026, 11, 18),
            current_severity=4,
            current_likelihood=2,
            further_mitigation="Re-check directive applicability",
            revised_severity=4,
            revised_likelihood=1,
            owner="Continuing Airworthiness Manager",
            action_due_on=date(2027, 1, 15),
        )
        with pytest.raises(services.RefusedError, match="second assessment"):
            services.close_hazard(hazard, closed_on=date(2026, 11, 18))

        services.record_second_assessment(
            hazard,
            second_assessor="Safety Manager",
            endorsed_by="Accountable Manager",
            endorsed_on=date(2026, 11, 18),
        )
        services.close_hazard(hazard, closed_on=date(2026, 11, 18))
        assert hazard.status == HazardStatus.CLOSED

        with pytest.raises(services.RefusedError, match="Closed hazards"):
            services.record_second_assessment(hazard, second_assessor="Another")
        with pytest.raises(RecordsAreNeverDeletedError):
            hazard.delete()


def test_hazard_roles_and_organisation_isolation(sample: Sample) -> None:
    """REQ-430: Only Administrator and CAM may manage hazards; stranger sees 404."""
    with working_for(sample.ours.id, sample.lucy.id):
        hazard = services.add_hazard(
            sample.ours,
            reference="2026-0013",
            title="Role Check Hazard",
            source="Hazard Report",
            raised_on=date(2026, 11, 18),
            current_severity=2,
            current_likelihood=2,
            owner="Continuing Airworthiness Manager",
        )

    reader_client = signed_in(sample.reader)
    html = page(reader_client, "/management-system/hazards/")
    assert "2026-0013" in html
    assert get(reader_client, "/management-system/hazards/add/").status_code == 403
    assert (
        post(
            reader_client,
            f"/management-system/hazards/{hazard.id}/",
            second_assessor="Safety Manager",
        ).status_code
        == 403
    )

    stranger_client = signed_in(sample.stranger)
    assert get(stranger_client, f"/management-system/hazards/{hazard.id}/").status_code == 404


def test_actions_aggregates_hazards_and_findings(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-431: Actions aggregates open hazard and finding actions with countdown and filters."""
    monkeypatch.setattr(action_services, "today", lambda: date(2026, 11, 18))
    with working_for(sample.ours.id, sample.lucy.id):
        services.add_hazard(
            sample.ours,
            reference="2026-0005",
            title="ARC Expiry Not Tracked",
            source="Hazard Report",
            raised_on=date(2026, 6, 22),
            current_severity=3,
            current_likelihood=3,
            further_mitigation="Alert owner 60 and 30 days before expiry",
            owner="Lucy Grant",
            action_due_on=date(2026, 11, 30),
        )
        finding = compliance_services.raise_finding(
            sample.ours,
            reference="2026-F04",
            title="Annual Review Not Recorded",
            level=FindingLevel.LEVEL_2,
            raised_on=date(2026, 9, 2),
            owner="Continuing Airworthiness Manager",
            due_on=date(2026, 12, 2),
        )
        compliance_services.update_finding_response(
            finding,
            root_cause="Not tracked",
            immediate_action="Reviews carried out",
            corrective_action_plan="Add review date alert",
            action_submitted_on=date(2026, 11, 14),
        )

    client = signed_in(sample.reader)
    all_html = page(client, "/management-system/actions/")
    assert "Hazard 2026-0005" in all_html
    assert "Finding 2026-F04" in all_html
    assert "Due in 12 Days" in all_html
    assert "Awaiting Verification" in all_html

    hazard_html = page(client, "/management-system/actions/?show=hazard")
    assert "Hazard 2026-0005" in hazard_html
    assert "Finding 2026-F04" not in hazard_html
    with working_for(sample.ours.id, sample.lucy.id):
        assert Hazard.objects.count() == 1
