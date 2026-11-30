"""Help: what each sidebar item holds, who it shows for, its point and the limits behind alerts.

REQ-660 to REQ-667. The Help board of the canvas (`canvas/Guide.dc.html`)
gives the content. Its references are corrected from the record
(design-system/Decisions.md, Regulation Facts, and the code), never taken
from the board: the board gives ML.A.904 for the copy of a review
certificate, which ML.A.903(f) holds. A time limit is read from the
constant or the setting the system works with, so Help and the system
cannot differ.
"""

import itertools
import re
from decimal import Decimal

import pytest
from django.urls import reverse
from playwright.sync_api import Page

from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.help import content, views
from airworthiness_plus.history.session import working_for
from airworthiness_plus.interface import formatting, navigation
from airworthiness_plus.organisations import configuration
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.training.models import AssessmentStandard, Subject, TrainingCycle
from airworthiness_rules import contracts, maintenance_experience, records, review
from tests.accessibility_scan import violations
from tests.support import Sample, page, sidebar_of, signed_in
from tests.test_browser import ORIGIN, in_browser, made


def board_items() -> dict[str, navigation.Item]:
    return {item.label: item for group in navigation.BOARD for item in group.items}


def entry(label: str) -> content.Entry:
    return next(one for one in content.ENTRIES if one.item == label)


def limit(rule: str) -> content.TimeLimit:
    return next(one for one in content.TIME_LIMITS if one.rule == rule)


def test_every_item_of_the_board_has_one_entry_and_every_entry_an_item() -> None:
    """REQ-661. One entry for each item of ``BOARD``, tied by the item's label."""
    labels = [one.item for one in content.ENTRIES]
    board_labels = [item.label for group in navigation.BOARD for item in group.items]
    assert len(board_labels) == len(set(board_labels)), "a sidebar item appears twice"
    assert len(labels) == len(set(labels)), "an item has two entries"
    missing = set(board_items()) - set(labels)
    assert not missing, f"no Help entry in help/content.py for {sorted(missing)}"
    unknown = set(labels) - set(board_items())
    assert not unknown, f"Help entries with no item of navigation.BOARD: {sorted(unknown)}"


def test_the_check_of_entries_finds_an_item_with_none_and_an_entry_with_no_item() -> None:
    """REQ-661. The check itself, broken both ways."""
    assert content.unmatched((*content.ENTRIES[1:],)) == ({content.ENTRIES[0].item}, set())
    extra = content.Entry("Not an Item", "Nothing", "None")
    assert content.unmatched((*content.ENTRIES, extra)) == (set(), {"Not an Item"})
    assert content.unmatched(content.ENTRIES) == (set(), set())


def test_an_entry_is_not_yet_built_exactly_while_its_item_has_no_page() -> None:
    """REQ-660, REQ-661. A phase that builds an item rewrites its entry from the code."""
    items = board_items()
    for one in content.ENTRIES:
        built = items[one.item].address is not None
        assert one.not_yet_built is not built, (
            f"{one.item}: the page is {'built' if built else 'not built'}; rewrite its Help "
            "entry in help/content.py from the code and set not_yet_built and comes_with"
        )
        assert bool(one.comes_with) is one.not_yet_built, one.item
    assert not entry("Hazard Log").not_yet_built
    assert not entry("Hazard Log").comes_with
    assert not entry("Help").not_yet_built


def test_every_entry_says_what_it_holds_and_gives_a_point_or_says_it_has_none() -> None:
    """REQ-660. Every entry is filled in; an item with no point says why."""
    for one in content.ENTRIES:
        assert one.holds.strip(), one.item
        assert one.point.strip(), one.item
    assert entry("Invoices").point.startswith("None")
    assert entry("Marketplace").point.startswith("None")


def test_who_an_item_shows_for_is_read_from_the_board_and_the_role_matrix() -> None:
    """REQ-660. Shown For is the sidebar's own: decision 5 shows Hazard Log to Part-CAO."""
    lines = {line.item: line for line in views.item_lines()}
    assert lines["Release to Service"].shown_for == "Part-CAO, Part-145"
    assert lines["Hazard Log"].shown_for == "Part-CAO, Part-CAMO, Part-145"
    assert lines["Goods In"].shown_for == ("Part-CAO With the Maintenance Privilege, Part-145")
    assert lines["Users"].roles == "Administrator"
    assert lines["Aircraft"].roles == "Every Role"
    assert lines["Dashboard"].section == "Head of the Sidebar"
    assert lines["Help"].section == "Foot of the Sidebar"
    assert lines["Defects"].section == "Continuing Airworthiness"
    assert lines["Stores"].views == "Stock; Quarantine and Scrap; Fabricated Parts"
    assert [line.item for line in views.item_lines()] == list(board_items())


def test_the_board_references_are_corrected_from_the_record() -> None:
    """REQ-662. Each correction is listed with what the board gives."""
    copy = limit("Copy of the Review Certificate to the Civil Aviation Authority")
    assert copy.point == "ML.A.903(f)"
    assert [fix.board for fix in copy.corrections] == ["ML.A.904, Appendix I"]
    assert "CAO.A.070" not in entry("Work Packages").point
    assert [fix.board for fix in entry("Work Packages").corrections] == ["CAO.A.070"]
    level_2 = limit("Level 2 Finding")
    assert "CAO.B.060" in level_2.point
    assert "CAO.B.050" not in level_2.point
    review_early = limit("Early Airworthiness Review")
    assert review_early.point == "ML.A.903(d)"
    every = [fix for one in content.ENTRIES for fix in one.corrections] + [
        fix for one in content.TIME_LIMITS for fix in one.corrections
    ]
    assert len(every) >= 20
    for fix in every:
        assert fix.board and fix.record, fix
    for label in ("Required Reading", "Notices"):
        assert "GM1 145.A.200(a)(4)" in entry(label).point
        assert "To Be Checked" not in entry(label).point
        assert "Safety Promotion" in entry(label).point
    for label in ("Release to Service", "Manuals and Procedures", "Marketplace"):
        assert entry(label).corrections, label
    assert "Data Queries" in entry("Maintenance Data").holds


def test_help_gives_all_three_extension_conditions_from_the_extension_form() -> None:
    """REQ-662. ML.A.901(c)(1) to (3) and the three confirmations taken at extension."""
    validity = limit("Airworthiness Review Certificate Validity").says(Organisation())
    assert "Continuously Managed" in validity
    assert "Approved Maintenance Organisations" in validity
    assert "No Evidence or Reason" in validity


def test_a_time_limit_is_read_from_the_constant_the_system_uses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """REQ-663. Change the constant and Help changes with it: nothing is copied."""
    organisation = Organisation(name="Sample")
    copy = limit("Copy of the Review Certificate to the Civil Aviation Authority")
    release = limit("Certificate of Release to Service in the Records")
    ended = limit("Contract Ended for Non-Compliance")
    assert copy.says(organisation) == "Within 10 Days of Issue or Extension"
    assert release.says(organisation) == "Within 30 Days of Completion"
    monkeypatch.setattr(review, "COPY_TO_AUTHORITY_DAYS", 11)
    monkeypatch.setattr(records, "RELEASE_RECORD_DAYS", 31)
    monkeypatch.setattr(contracts, "OWNER_NOTICE_DAYS", 15)
    assert copy.says(organisation) == "Within 11 Days of Issue or Extension"
    assert release.says(organisation) == "Within 31 Days of Completion"
    assert ended.says(organisation) == (
        "The Owner Tells the Civil Aviation Authority Within 15 Days From the Day It Ended"
    )


def test_a_lead_time_is_the_organisations_setting() -> None:
    """REQ-663. The Due Soon lead times and deferral limits are read from the organisation."""
    organisation = Organisation(
        name="Sample",
        due_soon_days=45,
        due_soon_hours=Decimal("12.5"),
        due_soon_cycles=7,
        review_alert_days=60,
        deferral_days_certifying_staff=21,
    )
    said = {
        one.rule: one.says(organisation)
        for one in content.TIME_LIMITS
        if one.source is content.Source.SETTING
    }
    assert said["Due Soon, Calendar Limits"] == "45 Days"
    assert said["Due Soon, Hours"] == "12.5 Hours"
    assert said["Due Soon, Cycles"] == "7 Cycles"
    assert said["Earlier Alert for Review Certificates"] == "60 Days"
    assert said["Deferred Defect, Certifying Staff"] == "21 Days"
    organisation.review_alert_days = None
    assert limit("Earlier Alert for Review Certificates").says(organisation) == "Off"
    for one in content.TIME_LIMITS:
        if one.source is content.Source.SETTING:
            assert one.limit is not None, one.rule


def test_the_experience_windows_come_from_the_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-663. The assessment window and involvement period follow the rules in use."""
    monkeypatch.setattr(maintenance_experience, "WINDOW_YEARS", 3, raising=False)
    monkeypatch.setattr(review, "INVOLVEMENT_WINDOW_MONTHS", 36, raising=False)
    org = Organisation()
    assert "in 3 Years" in limit("Certifying Staff Experience").says(org)
    assert "in Every 36 Months" in limit("Airworthiness Review Staff Recency").says(org)


def test_a_limit_not_yet_in_the_code_is_to_be_confirmed_when_its_phase_lands() -> None:
    """REQ-663. No number is written down for a limit the system does not yet hold."""
    organisation = Organisation(name="Sample")
    occurrence = limit("Occurrence Report")
    assert "Within 72 Hours of Identification" in occurrence.says(organisation)
    retention = limit("Maintenance Records Retention")
    assert retention.limit is None
    assert "To Be Confirmed" in retention.says(organisation)
    for one in content.TIME_LIMITS:
        assert (one.limit is None) is (one.source is content.Source.TO_BE_CONFIRMED), one.rule
        assert bool(one.lands_with) is (one.limit is None), one.rule


def test_the_status_marks_are_read_from_the_words_the_system_marks() -> None:
    """REQ-664. Every word given a dot by the system is on Help under its colour."""
    marks = views.status_lines()
    assert [line.mark for line in marks] == ["Red", "Amber", "Green", "No Mark"]
    words = {word for line in marks for word in line.words}
    assert words == set(formatting.STATUS_MARKS)
    assert marks[0].css == "stop"
    assert "Overdue" in marks[0].words


def test_the_competency_scale_is_available_with_the_assessment() -> None:
    """REQ-665. The scale and its minimum are the organisation's settings (decision 6)."""
    assert not entry("Competency Assessments").not_yet_built
    assert [row.meaning for row in content.COMPETENCY_SCALE] == [
        "No Understanding of the Subject",
        "Minimum Level of Competence",
        "Highly Competent, Able to Train or Mentor Peers",
    ]
    assert [factor.number for factor in content.BEHAVIOURS] == [
        "4.1",
        "4.2",
        "4.3",
        "4.4",
        "4.5",
        "4.6",
    ]


@pytest.mark.django_db
def test_the_help_page_shows_every_item_with_a_way_to_find_one(sample: Sample) -> None:
    """REQ-660, REQ-666. Headings in order, a list of the sections, a searchable table."""
    body = page(signed_in(sample.reader), "/help/")
    main = body.split('<main id="content"', 1)[1].split("</main>", 1)[0]
    headings = re.findall(r"<h([1-6])[^>]*>(.*?)</h\1>", main)
    assert [level for level, _ in headings].count("1") == 1
    assert headings[0] == ("1", "Help")
    levels = [int(level) for level, _ in headings]
    assert all(after <= before + 1 for before, after in itertools.pairwise(levels))
    contents = main.split('<nav aria-label="On This Page">', 1)[1].split("</nav>", 1)[0]
    for level, text in headings:
        if level == "2":
            ids = re.findall(rf'<h2 id="([a-z-]+)">{re.escape(text)}</h2>', main)
            assert ids, text
            assert f'<a href="#{ids[0]}">{text}</a>' in contents
    assert '<table data-search="always">' in main
    for label in board_items():
        assert f'id="item-{views.slug(label)}"' in main, label
    hazard_row = main.split('id="item-hazard-log"', 1)[1].split("</tr>", 1)[0]
    assert "Hazard Log" in hazard_row and "<td>Built</td>" in hazard_row
    assert '<a href="/">Aircraft</a>' in main
    assert "ML.A.903(f)" in main
    assert "Within 10 Days of Issue or Extension" in main
    assert "Minimum Score Set by Your Organisation Is 5" in main


@pytest.mark.django_db
def test_help_is_built_for_every_role_and_marked_where_it_stands(sample: Sample) -> None:
    """REQ-667. Every role may read Help; the foot of the sidebar links it."""
    assert board_items()["Help"].action is Action.VIEW_RECORDS
    for user in sample.by_role().values():
        body = page(signed_in(user), "/help/")
        foot = sidebar_of(body, "Settings and Help")
        assert '<a href="/help/" aria-current="page">Help</a>' in foot
        user_cell = body.split('id="item-users">', 1)[1].split("</td>", 1)[0]
        linked = f'<a href="{reverse("users")}">Users</a>'
        assert user_cell == (linked if user.may(Action.MANAGE_USERS_AND_ROLES) else "Users")


@pytest.mark.django_db
def test_help_shows_the_lead_times_of_the_organisation_signed_in(sample: Sample) -> None:
    """REQ-663, REQ-667. Help reads the organisation's own settings, and no other's."""
    with working_for(sample.ours.id, sample.administrator.id):
        AssessmentStandard.objects.create(organisation=sample.ours, minimum=7)
        TrainingCycle.objects.create(
            organisation=sample.ours, subject=Subject.HUMAN_FACTORS, interval_months=18
        )
        configuration.set_lead_times(
            Organisation.objects.get(pk=sample.ours.id),
            due_soon_days=44,
            due_soon_hours=Decimal("10.0"),
            due_soon_cycles=10,
            review_alert_days=None,
        )
    ours = page(signed_in(sample.reader), "/help/")
    theirs = page(signed_in(sample.stranger), "/help/")
    assert "<td>Due Soon, Calendar Limits</td><td>44 Days</td>" in ours
    assert "<td>Due Soon, Calendar Limits</td><td>30 Days</td>" in theirs
    assert "Minimum Score Set by Your Organisation Is 7" in ours
    assert "Minimum Score Set by Your Organisation Is 5" in theirs
    assert "<td>Human Factors Training</td><td>Every 18 Months</td>" in ours
    assert "<td>Human Factors Training</td><td>Every 2 Years</td>" in theirs


@pytest.mark.django_db
def test_an_item_is_found_by_the_search_above_the_table_in_a_browser(sample: Sample) -> None:
    """REQ-666. Typing an item's name leaves its row; the count says how many are shown."""
    pages = {"/help/": made(signed_in(sample.reader), "/help/")}

    def check(browser_page: Page) -> None:
        browser_page.goto(f"{ORIGIN}/help/")
        assert violations(browser_page) == []
        search = browser_page.get_by_label("Search This Table").first
        rows = browser_page.locator("main table").first.locator("tbody tr:not(.detail)")
        assert rows.count() == len(board_items())
        search.fill("hazard log")
        visible = [row for row in rows.all() if row.is_visible()]
        assert len(visible) == 1
        assert "Hazard Log" in (visible[0].text_content() or "")
        toggle = visible[0].get_by_role("button", name="Show Details")
        toggle.focus()
        browser_page.keyboard.press("Enter")
        assert toggle.get_attribute("aria-expanded") == "true"
        assert (
            browser_page.locator("tr.detail:visible").get_by_text("Roles", exact=True).count() == 1
        )
        browser_page.keyboard.press("Space")
        assert toggle.get_attribute("aria-expanded") == "false"
        search.fill("item with no matches")
        assert not any(row.is_visible() for row in rows.all())
        search.fill("")
        assert all(row.is_visible() for row in rows.all())
        browser_page.locator("main nav[aria-label='On This Page'] a").nth(2).click()
        assert browser_page.url.endswith("#time-limits")

    in_browser(pages, check)
