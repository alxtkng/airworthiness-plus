"""Authority oversight under CAO.B.055, CAO.B.060, CAMO.B.350 and 145.B.350."""

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Approval
from airworthiness_plus.oversight.models import AuthorityAudit, AuthorityFinding
from airworthiness_plus.oversight.services import initial_period
from airworthiness_rules.dates import add_months
from tests.support import Sample, page, post, signed_in

PATH = "/organisation/oversight/"


@given(st.dates(min_value=date(1900, 1, 1), max_value=date(2099, 12, 31)))
def test_level_two_initial_period_bounds(day: date) -> None:
    last = add_months(day, 3)
    assert initial_period(day, day) and initial_period(day, last)
    assert not initial_period(day, day - timedelta(days=1))
    assert not initial_period(day, last + timedelta(days=1))


@pytest.mark.django_db
def test_authority_audit_and_finding_from_plan_to_closure(sample: Sample) -> None:
    admin = signed_in(sample.administrator)
    with working_for(sample.ours.id):
        approval = Approval.objects.get()
        owner, verifier = sample.lucy.person.pk, sample.administrator.person.pk

    values = {
        "title": "Organisation Audit",
        "approval": str(approval.pk),
        "planned_month": "2025-03",
    }
    assert post(signed_in(sample.reader), PATH + "audits/", **values).status_code == 403
    assert post(admin, PATH + "audits/", **values).status_code == 302
    with working_for(sample.ours.id):
        audit = AuthorityAudit.objects.get()
    base = PATH + "audits/" + str(audit.pk) + "/"
    assert (
        post(
            admin, base + "record/", audited_on="2025-03-14", report_reference="Form 613 A"
        ).status_code
        == 302
    )
    values = {
        "reference": "F1",
        "title": "Record Keeping",
        "level": "Level 2",
        "raised_on": "2025-03-14",
        "owner": str(owner),
        "due_on": "2025-06-15",
    }
    assert post(admin, base + "findings/", **values).status_code == 200
    values["due_on"] = "2025-06-14"
    assert post(admin, base + "findings/", **values).status_code == 302
    with working_for(sample.ours.id):
        finding = AuthorityFinding.objects.get()
    item = PATH + "findings/" + str(finding.pk) + "/response/"
    assert post(admin, base + "record/", closed_on="2025-06-09").status_code == 200
    assert (
        post(
            admin,
            item,
            root_cause="Receipt process missing",
            correction="Record restored",
            corrective_action_plan="Check every receipt",
            plan_accepted_on="2025-03-27",
            extension_due_on="2025-07-14",
            extension_agreed_on="2025-06-14",
            extension_reference="CAA extension",
        ).status_code
        == 302
    )
    assert (
        post(
            admin,
            item,
            submitted_on="2025-06-18",
            verified_on="2025-06-20",
            verified_by=str(owner),
            closure_reference="CAA closure",
        ).status_code
        == 200
    )
    assert (
        post(
            admin,
            item,
            submitted_on="2025-06-18",
            verified_on="2025-06-20",
            verified_by=str(verifier),
            closure_reference="CAA closure",
        ).status_code
        == 302
    )
    assert post(admin, base + "record/", closed_on="2025-06-21").status_code == 302
    assert "CAA closure" in page(admin, PATH)
    with working_for(sample.other.id):
        assert not AuthorityAudit.objects.filter(pk=audit.pk).exists()
        assert not AuthorityFinding.objects.filter(pk=finding.pk).exists()


@pytest.mark.django_db
def test_authority_sample_and_level_one_urgency(sample: Sample) -> None:
    from airworthiness_plus.sample import organisation as sample_organisation

    sample_organisation.add(sample.ours, sample.administrator)
    sample_organisation.add(sample.ours, sample.administrator)
    admin = signed_in(sample.administrator)
    with working_for(sample.ours.id):
        assert AuthorityAudit.objects.count() == 3
        assert (
            AuthorityFinding.objects.filter(level="Level 2", verified_on__isnull=False).count() == 2
        )
        approval = Approval.objects.get()
        owner = sample.lucy.person.pk
    assert "March 2027" in page(admin, PATH)
    assert (
        post(
            admin,
            PATH + "audits/",
            title="Unscheduled Audit",
            approval=str(approval.pk),
            audited_on="2026-11-13",
            report_reference="CAA audit",
        ).status_code
        == 302
    )
    with working_for(sample.ours.id):
        audit = AuthorityAudit.objects.get(title="Unscheduled Audit")
    assert (
        post(
            admin,
            PATH + f"audits/{audit.pk}/findings/",
            reference="Immediate",
            title="Authority Action",
            level="Level 1",
            owner=str(owner),
            raised_on="2026-11-13",
        ).status_code
        == 302
    )
    assert "Immediate Authority Action" in page(admin, PATH)
    with working_for(sample.ours.id):
        assert AuthorityFinding.objects.get(reference="Immediate").due_on is None
