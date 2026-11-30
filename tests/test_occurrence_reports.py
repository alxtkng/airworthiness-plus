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
