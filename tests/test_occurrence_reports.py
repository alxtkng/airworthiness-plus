"""Occurrence reporting clock and register (REQ-501 to REQ-505)."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given
from hypothesis import strategies as st

from airworthiness_plus.history.session import working_for
from airworthiness_plus.management_system.models import Occurrence
from airworthiness_plus.management_system.occurrences import deadline, follow_up_due
from airworthiness_plus.people.models import Person
from tests.support import Sample, get, page, post, signed_in


@given(
    st.datetimes(
        min_value=datetime(1900, 1, 1, tzinfo=UTC).replace(tzinfo=None),
        max_value=datetime(2200, 1, 1, tzinfo=UTC).replace(tzinfo=None),
        timezones=st.just(ZoneInfo("Europe/London")),
    )
)
def test_the_deadline_is_72_elapsed_hours(identified: datetime) -> None:
    assert deadline(identified) - identified.astimezone(UTC) == timedelta(hours=72)


@pytest.mark.parametrize(
    ("identified", "expected"),
    [
        (datetime(2026, 11, 14, 10, 30, tzinfo=UTC), date(2026, 12, 14)),
        (datetime(2026, 6, 3, 23, 30, tzinfo=UTC), date(2026, 7, 4)),
    ],
)
def test_follow_up_is_30_days_from_the_local_notification_day(
    identified: datetime, expected: date
) -> None:
    assert follow_up_due(identified) == expected


@pytest.mark.django_db
def test_reporting_to_the_authority_and_following_up(sample: Sample) -> None:
    client = signed_in(sample.lucy)
    with working_for(sample.ours.id, sample.lucy.id):
        person = Person.objects.get(user=sample.lucy)
    response = post(
        client,
        "/occurrence-reports/add/",
        description="Fuel Contamination",
        identified_at="2026-06-03T10:40",
        identified_by=str(person.pk),
    )
    assert response.status_code == 302
    with working_for(sample.ours.id, sample.lucy.id):
        report = Occurrence.objects.get()
        assert report.reference == "OR-2026-001"
    url = f"/occurrence-reports/{report.pk}/"
    assert "To Send" in page(client, url) or "Past 72 Hours" in page(client, url)
    assert (
        post(
            client,
            url + "sendings/add/",
            recipient="Owner",
            sent_at="2026-06-03T12:00",
            reference="Owner 6",
        ).status_code
        == 302
    )
    assert (
        post(
            client,
            url + "follow-up/",
            followed_on="2026-06-05",
            preventive_action="Inspect Before Use",
        ).status_code
        == 400
    )
    assert (
        post(
            client,
            url + "sendings/add/",
            recipient="Civil Aviation Authority",
            sent_at="2026-06-04T10:00",
            reference="CAA 6",
        ).status_code
        == 302
    )
    assert (
        post(
            client,
            url + "follow-up/",
            followed_on="2026-06-05",
            preventive_action="Inspect Before Use",
        ).status_code
        == 302
    )
    assert "Closed" in page(client, url)
    assert "OR-2026-001" in page(client, "/occurrence-reports/")
    assert get(signed_in(sample.stranger), url).status_code == 404


@pytest.mark.django_db
def test_follow_up_uses_the_reporters_notification_when_it_differs_from_identification(
    sample: Sample,
) -> None:
    client = signed_in(sample.lucy)
    with working_for(sample.ours.pk, sample.lucy.pk):
        by = Person.objects.get(user=sample.lucy)
    response = post(
        client,
        "/occurrence-reports/add/",
        description="Independent Notification",
        identified_at="2026-06-03T09:40",
        identified_by=str(by.pk),
        reporter_notified_at="2026-06-05T10:00",
    )
    assert response.status_code == 302
    with working_for(sample.ours.pk, sample.lucy.pk):
        report = Occurrence.objects.get()
    body = page(client, f"/occurrence-reports/{report.pk}/")
    assert "5 July 2026" in body
    assert "6 June 2026" in body


@pytest.mark.parametrize(
    ("aware", "dispatched", "initial_limit", "time_left", "follow_limit"),
    [
        ("2026-06-03T09:40", "2026-06-04T11:15", "2026-06-06T09:40", 2785, date(2026, 7, 3)),
        ("2026-11-06T15:20", "2026-11-07T10:05", "2026-11-09T15:20", 3195, date(2026, 12, 6)),
        ("2026-11-14T10:30", "2026-11-15T09:00", "2026-11-17T10:30", 2970, date(2026, 12, 14)),
    ],
)
def test_independently_recomputed_board_dates(
    aware: str, dispatched: str, initial_limit: str, time_left: int, follow_limit: date
) -> None:
    """Independent verification, 30 November 2026, elapsed minutes without rounding."""
    local = ZoneInfo("Europe/London")
    identified = datetime.fromisoformat(aware).replace(tzinfo=local)
    initial = deadline(identified)
    assert initial.astimezone(local) == datetime.fromisoformat(initial_limit).replace(tzinfo=local)
    assert initial - datetime.fromisoformat(dispatched).replace(tzinfo=local) == timedelta(
        minutes=time_left
    )
    assert follow_up_due(identified) == follow_limit


@pytest.mark.django_db
def test_the_72_hour_and_calendar_deadlines_are_inclusive(sample: Sample) -> None:
    from airworthiness_plus.management_system import occurrences

    aware = datetime(2026, 11, 14, 10, 30, tzinfo=UTC)
    with working_for(sample.ours.pk, sample.lucy.pk):
        report = occurrences.record(
            sample.ours,
            description="Clock Boundary",
            identified_at=aware,
            identified_by=Person.objects.get(user=sample.lucy),
        )
        assert occurrences.sending_status(report, aware + timedelta(hours=72)) == "To Send"
        assert (
            occurrences.sending_status(report, aware + timedelta(hours=72, seconds=1))
            == "Past 72 Hours"
        )
        assert occurrences.follow_up_status(report, date(2026, 12, 14)) == "Follow-Up Due"
        assert occurrences.follow_up_status(report, date(2026, 12, 15)) == "Follow-Up Overdue"
