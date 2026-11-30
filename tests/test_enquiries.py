"""Enquiries and the commercial settings (REQ-620 to REQ-626).

The Enquiries board, with the sample of design-system/SampleData.md. Today
in the sample is 18 November 2026. Nothing here is the regulation's: the
reply within 2 working days is the organisation's setting, with the
canvas value as its default (prompts/canvas-build.md, decision 6).

By hand: E-2026-036, received on Tuesday 17 November 2026, is answered
within 2 working days, by Thursday 19 November. With the setting changed to
1 working day, an enquiry received on Friday 20 November is answered by
Monday 23 November, and by Tuesday 24 November if Monday 23 November is
recorded as a bank holiday; E-2026-036 keeps its 19 November.
"""

from datetime import date
from typing import Any

import pytest
from django.db import IntegrityError, transaction

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial import services
from airworthiness_plus.commercial.models import Enquiry, Outcome, Settings, Source
from airworthiness_plus.contracts.models import Contract
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.sample import build, commercial, phase1
from airworthiness_plus.staffing.roster_models import BankHoliday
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
    return fleet


@pytest.fixture
def enquiries(sample: Sample, fleet: dict[str, Aircraft]) -> dict[str, Enquiry]:
    assert commercial.add_enquiries(sample.ours, sample.administrator) == 7
    with working_for(sample.ours.id, sample.reader.id):
        return {enquiry.reference: enquiry for enquiry in Enquiry.objects.all()}


def record(sample: Sample, **values: Any) -> Enquiry:
    given: dict[str, Any] = {
        "name": "[Prospective Customer]",
        "asked_for": "[Work]",
        "received_on": date(2026, 11, 18),
        "source": Source.OTHER,
    }
    given.update(values)
    with working_for(sample.ours.id, sample.planner.id):
        return services.record_enquiry(sample.ours, **given)


# The sample

OPEN = [
    ["E-2026-036", "[Prospective Customer]", "[Registration]",
     "Annual Check, Robin DR 400 series (Lycoming)", "17 November 2026", "Marketplace",
     "To Answer", "Not Yet a Customer", "Wooden Structure", "Reply by 19 November 2026"],
    ["E-2026-035", "[Owner Name G-EJKL]", "G-EJKL", "Annual Check and Right Headset Socket",
     "10 November 2026", "Existing Customer", "Answered", "[Owner Name G-EJKL]", "",
     "Replied 11 November 2026"],
    ["E-2026-034", "[Owner Name G-FMNO]", "G-FMNO", "50-Hour Check", "13 November 2026",
     "Existing Customer", "Answered", "[Owner Name G-FMNO]", "", "Replied 16 November 2026"],
    ["E-2026-033", "[Flying Club Name]", "G-DGHI", "Stabilator Trim Cable Rectification",
     "14 November 2026", "Existing Customer", "Answered", "[Flying Club Name]", "",
     "Replied 14 November 2026"],
    ["E-2026-032", "[Owner Name G-ABCD]", "G-ABCD", "Landing Light Replacement",
     "11 November 2026", "Existing Customer", "Answered", "[Owner Name G-ABCD]", "",
     "Replied 12 November 2026"],
]  # fmt: skip
CLOSED = [
    ["E-2026-031", "[Owner Name G-HKLM]", "G-HKLM", "Continuing Airworthiness Management",
     "Contract Signed 9 November 2026", "9 November 2026", "", "2 November 2026"],
    ["E-2026-029", "[Prospective Customer]", "[Registration]", "Engine Overhaul, Turbine",
     "Declined", "28 October 2026", "Outside Scope of Approval", "27 October 2026"],
]  # fmt: skip


def test_the_enquiries_page_of_the_sample(sample: Sample, enquiries: dict[str, Enquiry]) -> None:
    """REQ-622, REQ-623, REQ-625. Golden, from the Enquiries board: the open enquiries newest
    first, each with its reply day or reply, and those closed in the last 90 days."""
    body = page(signed_in(sample.reader), "/enquiries/")
    assert tables(body) == [OPEN, CLOSED]
    assert (
        "Reply to New Enquiries Within 2 Working Days, the Organisation"
        "\N{RIGHT SINGLE QUOTATION MARK}s Setting" in body
    )
    assert enquiries["E-2026-036"].reply_by == date(2026, 11, 19)
    assert enquiries["E-2026-034"].reply_by == date(2026, 11, 17)


def test_an_enquiry_past_its_reply_day_with_no_reply_is_overdue(
    sample: Sample, enquiries: dict[str, Enquiry], day: Day
) -> None:
    """REQ-623. Red only once the day for the reply has passed (Decisions.md, Interface)."""
    reader = signed_in(sample.reader)
    one = enquiries["E-2026-036"]
    day.today = date(2026, 11, 19)
    assert "To Answer" in page(reader, f"/enquiries/{one.id}/")
    day.today = date(2026, 11, 20)
    assert '<span class="status status-stop">Overdue</span>' in page(
        reader, f"/enquiries/{one.id}/"
    )
    with working_for(sample.ours.id, sample.planner.id):
        services.record_reply(one, date(2026, 11, 20))
    assert "Answered" in page(reader, f"/enquiries/{one.id}/")


def test_an_enquiry_is_recorded_on_the_page_and_is_in_the_history(
    sample: Sample, enquiries: dict[str, Enquiry], fleet: dict[str, Aircraft]
) -> None:
    """REQ-622. From a customer and of an aircraft of the records: the database writes the
    customer's name and the registration. The next number of the year is 37."""
    client = signed_in(sample.planner)
    assert "Record an Enquiry" in page(client, "/enquiries/record/")
    bxyz = fleet["G-BXYZ"]
    response = post(client, "/enquiries/record/", customer=str(bxyz.customer_id),
                    aircraft=str(bxyz.id), asked_for="Cabin Entry Step Repair",
                    received_on="2026-11-18", source="Existing Customer")  # fmt: skip
    assert response.status_code == 302
    with working_for(sample.ours.id, sample.reader.id):
        made = Enquiry.objects.get(asked_for="Cabin Entry Step Repair")
        assert (made.reference, made.name, made.registration) == (
            "E-2026-037", "[Syndicate Name G-BXYZ]", "G-BXYZ")  # fmt: skip
        assert made.reply_by == date(2026, 11, 20)
        assert [event.action for event in Event.of(made)] == ["Created"]
        assert Event.of(made).get().actor_id == sample.planner.id
    assert response["Location"] == f"/enquiries/{made.id}/"
    assert record(sample).reference == "E-2026-038"


def test_what_cannot_be_true_of_an_enquiry_is_refused(
    sample: Sample, enquiries: dict[str, Enquiry], fleet: dict[str, Aircraft]
) -> None:
    """REQ-622. Each refusal with its reason."""
    abcd, bxyz = fleet["G-ABCD"], fleet["G-BXYZ"]
    for values, reason in (
        ({"asked_for": " "}, "Says What Is Asked For"),
        ({"received_on": date(2026, 11, 19)}, "Not Received After Today"),
        ({"name": ""}, "Names Who It Is From"),
        ({"customer": abcd.customer}, "Only If They Are Not Yet a Customer"),
        ({"aircraft": abcd, "registration": "G-ABCD"}, "Not in the Records"),
        ({"name": "", "customer": abcd.customer, "aircraft": bxyz}, "Owned by Another Customer"),
        ({"source": "Telephone"}, "How It Reached"),
        ({"number": 36}, "Not Given Again"),
    ):
        with pytest.raises(services.RefusedError, match=reason):
            record(sample, **values)
    refused = post(signed_in(sample.planner), "/enquiries/record/", asked_for="[Work]",
                   received_on="2026-11-18", source="Other")  # fmt: skip
    assert refused.status_code == 200
    assert "Names Who It Is From" in refused.content.decode()


def test_the_reply_and_the_outcome_are_each_recorded_once(
    sample: Sample, enquiries: dict[str, Enquiry], fleet: dict[str, Aircraft]
) -> None:
    """REQ-623, REQ-624. On the page, then refused a second time by the service and the
    database. Declining says why; closing records the reply if none was."""
    client = signed_in(sample.planner)
    one = enquiries["E-2026-036"]
    assert post(client, f"/enquiries/{one.id}/reply/", replied_on="2026-11-16").status_code == 200
    assert post(client, f"/enquiries/{one.id}/reply/", replied_on="2026-11-18").status_code == 302
    again = post(client, f"/enquiries/{one.id}/reply/", replied_on="2026-11-18")
    assert "Already Recorded" in again.content.decode()
    refused = post(client, f"/enquiries/{one.id}/close/", outcome="Declined",
                   closed_on="2026-11-18")  # fmt: skip
    assert "A Declined Enquiry Says Why" in refused.content.decode()
    closed = post(client, f"/enquiries/{one.id}/close/", outcome="Declined",
                  closed_on="2026-11-18", reason="Outside Scope of Approval")  # fmt: skip
    assert closed.status_code == 302
    with working_for(sample.ours.id, sample.planner.id):
        one.refresh_from_db()
        assert (one.outcome, one.closed_on) == (Outcome.DECLINED, date(2026, 11, 18))
        with pytest.raises(services.RefusedError, match="Already Closed"):
            services.close_enquiry(one, outcome=Outcome.WITHDRAWN, closed_on=date(2026, 11, 18))
        for change in ({"reason": "[Other]"}, {"replied_on": date(2026, 11, 17)}):
            with pytest.raises(IntegrityError), transaction.atomic():
                Enquiry.objects.filter(pk=one.pk).update(**change)
        other = enquiries["E-2026-035"]
        cases: tuple[tuple[dict[str, Any], str], ...] = (
            ({"outcome": Outcome.ACCEPTED}, "Through a Quote the Customer Accepted"),
            ({"outcome": Outcome.CONTRACT_SIGNED}, "Name the Contract"),
            ({"outcome": Outcome.WITHDRAWN, "reason": "[Why]"}, "Only When an Enquiry Is Declined"),
            ({"outcome": Outcome.WITHDRAWN, "closed_on": date(2026, 11, 9)}, "Before It Was"),
            ({"outcome": Outcome.WITHDRAWN, "closed_on": date(2026, 11, 19)}, "After Today"),
            (
                {"outcome": Outcome.CONTRACT_SIGNED,
                 "contract": Contract.objects.get(registration="G-BXYZ")},
                "Another Aircraft",
            ),
        )  # fmt: skip
        for values, reason in cases:
            values.setdefault("closed_on", date(2026, 11, 18))
            with pytest.raises(services.RefusedError, match=reason):
                services.close_enquiry(other, **values)
        # Withdrawn with no reply recorded before: the reply is the day it closed.
        fresh = record(sample)
        services.close_enquiry(fresh, outcome=Outcome.WITHDRAWN, closed_on=date(2026, 11, 18))
        fresh.refresh_from_db()
        assert fresh.replied_on == date(2026, 11, 18)


def test_what_an_enquiry_says_is_never_altered(
    sample: Sample, enquiries: dict[str, Enquiry], fleet: dict[str, Aircraft]
) -> None:
    """REQ-622. The database refuses a change to what was received, and writes the
    customer's name and the registration itself whatever the application sends."""
    one = enquiries["E-2026-035"]
    with working_for(sample.ours.id, sample.planner.id):
        for change in (
            {"asked_for": "[Other]"},
            {"received_on": date(2026, 11, 9)},
            {"reply_by": date(2026, 11, 30)},
            {"number": 99},
            {"name": "[Other]"},
        ):
            with pytest.raises(IntegrityError, match="never altered"), transaction.atomic():
                Enquiry.objects.filter(pk=one.pk).update(**change)
        abcd = fleet["G-ABCD"]
        made = Enquiry.objects.create(
            organisation=sample.ours, year=2026, number=500, customer=abcd.customer,
            name="[Typed]", aircraft=abcd, registration="G-TYPE", asked_for="[Work]",
            received_on=date(2026, 11, 18), source=Source.OTHER, reply_by=date(2026, 11, 20),
        )  # fmt: skip
        made.refresh_from_db()
        assert (made.name, made.registration) == ("[Owner Name G-ABCD]", "G-ABCD")
        with pytest.raises(IntegrityError), transaction.atomic():
            Enquiry.objects.create(
                organisation=sample.ours, year=2026, number=501, name="[Name]",
                asked_for="[Work]", received_on=date(2026, 11, 18), source=Source.OTHER,
                reply_by=date(2026, 11, 18),
            )  # fmt: skip


def test_the_reply_day_follows_the_setting_and_the_bank_holidays(
    sample: Sample, enquiries: dict[str, Enquiry], day: Day
) -> None:
    """REQ-620, REQ-621. Golden, as worked at the top of this file."""
    day.today = date(2026, 11, 20)
    with working_for(sample.ours.id, sample.administrator.id):
        services.change_settings(
            sample.ours, reply_working_days=1, quote_valid_days=30, payment_terms_days=30,
            value_added_tax_rate=2_000, invoice_on_release=True,
        )  # fmt: skip
    assert record(sample, received_on=date(2026, 11, 20)).reply_by == date(2026, 11, 23)
    with working_for(sample.ours.id, sample.administrator.id):
        BankHoliday.objects.create(organisation=sample.ours, on=date(2026, 11, 23), name="[Day]")
    assert record(sample, received_on=date(2026, 11, 20)).reply_by == date(2026, 11, 24)
    with working_for(sample.ours.id, sample.reader.id):
        assert Enquiry.objects.get(number=36).reply_by == date(2026, 11, 19)


def test_the_commercial_settings(sample: Sample) -> None:
    """REQ-620. The canvas values are the defaults; the Administrator changes them within
    their bounds; every role reads them; a change is in the history."""
    reader = signed_in(sample.reader)
    body = page(reader, "/settings/commercial/")
    for shown in ("2 Working Days, Monday to Friday Except Recorded Bank Holidays",
                  "30 Days", "<dd>20%</dd>", "<dd>Yes</dd>"):  # fmt: skip
        assert shown in body, shown
    assert "/settings/commercial/change/" not in body
    assert 'href="/settings/commercial/"' in page(reader, "/settings/")
    for user in (sample.lucy, sample.planner, sample.reviewer, sample.reader):
        assert get(signed_in(user), "/settings/commercial/change/").status_code == 403
    admin = signed_in(sample.administrator)
    assert "/settings/commercial/change/" in page(admin, "/settings/commercial/")
    values = {"reply_working_days": "3", "quote_valid_days": "14", "payment_terms_days": "0",
              "value_added_tax_rate": "17.5"}  # fmt: skip
    assert post(admin, "/settings/commercial/change/", **values).status_code == 302
    body = page(reader, "/settings/commercial/")
    assert "3 Working Days" in body and "14 Days" in body and "<dd>17.5%</dd>" in body
    assert "<dd>No</dd>" in body and "0 Days" in body
    for wrong in ({"reply_working_days": "0"}, {"reply_working_days": "21"},
                  {"quote_valid_days": "366"}, {"payment_terms_days": "-1"},
                  {"value_added_tax_rate": "100.5"},
                  {"value_added_tax_rate": "twenty"}):  # fmt: skip
        assert post(admin, "/settings/commercial/change/", **{**values, **wrong}).status_code == 200
    with working_for(sample.ours.id, sample.administrator.id):
        found = Settings.objects.get()
        assert found.value_added_tax_rate == 1_750
        assert [event.action for event in Event.of(found)] == ["Created"]
        with pytest.raises(services.RefusedError, match="0% to 100%"):
            services.change_settings(
                sample.ours, reply_working_days=2, quote_valid_days=30, payment_terms_days=30,
                value_added_tax_rate=10_001, invoice_on_release=True,
            )  # fmt: skip
        with pytest.raises(IntegrityError), transaction.atomic():
            Settings.objects.filter(pk=found.pk).update(reply_working_days=21)


@pytest.mark.parametrize("role", ["administrator", "lucy", "planner", "reviewer", "reader"])
def test_who_may_record_an_enquiry(
    sample: Sample, enquiries: dict[str, Enquiry], role: str
) -> None:
    """REQ-006, REQ-626. The Continuing Airworthiness Manager and Planning and Records record
    an enquiry, its reply and its outcome; every role reads. A link or form is shown only to
    a role that may use it."""
    client = signed_in(getattr(sample, role))
    may = role in ("lucy", "planner")
    one = enquiries["E-2026-036"]
    listed = page(client, "/enquiries/").split("<main", 1)[1]
    shown = page(client, f"/enquiries/{one.id}/").split("<main", 1)[1]
    assert ('href="/enquiries/record/"' in listed) == may
    assert ("<form" in shown) == may
    assert get(client, "/enquiries/record/").status_code == (200 if may else 403)
    made = post(client, "/enquiries/record/", name="[Name]", asked_for="[Work]",
                received_on="2026-11-18", source="Other")  # fmt: skip
    assert made.status_code == (302 if may else 403)
    replied = post(client, f"/enquiries/{one.id}/reply/", replied_on="2026-11-18")
    assert replied.status_code == (302 if may else 403)
    closed = post(client, f"/enquiries/{one.id}/close/", outcome="Withdrawn",
                  closed_on="2026-11-18")  # fmt: skip
    assert closed.status_code == (302 if may else 403)


def test_another_organisations_enquiries_are_not_found_or_shown(
    sample: Sample, enquiries: dict[str, Enquiry], fleet: dict[str, Aircraft]
) -> None:
    """REQ-002, REQ-003, REQ-626."""
    stranger = signed_in(sample.stranger)
    one = enquiries["E-2026-035"]
    assert get(stranger, f"/enquiries/{one.id}/").status_code == 404
    assert post(stranger, f"/enquiries/{one.id}/reply/", replied_on="2026-11-18").status_code == 404
    body = page(stranger, "/enquiries/")
    assert "E-2026" not in body and "G-EJKL" not in body
    refused = post(stranger, "/enquiries/record/", customer=str(fleet["G-EJKL"].customer_id),
                   asked_for="[Work]", received_on="2026-11-18", source="Other")  # fmt: skip
    assert "Select a valid choice" in refused.content.decode()
    with working_for(sample.other.id, sample.stranger.id):
        with pytest.raises(Exception, match="own organisation"), transaction.atomic():
            Enquiry.objects.create(
                organisation=sample.other, year=2026, number=1,
                customer_id=fleet["G-EJKL"].customer_id,
                name="[Name]", asked_for="[Work]", received_on=date(2026, 11, 18),
                source=Source.OTHER, reply_by=date(2026, 11, 20),
            )  # fmt: skip
        assert services.record_enquiry(
            sample.other, name="[Name]", asked_for="[Work]", received_on=date(2026, 11, 18),
            source=Source.OTHER,
        ).reference == "E-2026-001"  # fmt: skip


def test_the_sample_is_added_once(sample: Sample, enquiries: dict[str, Enquiry]) -> None:
    """REQ-218. A second run adds nothing."""
    assert commercial.add_enquiries(sample.ours, sample.administrator) == 0
    with working_for(sample.ours.id, sample.reader.id):
        assert Enquiry.objects.count() == 7
