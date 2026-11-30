"""The person accepting a design before submission, CAP 2153 section 1.9."""

from datetime import date

import pytest
from django.db import DatabaseError, transaction

from airworthiness_plus.approval_procedures.models import EngineeringDesign, EngineeringDesignStep
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType
from airworthiness_plus.people.models import Person
from tests.support import Sample, get, post, signed_in

pytestmark = pytest.mark.django_db
PATH = "/engineering/designs/"


def test_the_named_acceptance_precedes_submission_and_the_authority_decision(
    sample: Sample,
) -> None:
    with working_for(sample.ours.id, sample.lucy.id):
        client = signed_in(sample.lucy)
        approvals.record(sample.ours, approval=ApprovalType.PART_145, reference="UK.145.[Host]")
        assert get(client, PATH).status_code == 403
        approvals.record(sample.ours, approval=ApprovalType.PART_CAMO, reference="UK.CAMO.[Host]")
        person = Person.objects.get(user=sample.lucy)
        form = dict(
            title="[Repair Design]",
            category="Repair",
            revision="[Design Revision]",
            applicability="[Affected Equipment]",
            documents="[Drawings and Supporting Analysis]",
            dated="2026-11-10",
            by=str(person.pk),
        )
        assert get(signed_in(sample.reader), PATH + "record/").status_code == 403
        assert post(client, PATH + "record/", **form).status_code == 302
        case = EngineeringDesign.objects.get()
        assert case.approval_reference == "UK.CAMO.[Host]"
        detail = f"{PATH}{case.pk}/"
        progress = detail + "progress/"
        values = dict(
            by=str(person.pk),
            evidence="[Accepting Signature and Design Revision]",
            dated="2026-11-12",
        )
        assert (
            post(
                client, progress, kind="Submitted to the Civil Aviation Authority", **values
            ).status_code
            == 200
        )
        with pytest.raises(DatabaseError), transaction.atomic():
            EngineeringDesignStep.objects.create(
                organisation=sample.ours,
                case=case,
                approval=case.approval,
                by=person,
                dated=date(2026, 11, 12),
                evidence="[Submission]",
                kind="Submitted to the Civil Aviation Authority",
            )
        assert post(client, progress, kind="Accepted for Submission", **values).status_code == 302
        accepted = case.steps.get()
        assert accepted.by_name == "Lucy Grant"
        assert (
            post(
                client,
                progress,
                kind="Submitted to the Civil Aviation Authority",
                **(values | {"dated": "2026-11-11"}),
            ).status_code
            == 200
        )
        assert (
            post(
                client,
                progress,
                kind="Submitted to the Civil Aviation Authority",
                **(values | {"evidence": "[Submission Reference]"}),
            ).status_code
            == 302
        )
        assert (
            post(
                client,
                progress,
                kind="Approved by the Civil Aviation Authority",
                **(values | {"evidence": "[Authority Approval Reference]"}),
            ).status_code
            == 302
        )
        page = get(client, detail).content
        assert b"[Authority Approval Reference]" in page and b"Lucy Grant" in page
        assert b"Record Design Progress" not in page
        assert get(signed_in(sample.planner), progress).status_code == 403
    with working_for(sample.other.id, sample.stranger.id):
        approvals.record(sample.other, approval=ApprovalType.PART_CAMO, reference="UK.CAMO.[Other]")
        assert get(signed_in(sample.stranger), detail).status_code == 404


def test_the_exposition_index_only_shows_the_approvals_held(sample: Sample) -> None:
    """REQ-740. An organisation can follow the mapped chapters through Documentation."""
    path = "/documentation/procedures-by-approval/"
    with working_for(sample.ours.id, sample.lucy.id):
        client = signed_in(sample.reader)
        assert get(client, path).status_code == 403
        approvals.record(sample.ours, approval=ApprovalType.PART_CAMO, reference="UK.CAMO.[Host]")
        response = get(client, path)
        assert response.status_code == 200
        assert b'href="/engineering/designs/"' in response.content
        assert b"Reliability Programmes" in response.content
        assert b"Concession Control for Deviation" not in response.content
        approvals.record(sample.ours, approval=ApprovalType.PART_145, reference="UK.145.[Host]")
        both = get(client, path).content
        assert b'href="/management/concessions/"' in both
        assert b"Customer Interface Procedures and Paperwork" in both
