"""Organisation changes under CAO.A.105, CAMO.A.130 and 145.A.85."""

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.changes import notification_deadline
from airworthiness_plus.organisations.models import Approval, ApprovalType, OrganisationChange
from tests.support import Sample, page, post, signed_in

PATH = "/organisation/changes/"


@given(st.dates(min_value=date(1900, 1, 1), max_value=date(2100, 12, 31)))
def test_cao_submission_deadline(day: date) -> None:
    assert notification_deadline(ApprovalType.PART_CAO, day, None) == day + timedelta(days=15)
    assert notification_deadline(ApprovalType.PART_145, day, None) is None
    assert notification_deadline(ApprovalType.PART_CAMO, day, day) == day


@pytest.mark.django_db
def test_cao_own_procedure_notification_and_isolation(sample: Sample) -> None:
    """9 November + 15 calendar days = 24 November, the board's worked case."""
    administrator = signed_in(sample.administrator)
    with working_for(sample.ours.id):
        approval = Approval.objects.get(approval=ApprovalType.PART_CAO)
    values = {
        "approval": str(approval.id),
        "title": "Piper PA-38 Series Added to Scope",
        "category": "own",
        "basis": "Exposition section B.4",
        "made_on": "2026-11-09",
    }
    assert post(signed_in(sample.reader), PATH + "add/", **values).status_code == 403
    assert post(administrator, PATH + "add/", **values).status_code == 302
    assert "24 November 2026" in page(administrator, PATH)
    with working_for(sample.ours.id):
        change = OrganisationChange.objects.get()
    address = PATH + str(change.pk) + "/evidence/"
    assert (
        post(
            administrator,
            address,
            notified_on="2026-11-25",
            notification_reference="Submission 7 including exposition revision 7",
        ).status_code
        == 302
    )
    assert "Submitted Late" in page(administrator, PATH)
    assert (
        post(
            administrator, address, notified_on="2026-11-23", notification_reference="Amended"
        ).status_code
        == 200
    )
    with working_for(sample.other.id):
        assert not OrganisationChange.objects.filter(pk=change.pk).exists()


@pytest.mark.django_db
def test_prior_change_requires_approval_before_implementation(sample: Sample) -> None:
    administrator = signed_in(sample.administrator)
    with working_for(sample.ours.id):
        approval = Approval.objects.get(approval=ApprovalType.PART_CAO)
    values = {
        "approval": str(approval.id),
        "title": "Nominated Person",
        "category": "nominated",
        "basis": "CAO.A.105(a)(2)",
        "applied_on": "2026-11-02",
    }
    assert post(administrator, PATH + "add/", **values).status_code == 302
    with working_for(sample.ours.id):
        change = OrganisationChange.objects.get()
    address = PATH + str(change.pk) + "/evidence/"
    assert post(administrator, address, made_on="2026-11-10").status_code == 200
    assert "With the Civil Aviation Authority" in page(administrator, PATH)
    assert (
        post(
            administrator,
            address,
            approved_on="2026-11-09",
            approval_reference="Approval 4",
            made_on="2026-11-10",
        ).status_code
        == 302
    )
    assert "Implemented" in page(administrator, PATH)


@pytest.mark.django_db
def test_sample_adds_three_board_changes_once(sample: Sample) -> None:
    from airworthiness_plus.sample import organisation as organisation_sample

    organisation_sample.add(sample.ours, sample.administrator)
    organisation_sample.add(sample.ours, sample.administrator)
    with working_for(sample.ours.id):
        assert OrganisationChange.objects.count() == 3
    assert "Exposition Revision 7" in page(signed_in(sample.reader), PATH)


@pytest.mark.django_db
@pytest.mark.parametrize("kind", [ApprovalType.PART_145, ApprovalType.PART_CAMO])
def test_approved_procedure_governs_the_other_approvals(sample: Sample, kind: ApprovalType) -> None:
    from airworthiness_plus.organisations import approvals

    with working_for(sample.ours.id, sample.administrator.id):
        approvals.record(sample.ours, approval=kind, reference="[Sample Reference]")
        approval = Approval.objects.get(approval=kind)
    administrator = signed_in(sample.administrator)
    assert (
        post(
            administrator,
            PATH + "add/",
            approval=str(approval.pk),
            title="Exposition",
            category="own",
            basis="Approved Procedure 8",
            made_on="2026-11-09",
            procedure_due_on="2026-11-11",
        ).status_code
        == 302
    )
    assert "11 November 2026" in page(administrator, PATH)
    with working_for(sample.ours.id):
        change = OrganisationChange.objects.get()
    assert (
        post(
            administrator,
            PATH + str(change.pk) + "/evidence/",
            notified_on="2026-11-11",
            notification_reference="[Sample Transmittal]",
        ).status_code
        == 302
    )
    assert "Submitted Late" not in page(administrator, PATH)
