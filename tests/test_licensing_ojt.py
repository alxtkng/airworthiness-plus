"""Programme evidence, designations and final assessment in a sample organisation."""

from datetime import date

import pytest

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.history.session import working_for
from airworthiness_plus.licensing import services
from airworthiness_plus.licensing.models import TaskProgramme
from airworthiness_plus.sample import licensing
from tests.support import TODAY, Sample, get, page, signed_in

pytestmark = pytest.mark.django_db
BOARD = "/training/licence/on-the-job-training/"


@pytest.fixture
def site(sample: Sample, monkeypatch: pytest.MonkeyPatch) -> Sample:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)
    assert licensing.add(sample.ours, sample.administrator) == 63
    return sample


def test_sample_programme_matches_logbook(site: Sample) -> None:
    with working_for(site.ours.id, site.reader.id):
        state = services.programme_states()[0]
        assert (state.countersigned, state.awaiting, state.before_theory) == (31, 0, 0)
        assert state.started_on == date(2026, 3, 30)
        assert state.apply_by == date(2029, 3, 9)
        assert not state.assessments
    body = page(signed_in(site.reader), BOARD)
    assert "31 of 40 Tasks Countersigned" in body
    assert "Elevator Trim Rigged and Checked" in body
    assert "Record a Task" not in body
    assert "Ellie Ward" not in page(signed_in(site.stranger), BOARD)
    assert licensing.add(site.ours, site.administrator) == 0


def test_designations_programmes_and_permissions(site: Sample) -> None:
    assert get(signed_in(site.reader), BOARD + "programmes/add/").status_code == 403
    with working_for(site.ours.id, site.administrator.id):
        programme = TaskProgramme.objects.get()
        assert programme.mentor is not None and programme.assessor is not None
        assert programme.mentor.full_name == "Sam Patel"
        assert programme.assessor.full_name == "Chris Moore"
        services.set_training_rules(site.ours.id, mentor_years=18)
        with pytest.raises(services.RefusedError):
            services.start_programme(
                programme.person,
                kind=programme.kind,
                type_rating=programme.type_rating,
                category=programme.category,
                reference="Second programme",
                tasks_required=1,
                location=programme.location,
                mentor=programme.mentor,
                assessor=programme.assessor,
            )


@pytest.mark.parametrize("passed", [True, False])
def test_signed_tasks_and_assessment_chronology(site: Sample, passed: bool) -> None:
    with working_for(site.ours.id, site.planner.id):
        existing = TaskProgramme.objects.get()
        mentor = existing.mentor
        assert mentor is not None
        rating = "Sample assessment aeroplane"
        services.record_type_course(
            existing.person,
            type_rating=rating,
            category=existing.category,
            aircraft_group="Group 3",
            provider="Sample provider",
            theory_starts_on=date(2026, 10, 1),
            theory_ends_on=date(2026, 10, 10),
        )
        programme = services.start_programme(
            existing.person,
            kind=existing.kind,
            category=existing.category,
            type_rating=rating,
            reference="Assessment trial",
            tasks_required=1,
            location=existing.location,
            mentor=mentor,
            assessor=existing.assessor,
        )
        task = services.record_task(
            programme,
            done_on=date(2026, 11, 12),
            aircraft_registration="G-BXYZ",
            task="Trial inspection",
            job_card="Test card",
            supervisor=mentor,
        )
        services.recommend(programme, recommended_on=date(2026, 11, 14))
        services.countersign_task(task, countersigned_on=TODAY, supervision_confirmed=True)
        with pytest.raises(services.RefusedError, match="Countersignatures"):
            services.record_final_assessment(
                programme,
                assessed_on=date(2026, 11, 15),
                passed=True,
                diversity_confirmed=True,
                candidate_signed=True,
            )
        services.set_training_rules(site.ours.pk, failures_before_repeat=1)
        result = services.record_final_assessment(
            programme,
            assessed_on=TODAY,
            passed=passed,
            diversity_confirmed=True,
            candidate_signed=True,
        )
        assert result.assessor_id == existing.assessor_id
        if not passed:
            repeat = services.start_programme(
                existing.person,
                kind=existing.kind,
                category=existing.category,
                type_rating=rating,
                reference="Repeat assessment trial",
                tasks_required=1,
                location=existing.location,
                mentor=mentor,
                assessor=existing.assessor,
            )
            assert repeat.attempt_number == 2 and repeat.tasks.count() == 0
            with pytest.raises(services.RefusedError, match="After the Previous Assessment"):
                services.record_task(
                    repeat,
                    done_on=TODAY,
                    aircraft_registration="G-BXYZ",
                    task="Earlier inspection",
                    job_card="Trial",
                    supervisor=mentor,
                )
        with pytest.raises(services.RefusedError, match="Passed" if passed else "Repeated"):
            services.record_final_assessment(
                programme,
                assessed_on=TODAY,
                passed=True,
                diversity_confirmed=True,
                candidate_signed=True,
            )
