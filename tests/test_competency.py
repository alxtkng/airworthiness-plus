"""Competency Assessments and the Assessment Form, REQ-590 to REQ-600."""

from datetime import date

import pytest

from airworthiness_plus.aircraft import services as aircraft
from airworthiness_plus.history.session import working_for
from airworthiness_plus.sample import competency as sample_competency
from airworthiness_plus.training import competency
from airworthiness_plus.training.models import Assessment, SupportMeasure
from tests.support import Sample, page, post, signed_in

pytestmark = pytest.mark.django_db


def test_planner_assessment_remains_in_progress_and_support_until_reassessment(
    sample: Sample,
) -> None:
    sample_competency.add(sample.ours, sample.administrator)
    sample_competency.add(sample.ours, sample.administrator)
    with working_for(sample.ours.id, sample.lucy.id):
        assessment = Assessment.objects.get(
            person=sample.planner.person, reason="Initial Assessment"
        )
        assert assessment.result == ""
        assert SupportMeasure.objects.filter(assessment=assessment).count() == 1
        assert SupportMeasure.objects.get(assessment=assessment).due_on == date(2027, 1, 18)
        detail = f"/training/competency/{assessment.id}/"
    body = page(signed_in(sample.lucy), detail)
    assert "Mandatory Requirements" in body and "Maintenance Programmes" in body
    assert "2 Below the Minimum" in body
    low = body.split("<h2>Scores Below the Minimum</h2>")[1].split("</ul>")[0]
    assert "Mandatory Requirements" in low and "Maintenance Programmes" in low
    assert detail in page(signed_in(sample.lucy), f"/staff/{sample.planner.person.pk}/")
    assert signed_in(sample.stranger).get(detail, secure=True).status_code == 404


def test_only_the_assessor_can_edit_and_low_scores_prevent_a_competent_verdict(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(aircraft, "today", lambda: date(2026, 11, 18))
    sample_competency.add(sample.ours, sample.administrator)
    with working_for(sample.ours.id, sample.lucy.id):
        record = Assessment.objects.get(person=sample.planner.person, reason="Initial Assessment")
        record.assessor = sample.lucy.person
        record.save(update_fields=["assessor"])
    path = f"/training/competency/{record.id}/questions/caw-B/"
    assert (
        post(
            signed_in(sample.reviewer), path, rating="10", feedback="Observed", revision="0"
        ).status_code
        == 403
    )
    result = post(
        signed_in(sample.lucy),
        path,
        rating="4",
        feedback="Mentoring needed",
        revision=str(record.revision),
    )
    assert result.status_code == 302
    response = post(
        signed_in(sample.lucy),
        path,
        rating="10",
        feedback="Older save",
        revision=str(record.revision),
    )
    assert "Reopen" in response.content.decode()
    with working_for(sample.ours.id, sample.lucy.id):
        record.refresh_from_db()
        assert record.answers["caw-B"]["rating"] == 4
        with pytest.raises(competency.Refused, match="Minimum"):
            competency.finalise(
                record, sample.lucy, record.revision, "Competent", "Full", "Observed work", None
            )


def test_signed_restrictions_follow_the_person_and_scope_without_granting_authority(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    from airworthiness_plus.people.models import MaintenanceAuthorisation
    from airworthiness_plus.training.models import AssessmentStandard
    from airworthiness_rules.competency import CHECKS, OUTSIDE, QUESTIONS

    today = date(2026, 11, 18)
    monkeypatch.setattr(aircraft, "today", lambda: today)
    with working_for(sample.ours.id, sample.lucy.id):
        candidate = sample.planner.person
        record = Assessment.objects.create(
            organisation=sample.ours,
            person=candidate,
            assessor=sample.lucy.person,
            reason="Periodic",
            scope="Planning",
            scheduled_on=today,
            checks={key: "Yes" for key in CHECKS},
            answers={**{key: {"rating": OUTSIDE} for key in QUESTIONS}, "job": {"rating": 4}},
            observed_on=today,
            activity="Observed Planning",
        )
        SupportMeasure.objects.create(
            organisation=sample.ours,
            assessment=record,
            kind="Mentoring",
            need="Check Forecast",
            due_on=date(2027, 1, 18),
        )
        AssessmentStandard.objects.create(organisation=sample.ours, minimum=8)
        assert record.minimum == 5
        competency.finalise(
            record,
            sample.lucy,
            0,
            competency.SUPPORT,
            "Suspended",
            "Forecasts need mentoring",
            date(2027, 1, 18),
        )
        assert competency.restriction(candidate.pk, today) == "Suspended"
        assert not competency.restriction(candidate.pk, date(2026, 11, 17))
        with pytest.raises(competency.Refused, match="Signed"):
            competency.answer(record, sample.lucy, 1, "caw-B", "8", "New feedback")
        assert not MaintenanceAuthorisation.objects.filter(person=candidate).exists()
        assert not competency.restriction(sample.lucy.person.pk, today)
    with working_for(sample.ours.id, sample.planner.id):
        competency.sign_candidate(record, sample.planner, "Discussed and understood")
        with pytest.raises(competency.Refused, match="Once"):
            competency.sign_candidate(record, sample.planner, "A second signature")


def test_signed_suspension_blocks_existing_maintenance_and_review_authority(sample: Sample) -> None:
    from airworthiness_plus.people.models import MaintenanceAuthorisation
    from airworthiness_plus.reviews import services as reviews
    from airworthiness_plus.reviews.models import ReviewStaff
    from tests.support import add_sample_fleet, add_sample_reviews

    fleet = add_sample_fleet(sample)
    add_sample_reviews(sample, fleet)
    today = date(2026, 11, 18)
    with working_for(sample.ours.id, sample.lucy.id):
        person = sample.lucy.person
        grant = MaintenanceAuthorisation.objects.create(
            organisation=sample.ours,
            person=person,
            reference="TEST-EXISTING",
            scope="Recorded Work",
            valid_from=date(2025, 1, 1),
        )
        staff = ReviewStaff.objects.get(user=sample.lucy)
        assert grant.term_on(today) == "Within Recorded Dates"
        assert not reviews._authorisation_date_refusal(staff, today)
        Assessment.objects.create(
            organisation=sample.ours,
            person=person,
            assessor=sample.reviewer.person,
            scope="Recorded Work",
            reason="Periodic",
            scheduled_on=today,
            assessor_signed_on=today,
            result=competency.SUPPORT,
            effect="Suspended",
        )
        assert grant.term_on(today) == "Competency Restriction: Suspended"
        assert (
            reviews._authorisation_date_refusal(staff, today) == "Competency Restriction: Suspended"
        )
