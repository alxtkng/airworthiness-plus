"""Quotes, and the written work order an accepted quote becomes (REQ-627 to REQ-631).

The Quotes board, with the sample of design-system/SampleData.md. Today in
the sample is 18 November 2026. CAO.A.055(b), read in the UK text on
27 November 2026: before maintenance starts, a written work order is agreed
between the organisation and whoever requests the maintenance, clearly
establishing the maintenance to be carried out.

By hand, from the board: Q-2026-023's four lines are £1,280.00, £120.00,
£310.00 and £150.00, 186,000 pence, £1,860.00. Sent on 17 November 2026 and
valid for the organisation's 30 days, it is valid to 17 December 2026. With
the validity set to 14 days, a quote sent on 18 November is valid to
2 December; Q-2026-023 keeps 17 December.
"""

from datetime import date
from typing import Any

import pytest
from django.db import IntegrityError, transaction
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial import quotes, services
from airworthiness_plus.commercial.models import Enquiry, Outcome, Quote, QuoteLine
from airworthiness_plus.commercial.quotes import Line
from airworthiness_plus.contracts.models import OrderedBy, WorkOrder
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.sample import build, commercial, phase1
from airworthiness_rules import money
from tests.support import Sample, get, make_sample, page, post, signed_in
from tests.test_defects import Day, tables

pytestmark = pytest.mark.django_db


@pytest.fixture
def day(monkeypatch: pytest.MonkeyPatch) -> Day:
    chosen = Day()
    monkeypatch.setattr(aircraft_services, "today", lambda: chosen.today)
    return chosen


@pytest.fixture
def sample(day: Day) -> Sample:
    return make_sample()


@pytest.fixture
def fleet(sample: Sample) -> dict[str, Aircraft]:
    fleet = build.add_fleet(sample)
    phase1.add_contracts(sample.ours, sample.lucy, fleet)
    phase1.add_releases(sample.ours, sample.planner, fleet)
    return fleet


@pytest.fixture
def quoted(sample: Sample, fleet: dict[str, Aircraft]) -> dict[str, Quote]:
    commercial.add_enquiries(sample.ours, sample.administrator)
    assert commercial.add_quotes(sample.ours, sample.administrator) == 5
    with working_for(sample.ours.id, sample.reader.id):
        return {quote.reference: quote for quote in Quote.objects.all()}


def write(sample: Sample, aircraft: Aircraft, **values: Any) -> Quote:
    given: dict[str, Any] = {
        "work": "[Work]",
        "sent_on": date(2026, 11, 18),
        "lines": [Line("[Line]", 10_000)],
    }
    given.update(values)
    with working_for(sample.ours.id, sample.planner.id):
        return quotes.write_quote(aircraft, **given)


QUOTES = [
    ["Q-2026-023", "[Owner Name G-EJKL]", "G-EJKL", "Annual Check and Right Headset Socket",
     "£1,860.00", "17 December 2026", "Awaiting Acceptance", "Sent 17 November 2026",
     "E-2026-035"],
    ["Q-2026-022", "[Owner Name G-FMNO]", "G-FMNO", "50-Hour Check", "£420.00",
     "16 December 2026", "Accepted", "Work Order 16 November 2026, Not Planned", "E-2026-034"],
    ["Q-2026-021", "[Flying Club Name]", "G-DGHI", "Stabilator Trim Cable Rectification",
     "£980.00", "14 December 2026", "Accepted", "Work Order 14 November 2026, Not Planned",
     "E-2026-033"],
    ["Q-2026-020", "[Owner Name G-ABCD]", "G-ABCD",
     "Landing Light Replacement, Engine Oil and Filter Change", "£315.00", "12 December 2026",
     "Accepted", "Work Order 12 November 2026, Not Planned", "E-2026-032"],
    ["Q-2026-019", "[Syndicate Name G-CDEF]", "G-CDEF", "100-Hour Check and Propeller Spinner",
     "£2,140.00", "19 November 2026", "Accepted", "Work Order 21 October 2026, Not Planned",
     "None"],
]  # fmt: skip
LINES = [
    ["Annual Check, Cessna/Reims-Cessna 152/F152 Series (Lycoming)",
     "Maintenance Programme, Owner Declared, Issue 1", "16 Hours", "£1,280.00"],
    ["Right Headset Socket Replacement", "Deferred Defect, Limit 12 December 2026", "1.5 Hours",
     "£120.00"],
    ["Parts and Materials", "From Stores or [Parts Distributor]", "Estimate", "£310.00"],
    ["Airworthiness Review Support", "Physical Survey With the Check", "1.5 Hours", "£150.00"],
]  # fmt: skip


def test_the_quotes_page_of_the_sample(sample: Sample, quoted: dict[str, Quote]) -> None:
    """REQ-627, REQ-628, REQ-630. Golden, from the Quotes board."""
    reader = signed_in(sample.reader)
    body = page(reader, "/quotes/")
    assert tables(body) == [QUOTES]
    assert "Totals Exclude Value Added Tax" in body
    one = page(reader, f"/quotes/{quoted['Q-2026-023'].id}/")
    assert tables(one) == [LINES]
    assert "Total £1,860.00, Excluding Value Added Tax" in one
    with working_for(sample.ours.id, sample.reader.id):
        assert quotes.total(quoted["Q-2026-023"]) == 186_000
        assert [quotes.total(quote) for quote in quoted.values()] == [
            186_000, 42_000, 98_000, 31_500, 214_000]  # fmt: skip


def test_the_enquiries_follow_their_quotes(sample: Sample, quoted: dict[str, Quote]) -> None:
    """REQ-623, REQ-624, REQ-625. Golden, from the Enquiries board: E-2026-035 is Quoted,
    E-2026-034 Accepted and open; E-2026-033 and E-2026-032 are closed as accepted."""
    body = page(signed_in(sample.reader), "/enquiries/")
    open_rows, closed_rows = tables(body)
    assert [(row[0], row[6]) for row in open_rows] == [
        ("E-2026-036", "To Answer"),
        ("E-2026-035", "Quoted"),
        ("E-2026-034", "Accepted"),
    ]
    assert [(row[0], row[4]) for row in closed_rows] == [
        ("E-2026-033", "Accepted, Q-2026-021"),
        ("E-2026-032", "Accepted, Q-2026-020"),
        ("E-2026-031", "Contract Signed 9 November 2026"),
        ("E-2026-029", "Declined"),
    ]


def test_a_quote_is_written_on_the_page_and_is_in_the_history(
    sample: Sample, quoted: dict[str, Quote], fleet: dict[str, Aircraft]
) -> None:
    """REQ-627. Its customer, their name and the registration are written by the database;
    its validity is the organisation's 30 days; lines left empty are not lines."""
    client = signed_in(sample.planner)
    with working_for(sample.ours.id, sample.reader.id):
        enquiry = Enquiry.objects.get(number=36)
    form = page(client, f"/quotes/write/?enquiry={enquiry.id}")
    assert 'value="Annual Check, Robin DR 400 series (Lycoming)"' in form
    bxyz = fleet["G-BXYZ"]
    response = post(client, "/quotes/write/", aircraft=str(bxyz.id), work="Cabin Entry Step",
                    sent_on="2026-11-18", line_1_description="Cabin Entry Step Repair",
                    line_1_quantity="2 Hours", line_1_amount="160", line_3_description="Parts",
                    line_3_amount="1,234.56")  # fmt: skip
    assert response.status_code == 302
    with working_for(sample.ours.id, sample.reader.id):
        made = Quote.objects.get(work="Cabin Entry Step")
        assert (made.reference, made.customer_name, made.registration, made.customer_id) == (
            "Q-2026-024", "[Syndicate Name G-BXYZ]", "G-BXYZ", bxyz.customer_id)  # fmt: skip
        assert made.valid_to == date(2026, 12, 18)
        assert [(line.position, line.amount) for line in made.lines.all()] == [
            (1, 16_000), (2, 123_456)]  # fmt: skip
        assert quotes.total(made) == 139_456
        assert [event.action for event in Event.of(made)] == ["Created"]
    assert response["Location"] == f"/quotes/{made.id}/"
    for values, reason in (
        ({"line_1_description": "", "line_1_amount": ""}, "at Least One Line"),
        ({"line_1_amount": ""}, "Give the Amount"),
        ({"line_1_amount": "12.345"}, "Write an Amount"),
        ({"line_1_amount": "-5"}, "Write an Amount"),
        ({"line_2_amount": "5"}, "Say What This Line Is"),
    ):
        given = {"aircraft": str(bxyz.id), "work": "[Work]", "sent_on": "2026-11-18",
                 "line_1_description": "[Line]", "line_1_amount": "10"}  # fmt: skip
        refused = post(client, "/quotes/write/", **{**given, **values})
        assert refused.status_code == 200
        assert reason in refused.content.decode(), reason


def test_what_cannot_be_true_of_a_quote_is_refused(
    sample: Sample, quoted: dict[str, Quote], fleet: dict[str, Aircraft]
) -> None:
    """REQ-627. Each refusal with its reason; and the database keeps what it says."""
    abcd = fleet["G-ABCD"]
    with working_for(sample.ours.id, sample.reader.id):
        closed = Enquiry.objects.get(number=33)
        ejkl_enquiry = Enquiry.objects.get(number=35)
    for values, reason in (
        ({"work": " "}, "What Work Is Quoted"),
        ({"sent_on": date(2026, 11, 19)}, "Not Sent After Today"),
        ({"lines": []}, "at Least One Line"),
        ({"lines": [Line("[Line]", 1)] * 7}, "at Most 6 Lines"),
        ({"lines": [Line(" ", 1)]}, "Each Line Says What It Is"),
        ({"lines": [Line("[Line]", -1)]}, "Each Line Has an Amount"),
        ({"lines": [Line("[Line]", money.MOST_PENCE + 1)]}, "Each Line Has an Amount"),
        ({"enquiry": closed}, "This Enquiry Is Closed"),
        ({"enquiry": ejkl_enquiry}, "Another Aircraft"),
        ({"number": 23}, "Not Given Again"),
    ):
        with pytest.raises(services.RefusedError, match=reason):
            write(sample, abcd, **values)
    one = quoted["Q-2026-023"]
    with working_for(sample.ours.id, sample.planner.id):
        for change in ({"work": "[Other]"}, {"valid_to": date(2027, 1, 1)},
                       {"customer_name": "[Other]"}, {"registration": "G-OTHR"}):  # fmt: skip
            with pytest.raises(IntegrityError, match="never altered"), transaction.atomic():
                Quote.objects.filter(pk=one.pk).update(**change)
        with pytest.raises(IntegrityError, match="never altered"), transaction.atomic():
            QuoteLine.objects.filter(quote=one).update(amount=1)
        accepted = quoted["Q-2026-022"]
        with pytest.raises(IntegrityError, match="accepted or declined"), transaction.atomic():
            QuoteLine.objects.create(organisation=sample.ours, quote=accepted, position=9,
                                     description="[Line]", amount=1)  # fmt: skip


def test_a_quote_is_accepted_once_and_becomes_the_written_work_order(
    sample: Sample, quoted: dict[str, Quote], fleet: dict[str, Aircraft]
) -> None:
    """REQ-629, CAO.A.055(b). Accepting Q-2026-023 on the page makes the work order for
    G-EJKL, ordered by the owner on the day; a second acceptance is refused."""
    client = signed_in(sample.planner)
    one = quoted["Q-2026-023"]
    refused = post(client, f"/quotes/{one.id}/accept/", accepted_on="2026-11-16")
    assert "Not Accepted Before It Was Sent" in refused.content.decode()
    assert post(client, f"/quotes/{one.id}/accept/", accepted_on="2026-11-18").status_code == 302
    with working_for(sample.ours.id, sample.reader.id):
        one.refresh_from_db()
        order = one.work_order
        assert order is not None
        assert (order.aircraft_id, order.work, order.ordered_by, order.agreed_on) == (
            fleet["G-EJKL"].id, "Annual Check and Right Headset Socket", OrderedBy.OWNER,
            date(2026, 11, 18))  # fmt: skip
        assert order.contract_id is None
    again = post(client, f"/quotes/{one.id}/accept/", accepted_on="2026-11-18")
    assert "Already Accepted or Declined" in again.content.decode()
    assert "Accepted" in page(client, f"/quotes/{one.id}/")
    assert "Work Order 18 November 2026, Not Planned" in page(client, "/quotes/")
    with working_for(sample.ours.id, sample.planner.id):
        with pytest.raises(services.RefusedError, match="Already Accepted or Declined"):
            quotes.decline_quote(one, declined_on=date(2026, 11, 18))
        with pytest.raises(IntegrityError, match="once"), transaction.atomic():
            Quote.objects.filter(pk=one.pk).update(declined_on=date(2026, 11, 18))


def test_what_cannot_be_true_of_an_acceptance_is_refused(
    sample: Sample, quoted: dict[str, Quote], fleet: dict[str, Aircraft], day: Day
) -> None:
    """REQ-628, REQ-629. Not after it is valid to; a work order named is open, of the same
    aircraft, agreed by the day, and not another quote's. A declined quote is not accepted."""
    abcd, dghi = fleet["G-ABCD"], fleet["G-DGHI"]
    with working_for(sample.ours.id, sample.planner.id):
        taken = WorkOrder.objects.get(work="Landing Light Replacement")
        other = WorkOrder.objects.get(work="Stabilator Trim Cable Rectification")
    fresh = write(sample, abcd)
    with working_for(sample.ours.id, sample.planner.id):
        for values, reason in (
            ({"accepted_on": date(2026, 11, 19)}, "After Today"),
            ({"accepted_on": date(2026, 11, 18), "work_order": other}, "Another Aircraft"),
            ({"accepted_on": date(2026, 11, 18), "work_order": taken}, "Another Quote"),
        ):
            with pytest.raises(services.RefusedError, match=reason):
                quotes.accept_quote(fresh, **values)
    day.today = date(2026, 12, 19)
    with working_for(sample.ours.id, sample.planner.id):
        with pytest.raises(services.RefusedError, match="After It Is Valid To"):
            quotes.accept_quote(fresh, accepted_on=date(2026, 12, 19))
    assert "Expired" in page(signed_in(sample.reader), f"/quotes/{fresh.id}/")
    day.today = date(2026, 11, 18)
    later = write(sample, dghi)
    with working_for(sample.ours.id, sample.planner.id):
        order = WorkOrder.objects.create(
            organisation=sample.ours, aircraft=dghi, work="[Later]",
            ordered_by=OrderedBy.OWNER, agreed_on=date(2026, 11, 18))  # fmt: skip
    early = write(sample, dghi, sent_on=date(2026, 11, 17))
    with working_for(sample.ours.id, sample.planner.id):
        with pytest.raises(services.RefusedError, match="Agreed After"):
            quotes.accept_quote(early, accepted_on=date(2026, 11, 17), work_order=order)
        quotes.decline_quote(later, declined_on=date(2026, 11, 18))
        with pytest.raises(services.RefusedError, match="Already Accepted or Declined"):
            quotes.accept_quote(later, accepted_on=date(2026, 11, 18))
    assert "Declined 18 November 2026" in page(signed_in(sample.reader), "/quotes/")


def test_the_validity_follows_the_setting(
    sample: Sample, quoted: dict[str, Quote], fleet: dict[str, Aircraft]
) -> None:
    """REQ-620, REQ-627. Golden, as worked at the top of this file."""
    with working_for(sample.ours.id, sample.administrator.id):
        services.change_settings(
            sample.ours, reply_working_days=2, quote_valid_days=14, payment_terms_days=30,
            value_added_tax_rate=2_000, invoice_on_release=True,
        )  # fmt: skip
    assert write(sample, fleet["G-ABCD"]).valid_to == date(2026, 12, 2)
    with working_for(sample.ours.id, sample.reader.id):
        assert Quote.objects.get(number=23).valid_to == date(2026, 12, 17)
    assert "Quotes Are Valid for 14 Days" in page(signed_in(sample.reader), "/quotes/")


@settings(
    max_examples=25, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(st.lists(st.integers(0, money.MOST_PENCE), min_size=1, max_size=6))
def test_the_total_of_a_quote_is_the_sum_of_its_lines(
    sample: Sample, fleet: dict[str, Aircraft], amounts: list[int]
) -> None:
    """REQ-627, REQ-631. Property: whatever the lines, the total recorded and shown is their
    exact sum in pence."""
    made = write(sample, fleet["G-ABCD"], lines=[Line("[Line]", amount) for amount in amounts])
    with working_for(sample.ours.id, sample.reader.id):
        assert quotes.total(made) == sum(amounts)
        assert [line.amount for line in made.lines.all()] == amounts
    assert f"Total {money.pounds(sum(amounts))}, Excluding" in page(
        signed_in(sample.reader), f"/quotes/{made.id}/"
    )


@pytest.mark.parametrize("role", ["administrator", "lucy", "planner", "reviewer", "reader"])
def test_who_may_write_and_accept_a_quote(
    sample: Sample, quoted: dict[str, Quote], fleet: dict[str, Aircraft], role: str
) -> None:
    """REQ-006, REQ-630. The Continuing Airworthiness Manager and Planning and Records write,
    accept and decline a quote; every role reads. Links and forms only for those who may."""
    client = signed_in(getattr(sample, role))
    may = role in ("lucy", "planner")
    one = quoted["Q-2026-023"]
    listed = page(client, "/quotes/").split("<main", 1)[1]
    shown = page(client, f"/quotes/{one.id}/").split("<main", 1)[1]
    assert ('href="/quotes/write/"' in listed) == may
    assert ("<form" in shown) == may
    assert get(client, "/quotes/write/").status_code == (200 if may else 403)
    made = post(client, "/quotes/write/", aircraft=str(fleet["G-ABCD"].id), work="[Work]",
                sent_on="2026-11-18", line_1_description="[Line]", line_1_amount="10")  # fmt: skip
    assert made.status_code == (302 if may else 403)
    declined = post(client, f"/quotes/{one.id}/decline/", declined_on="2026-11-18")
    assert declined.status_code == (302 if may else 403)
    assert post(client, f"/quotes/{one.id}/accept/", accepted_on="2026-11-18").status_code in (
        (200,) if may else (403,))  # fmt: skip


def test_another_organisations_quotes_are_not_found_or_shown(
    sample: Sample, quoted: dict[str, Quote], fleet: dict[str, Aircraft]
) -> None:
    """REQ-002, REQ-003, REQ-630."""
    stranger = signed_in(sample.stranger)
    one = quoted["Q-2026-023"]
    assert get(stranger, f"/quotes/{one.id}/").status_code == 404
    assert post(stranger, f"/quotes/{one.id}/accept/", accepted_on="2026-11-18").status_code == 404
    body = page(stranger, "/quotes/")
    assert "Q-2026" not in body and "G-EJKL" not in body
    refused = post(stranger, "/quotes/write/", aircraft=str(fleet["G-ABCD"].id),
                   work="[Work]", sent_on="2026-11-18", line_1_description="[Line]",
                   line_1_amount="10")  # fmt: skip
    assert "Select a valid choice" in refused.content.decode()
    with working_for(sample.other.id, sample.stranger.id):
        with pytest.raises(Exception, match="own organisation"), transaction.atomic():
            QuoteLine.objects.create(organisation=sample.other, quote_id=one.id, position=1,
                                     description="[Line]", amount=1)  # fmt: skip


def test_the_quotes_of_the_sample_are_added_once(sample: Sample, quoted: dict[str, Quote]) -> None:
    """REQ-218."""
    assert commercial.add_quotes(sample.ours, sample.administrator) == 0
    with working_for(sample.ours.id, sample.reader.id):
        assert Quote.objects.count() == 5
        order = WorkOrder.objects.get(quote__number=19)
        assert (order.outcome, order.closed_on) == ("Completed", date(2026, 11, 4))
        assert order.work_done is not None and order.work_done.description == "100-Hour Check"
        assert Enquiry.objects.get(number=33).outcome == Outcome.ACCEPTED
