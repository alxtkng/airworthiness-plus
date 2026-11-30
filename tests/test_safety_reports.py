"""Confidential safety reporting, assessment and feedback (REQ-506 to REQ-510)."""

import io
import zipfile

import pytest
from django.utils import timezone

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Role
from airworthiness_plus.exports import build as export
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.management_system.models import SafetyReport, SafetySubmission
from tests.conftest import as_owner
from tests.support import Sample, add_sample_fleet, get, page, post, signed_in

pytestmark = pytest.mark.django_db


def test_confidential_submission_assessment_and_feedback(sample: Sample) -> None:
    with working_for(sample.ours.pk, sample.administrator.pk):
        staff = User.objects.get(pk=sample.reviewer.pk)
        staff.roles = [Role.SAFETY_MANAGER]
        staff.save(update_fields=["roles"])
    reporter = signed_in(sample.planner)
    private_text = "Synthetic confidential account of the calibration label"
    response = post(
        reporter,
        "/safety-reports/report/",
        event_at="2026-11-18T12:30",
        kind="Near Miss",
        location="Bay Three",
        description=private_text,
        prevention="Check labels",
        likelihood="Probable",
        outcome="Serious Incident",
        section="Planning",
    )
    assert response.status_code == 302
    with working_for(sample.ours.pk, sample.planner.pk):
        report = SafetyReport.objects.get()
        assert SafetySubmission.objects.get().description == private_text
        assert all(event.actor_id is None for event in Event.of(report))
    address = f"/safety-reports/{report.pk}/"
    assert private_text in page(reporter, address)
    outsider = signed_in(sample.reader)
    assert private_text not in page(outsider, address)
    assert get(signed_in(sample.stranger), address).status_code == 404
    with working_for(sample.ours.pk, sample.reader.pk):
        assert not SafetySubmission.objects.exists()
    manager = signed_in(staff)
    assert private_text in page(manager, address)
    assert (
        post(
            manager,
            address + "assess/",
            title="Calibration Label",
            summary="Label absent",
            assessment="Register checked",
            assessed_on=timezone.localdate().isoformat(),
        ).status_code
        == 302
    )
    assert "Calibration Label" in page(outsider, address)
    assert (
        post(
            manager,
            address + "feedback/",
            feedback="A replacement label was issued",
            feedback_on=timezone.localdate().isoformat(),
        ).status_code
        == 302
    )
    assert "A replacement label was issued" in page(reporter, address)
    assert "A replacement label was issued" not in page(outsider, address)
    with working_for(sample.ours.pk, staff.pk):
        archive = export.build(sample.ours, by=staff)
        with zipfile.ZipFile(io.BytesIO(archive.content)) as files:
            assert all(private_text.encode() not in files.read(name) for name in files.namelist())


def test_assessment_links_the_source_and_hazard_and_counts_outstanding_feedback(
    sample: Sample,
) -> None:
    from airworthiness_plus.management_system.models import Hazard
    from airworthiness_plus.sample.management_system import add_management_system

    system = add_management_system(sample.ours, sample.administrator)
    with working_for(sample.ours.pk, sample.administrator.pk):
        manager = User.objects.get(pk=sample.reviewer.pk)
        manager.roles = [Role.SAFETY_MANAGER]
        manager.save(update_fields=["roles"])
    reader = signed_in(sample.reader)
    assert get(reader, "/safety-reports/report/").status_code == 403
    post(
        signed_in(sample.planner),
        "/safety-reports/report/",
        event_at="2026-11-18T12:30",
        kind="Hazard",
        location="Bay Three",
        description="Synthetic inspection concern",
        likelihood="Unlikely",
        outcome="Serious Incident",
        section="Planning",
    )
    with working_for(sample.ours.pk, sample.planner.pk):
        report = SafetyReport.objects.get()
        assert Hazard.objects.get(pk=system.hazards["2026-0007"].pk).safety_reports.count() == 0
    url = f"/safety-reports/{report.pk}/"
    assessment = {
        "assessed_on": timezone.localdate().isoformat(),
        "title": "Inspection Interval",
        "summary": "Interval requires checking",
        "assessment": "Linked to existing hazard",
        "hazard": str(system.hazards["2026-0007"].pk),
    }
    assert post(signed_in(manager), url + "assess/", **assessment).status_code == 302
    assert report.reference in page(reader, "/safety-reports/?show=hazard")
    assert report.reference not in page(reader, "/safety-reports/?show=pending")
    assert "Feedback Outstanding</dt><dd>1" in page(reader, "/safety-reports/")
    assert report.reference in page(reader, f"/hazard-log/{system.hazards['2026-0007'].pk}/")
    assert "2026-0007" in page(reader, url)


def test_historical_reports_preserve_reporter_links_after_a_role_change(sample: Sample) -> None:
    from airworthiness_plus.sample import management_system, safety

    add_sample_fleet(sample)
    with as_owner(), working_for(sample.ours.pk, sample.administrator.pk):
        User.objects.filter(pk=sample.planner.pk).update(roles=[Role.READ_ONLY])
        management_system.top_up(sample.ours, sample.administrator)
        safety.top_up(sample.ours, sample.administrator)
        safety.top_up(sample.ours, sample.administrator)
        assert SafetyReport.objects.filter(organisation=sample.ours).count() == 5
        assert SafetySubmission.objects.filter(organisation=sample.ours, reporter=None).count() == 3
    with working_for(sample.ours.pk, sample.planner.pk):
        assert set(SafetySubmission.objects.values_list("report__reference", flat=True)) == {
            "SR-2026-011",
            "SR-2026-014",
        }
