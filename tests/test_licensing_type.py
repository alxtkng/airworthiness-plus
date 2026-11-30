"""UK Part-66 type course and alternative examination evidence."""

from datetime import date

import pytest

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.history.session import working_for
from airworthiness_plus.licensing import services
from airworthiness_plus.licensing.models import AircraftGroup, Examiner, TypeCourse, TypeExamination
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample import licensing as records
from tests.support import TODAY, Sample, get, page, signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def site(sample: Sample, monkeypatch: pytest.MonkeyPatch) -> Sample:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)
    records.add(sample.ours, sample.administrator)
    return sample


def test_course_results_and_deadline(site: Sample) -> None:
    with working_for(site.ours.id, site.planner.id):
        course = TypeCourse.objects.get(type_rating=records.C172)
        assert course.examination_mark == 86
        line = next(line for line in services.course_lines() if line.course.pk == course.pk)
        assert line.apply_by == date(2029, 3, 9)
        assert course.certificate_on == date(2026, 4, 24)
        application = services.application_logbook(course.person)
        assert any(records.C172 in row.training for row in application.training)
    assert "9 March 2029" in page(signed_in(site.reader), "/training/licence/type-training/")
    assert (
        get(signed_in(site.reader), "/training/licence/type-training/courses/add/").status_code
        == 403
    )
    assert records.add(site.ours, site.administrator) == 0


def test_certificate_chronology_and_category_c(site: Sample) -> None:
    with working_for(site.ours.id, site.planner.id):
        person = Person.objects.get(full_name="Ellie Ward")

        def book(category: str) -> TypeCourse:
            return services.record_type_course(
                person,
                category=category,
                type_rating="[Test Type]",
                aircraft_group=AircraftGroup.GROUP_2,
                provider=records.PART_147,
                theory_starts_on=date(2026, 3, 9),
                theory_ends_on=date(2026, 3, 20),
            )

        course = book("C")
        for exam, cert, expected in [
            (date(2026, 3, 11), date(2026, 3, 21), "Theory"),
            (date(2026, 3, 20), date(2026, 3, 19), "Certificate"),
        ]:
            with pytest.raises(services.RefusedError, match=expected):
                services.record_course_results(
                    course,
                    attendance_percent=95,
                    examination_mark=75,
                    examination_on=exam,
                    certificate_reference="[Certificate]",
                    certificate_on=cert,
                )
        services.record_course_results(
            course,
            attendance_percent=95,
            examination_mark=75,
            examination_on=date(2026, 3, 20),
            certificate_reference="[Certificate]",
            certificate_on=date(2026, 3, 20),
        )
        course = book("B1.2")
        with pytest.raises(services.RefusedError, match="Practical"):
            services.record_course_results(
                course,
                practical_starts_on=date(2026, 4, 1),
                practical_ends_on=date(2026, 4, 5),
                practical_assessed_on=date(2026, 4, 3),
                practical_assessor="[Assessor]",
            )


def test_type_examination_history_and_tenant_scope(site: Sample) -> None:
    with working_for(site.ours.id, site.planner.id):
        person = Person.objects.get(full_name="Ellie Ward")

        def attempt(day: date, passed: bool) -> TypeExamination:
            return services.record_type_examination(
                person,
                type_rating="[Test Type]",
                category="B1.2",
                aircraft_group=AircraftGroup.GROUP_3,
                sat_on=day,
                examiner=Examiner.AUTHORITY,
                examining_organisation="",
                examiner_independent=True,
                passed=passed,
                report_reference="[Signed Report]",
            )

        attempt(date(2026, 9, 1), False)
        with pytest.raises(services.RefusedError, match="Next Attempt"):
            attempt(date(2026, 9, 30), True)
        attempt(date(2026, 10, 1), True)
        with pytest.raises(services.RefusedError):
            attempt(date(2026, 8, 30), True)
        assert TypeExamination.objects.count() == 2
    assert "[Test Type]" not in page(signed_in(site.stranger), "/training/licence/type-training/")
