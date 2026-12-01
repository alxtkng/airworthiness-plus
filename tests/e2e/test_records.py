"""Sample record workflows through rendered browser forms."""

from typing import Literal

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.e2e.browser import (
    browser_page,
    choose_aircraft,
    definition,
    fill,
    form_with,
    open_row_action,
    reveal,
    save,
    sign_in,
    signed_in,
    submit,
    totp,
    wait_for_next_code,
)
from tests.e2e.conftest import Account, RunningSite


def test_record_and_close_a_defect(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/defects/")
        page.get_by_role("link", name="Record a Defect", exact=True).click()
        save(
            page,
            "Record Defect",
            {
                "aircraft": "G-FMNO",
                "title": "Test cabin light",
                "found_on": "2026-11-17",
                "chapter": "33",
                "system": "Lights",
                "decision": "Deferred",
                "basis": "Pilot-in-Command",
                "decided_on": "2026-11-18",
            },
            "Test cabin light",
        )
        detail = page.url
        form = form_with(page, "rectification")
        fill(form, {"rectification": "Bulb replaced", "closed_on": "2026-11-16"})
        submit(page, form.get_by_role("button"))
        expect(page.get_by_role("alert")).to_contain_text("Before")
        page.goto(detail)
        expect(page.locator("main")).not_to_contain_text("Bulb replaced")
        form = form_with(page, "rectification")
        fill(form, {"rectification": "Bulb replaced", "closed_on": "2026-11-18"})
        submit(page, form.get_by_role("button"))
        page.reload()
        expect(page.locator("main")).to_contain_text("Bulb replaced")


def test_component_fit_limit_and_removal(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/components/")
        page.get_by_role("link", name="Add a Component", exact=True).click()
        save(
            page,
            "Add Component",
            {
                "name": "Test Pump",
                "part_number": "TEST-P-1",
                "serial_number": "TEST-18",
                "basis": "Service Life Limit",
                "limit_hours": "500.0",
                "source": "[Test manual]",
            },
            "Test Pump",
        )
        save(
            page,
            "Record Installation",
            {
                "aircraft": "G-ABCD",
                "position": "Test position",
                "fitted_on": "2026-11-18",
                "airframe_hours_fitted": "6412.6",
                "airframe_cycles_fitted": "0",
                "hours_at_fitting": "5.0",
                "cycles_at_fitting": "0",
                "release_document": "TEST-FIT-18",
            },
            "495.0",
        )
        save(page, "Change Limit", {"limit_hours": "600.0"}, "595.0")
        save(
            page,
            "Record Removal",
            {
                "removed_on": "2026-11-18",
                "airframe_hours_removed": "6412.6",
                "airframe_cycles_removed": "0",
                "removal_reason": "Test inspection",
                "sent_to": "Test workshop",
                "due_back_on": "2026-11-28",
            },
            "28 November 2026",
        )


def test_contract_keeps_the_signed_owner(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/contracts/")
        page.get_by_role("link", name="G-CDEF", exact=True).first.click()
        contract = page.url
        owner = definition(page, "Owner")
        assert owner == "[Syndicate Name G-CDEF]"
        page.goto("/customers/")
        page.get_by_role("link", name=owner, exact=True).click()
        save(page, f"Save the Record of {owner}", {"name": "Test Syndicate"}, "Test Syndicate")
        page.goto(contract)
        assert definition(page, "Owner") == owner


@pytest.mark.parametrize("organisation", ["your-organisation", "second-organisation"])
def test_problem_and_permanent_note(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
    organisation: str,
) -> None:
    with signed_in(chromium, live_site, personas[organisation][1]) as page:
        page.goto("/problem-log/")
        save(page, "Add Entry", {"problem": "Test discrepancy in the logbook"}, "Test discrepancy")
        row = page.locator("main tr:not(.detail)").filter(has_text="Test discrepancy")
        form = reveal(row).locator("form")
        fill(form, {"kind": "Solution", "text": "Checked against the original logbook"})
        submit(page, form.get_by_role("button", name="Add to This Entry"))
        page.reload()
        expect(row).to_contain_text("Solved")
        expect(reveal(row)).to_contain_text("Checked against the original logbook")


@pytest.mark.parametrize("organisation", ["your-organisation", "second-organisation"])
def test_aircraft_programme_and_directive(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
    organisation: str,
) -> None:
    with signed_in(chromium, live_site, personas[organisation][1]) as page:
        page.goto("/")
        page.get_by_role("link", name="Add an Aircraft", exact=True).click()
        aircraft = {
            "registration": "G-TTST",
            "type_rating": "Piper PA-28 Series (Lycoming)",
            "serial_number": "TEST-301",
            "manufacturer": "[Test Maker]",
            "designation": "Variant A",
            "regime": "Part 21",
            "dated": "2026-11-16",
            "hours": "120.5",
            "cycles": "93",
        }
        form = form_with(page, "registration")
        fill(form, aircraft)
        submit(page, form.get_by_role("button"))
        expect(page.get_by_role("alert")).to_contain_text("Choose a Customer or Name a New One")
        fill(form, {**aircraft, "owner": "[Test Owner]"})
        submit(page, form.get_by_role("button"))
        page.reload()
        expect(page.locator("main h1")).to_have_text("G-TTST")
        record = page.url
        page.get_by_role("link", name="Enter Hours and Cycles", exact=True).click()
        form = form_with(page, "counter")
        form.locator('[name="counter"]').select_option(index=1)
        fill(form, {"dated": "2026-11-17", "hours": "124.0", "cycles": "95"})
        submit(page, form.get_by_role("button"))
        page.reload()
        expect(page.locator("main")).to_contain_text("124.0")

        page.get_by_role("link", name="Maintenance Programme", exact=True).click()
        programme = page.url
        page.get_by_role("link", name="Record the Programme", exact=True).click()
        form = form_with(page, "basis")
        fill(
            form,
            {
                "basis": "Design Approval Holder's Instructions",
                "reference": "[Test plan]",
                "hours_per_day": "1.0",
            },
        )
        submit(page, form.get_by_role("button"))
        page.reload()
        expect(page.locator("main")).to_contain_text("[Test plan]")
        page.get_by_role("link", name="Add a Task", exact=True).click()
        form = form_with(page, "title")
        form.locator('[name="counter"]').select_option(index=1)
        fill(
            form,
            {
                "title": "Cabin light inspection",
                "kind": "Programme Task",
                "source": "[Test manual]",
                "interval_hours": "20.0",
                "starts_dated": "2026-11-16",
                "starts_hours": "120.0",
                "starts_cycles": "93",
            },
        )
        submit(page, form.get_by_role("button"))
        page.goto(programme)
        expect(page.locator("main")).to_contain_text("Cabin light inspection")

        page.goto("/directives/")
        page.get_by_role("link", name="Record an Airworthiness Directive", exact=True).click()
        form = form_with(page, "number")
        fill(
            form,
            {
                "number": "TEST-2026-01",
                "authority": "[Test Authority]",
                "subject": "Cabin light cable",
                "effective_date": "2026-11-01",
                "revision": "1",
            },
        )
        submit(page, form.get_by_role("button"))
        page.reload()
        expect(page.locator("main")).to_contain_text("TEST-2026-01")
        page.goto(record)
        page.get_by_role("link", name="Airworthiness Directives", exact=True).click()
        open_row_action(page, "TEST-2026-01", "Decide Applicability")
        form = form_with(page, "decision")
        form.locator('[name="counter"]').select_option(index=1)
        fill(
            form,
            {
                "decision": "Applicable",
                "basis": "Applies to this model",
                "starts_dated": "2026-11-16",
                "starts_hours": "120.0",
                "starts_cycles": "93",
                "first_hours": "10.0",
                "repeat_hours": "10.0",
            },
        )
        submit(page, form.get_by_role("button"))
        page.reload()
        row = page.locator("main tbody tr:not(.detail)").filter(has_text="TEST-2026-01")
        expect(row).to_contain_text("Applicable")
        open_row_action(page, "TEST-2026-01", "Record Compliance")
        form = form_with(page, "method")
        fill(
            form,
            {
                "method": "Visual cable inspection",
                "dated": "2026-11-17",
                "hours": "124.0",
                "cycles": "95",
            },
        )
        submit(page, form.get_by_role("button"))
        expect(row).to_contain_text("Visual cable inspection")
        open_row_action(page, "TEST-2026-01", "Record Terminating Action")
        form = form_with(page, "action")
        fill(form, {"action": "Replacement cable fitted", "on": "2026-11-18"})
        submit(page, form.get_by_role("button"))
        expect(row).to_contain_text("Replacement cable fitted")


def test_service_bulletin_owner_decision(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/modifications/")
        page.get_by_role("link", name="Record a Service Bulletin", exact=True).click()
        save(
            page,
            "Record Service Bulletin",
            {
                "aircraft": "G-BXYZ",
                "title": "Test inspection notice",
                "reference": "TEST-SB-18",
                "classification": "Recommended",
                "sent_on": "2026-11-17",
                "reminder_on": "2026-11-25",
                "decision": "Awaiting Owner",
            },
            "Test inspection notice",
        )
        open_row_action(page, "Test inspection notice", "Record the Owner Decision")
        save(
            page,
            "Record Owner Decision",
            {
                "decision": "Accepted",
                "detail": "At next scheduled check",
                "decided_on": "2026-11-18",
            },
            "At next scheduled check",
        )


def test_maintenance_data_revision_and_amendment_check(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/maintenance-data/")
        page.locator('a[href="/maintenance-data/add/"]').first.click()
        form = form_with(page, "title")
        form.locator('[name="held"]').check()
        save(
            page,
            "Record Maintenance Data",
            {
                "title": "Test maintenance sheet",
                "author": "[Test Author]",
                "kind": "Airworthiness Directive",
                "applies_to": "Piper PA-28 Series (Lycoming)",
                "revision": "TEST-1",
                "revision_date": "2026-11-15",
                "provided_by": "Test data owner",
                "evidence": "Written Confirmation",
                "evidence_dated": "2026-11-15",
            },
            "TEST-1",
        )
        data_set = page.url
        bad_revision = page.get_by_role("button", name="Record New Revision", exact=True)
        fill(
            bad_revision.locator("xpath=ancestor::form[1]"),
            {"revision": "TEST-2", "revision_date": "2026-11-14"},
        )
        submit(page, bad_revision)
        expect(page.get_by_role("alert")).to_contain_text("Before")
        page.goto(data_set)
        expect(page.locator("main")).not_to_contain_text("TEST-2")
        save(
            page,
            "Record New Revision",
            {
                "revision": "TEST-2",
                "revision_date": "2026-11-17",
            },
            "TEST-2",
        )
        expect(page.locator("main")).to_contain_text("TEST-1")
        save(
            page,
            "Record Amendment Check",
            {
                "checked_on": "2026-11-18",
                "result": "Test revision checked",
                "next_due": "2027-01-18",
            },
            "18 January 2027",
        )
        save(
            page,
            "Record Amendment Status",
            {
                "evidence": "Work Order",
                "dated": "2026-11-18",
            },
            "Work Order",
        )
        save(page, "Record as No Longer Held", {"on": "2026-11-18"}, "No Longer Held")


def test_contract_work_order_and_closure(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/contracts/")
        page.get_by_role("link", name="Draw Up a Contract", exact=True).click()
        save(
            page,
            "Record Contract",
            {
                "aircraft": "G-FMNO",
                "scope": "Limited Tasks",
                "tasks": "Test programme review",
                "type_of_operation": "Private",
                "owner_address": "10 Test Road",
                "signed_on": "2026-11-12",
            },
            "Test programme review",
        )
        contract = page.url
        page.goto("/contracts/")
        page.get_by_role("link", name="Record a Work Order", exact=True).click()
        save(
            page,
            "Record Work Order",
            {
                "aircraft": "G-FMNO",
                "work": "Test panel inspection",
                "ordered_by": "Owner",
                "agreed_on": "2026-11-13",
            },
            "Test panel inspection",
        )
        open_row_action(page, "Test panel inspection", "Close the Work Order")
        save(
            page,
            "Close Work Order",
            {
                "outcome": "Withdrawn",
                "closed_on": "2026-11-14",
            },
            "Withdrawn",
        )
        page.goto(contract)
        save(
            page,
            "End the Contract",
            {
                "ended_on": "2026-11-15",
                "end_reason": "Non-Conformity With the Contract",
            },
            "29 November 2026",
        )
        save(page, "Record the Day", {"told_on": "2026-11-16"}, "16 November 2026")


def test_departure_records_owner_copy_and_withdrawal(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        choose_aircraft(page, "G-ABCD", "Maintenance Programme")
        page.get_by_role("link", name="Record a Departure", exact=True).click()
        form = form_with(page, "task")
        fill(
            form,
            {
                "task": "Test inspection interval",
                "manufacturer": "500 hours",
                "programme_says": "On condition",
                "compensating_measures": "Check at every service",
                "justification": "Test inspection evidence",
                "recorded_on": "2026-11-16",
            },
        )
        submit(page, form.get_by_role("button"))
        page.reload()
        row = page.locator("main tr:not(.detail)").filter(has_text="Test inspection interval")
        expect(row).to_be_visible()
        copy = reveal(row).get_by_role("button", name="Record Owner Copy Sent", exact=True)
        fill(copy.locator("xpath=ancestor::form[1]"), {"on": "2026-11-17"})
        submit(page, copy)
        page.reload()
        expect(row).to_contain_text("Sent 17 November 2026")
        withdraw = reveal(row).get_by_role("button", name="Withdraw Departure", exact=True)
        fill(withdraw.locator("xpath=ancestor::form[1]"), {"on": "2026-11-18"})
        submit(page, withdraw)
        page.reload()
        details = reveal(row)
        expect(
            details.get_by_text("Withdrawn", exact=True).locator("xpath=following-sibling::dd[1]")
        ).to_have_text("18 November 2026")
        expect(details).to_contain_text("Test inspection evidence")


def test_annual_programme_review_keeps_checklist_and_calculates_next_due(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        choose_aircraft(page, "G-ABCD", "Maintenance Programme")
        save(page, "Start the Annual Review", {}, "0 of 6 Complete")
        checklist = page.get_by_role("button", name="Save the Review", exact=True)
        form = checklist.locator("xpath=ancestor::form[1]")
        notes = form.locator('[name$="_note"]')
        points = form.get_by_role("checkbox")
        expect(notes).to_have_count(6)
        expect(points).to_have_count(6)
        for index in range(6):
            notes.nth(index).fill(f"[Test annual review evidence {index + 1}]")
            points.nth(index).check()
        submit(page, checklist)
        expect(page.locator("main")).to_contain_text("6 of 6 Complete")
        save(
            page,
            "Complete the Review",
            {
                "completed_on": "2026-11-18",
            },
            "Annual Review Completed 18 November 2026",
        )
        assert definition(page, "Last Reviewed") == "18 November 2026"
        assert definition(page, "Next Review By") == "18 November 2027"


def test_directive_source_check_records_next_check(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/directives/")
        page.get_by_role("link", name="Record a Source", exact=True).click()
        save(
            page,
            "Record Source",
            {
                "name": "Test State of Design Authority",
                "covers": "Airframes",
            },
            "Test State of Design Authority",
        )
        open_row_action(page, "Test State of Design Authority", "Record a Check")
        save(
            page,
            "Record Check",
            {
                "checked_on": "2026-11-18",
                "next_check_on": "2026-12-02",
            },
            "2 December 2026",
        )
        row = page.locator("main tr:not(.detail)").filter(has_text="Test State of Design Authority")
        expect(row).to_contain_text("18 November 2026")
        expect(row).to_contain_text("2 December 2026")


def test_administrator_records_maintenance_authorisation(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/staff/")
        page.get_by_role("link", name="Chris Moore", exact=True).click()
        page.get_by_role("link", name="Record Maintenance Authorisation").click()
        save(
            page,
            "Save Authorisation",
            {
                "reference": "TEST-CA-42",
                "scope": "Piper PA-28 Airframe",
                "valid_from": "2026-11-15",
                "valid_to": "2026-12-01",
            },
            "TEST-CA-42",
        )
        page.reload()
        row = page.get_by_role("row").filter(has_text="TEST-CA-42")
        expect(row).to_contain_text("Chris Moore")
        expect(row).to_contain_text("1 December 2026")
        row.get_by_role("link", name="TEST-CA-42").click()
        save(
            page,
            "Save Evidence",
            {
                "kind": "Approved Maintenance Employment",
                "evidence_reference": "TEST-EMP-1",
                "qualification_basis": "Approved maintenance employment within this scope",
                "starts_on": "2025-01-01",
                "ends_on": "2025-06-30",
            },
            "TEST-EMP-1",
        )
        page.get_by_role("link", name="Recency", exact=True).click()
        assessed = page.get_by_role("row").filter(has_text="TEST-CA-42")
        expect(assessed).to_contain_text("6 Complete Months")
        expect(assessed).to_contain_text("Duration Met")
        assessed.get_by_role("link", name="TEST-CA-42").click()
        evidence = page.locator("main tbody tr:not(.detail)").filter(has_text="TEST-EMP-1")
        button = reveal(evidence).get_by_role("button", name="Withdraw Evidence")
        fill(button.locator("xpath=ancestor::form[1]"), {"reason": "Wrong employment dates"})
        submit(page, button)
        expect(reveal(evidence)).to_contain_text("Wrong employment dates")
        page.get_by_role("link", name="Recency", exact=True).click()
        expect(assessed).to_contain_text("Further Evidence Needed")
        assessed.get_by_role("link", name="TEST-CA-42").click()
        save(
            page,
            "Withdraw Authorisation",
            {"withdrawn_from": "2026-11-18", "reason": "Authorisation superseded"},
            "Authorisation superseded",
        )
        expect(page.locator("main")).to_contain_text("Withdrawn From")


def test_administrator_records_recurrent_training(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/staff/")
        page.get_by_role("link", name="Chris Moore", exact=True).click()
        page.get_by_role("link", name="Record Recurrent Training").click()
        save(
            page,
            "Save Training",
            {
                "subject": "Human Factors",
                "evidence_reference": "TEST-TR-65",
                "completed_on": "2025-11-15",
                "due_on": "2027-11-15",
            },
            "TEST-TR-65",
        )
        page.reload()
        row = page.get_by_role("row").filter(has_text="TEST-TR-65")
        expect(row).to_contain_text("Human Factors")
        expect(row).to_contain_text("15 November 2027")
        page.goto("/staff/")
        expect(page.get_by_role("row").filter(has_text="Chris Moore")).to_contain_text(
            "Human Factors, Completed 15 November 2025, Due 15 November 2027"
        )


def test_administrator_records_staff_approvals_and_limits(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/staff/")
        page.get_by_role("link", name="Add a Person", exact=True).click()
        save(
            page,
            "Add Person",
            {
                "full_name": "[Test Records Assistant]",
                "role": "Planning",
                "licence": "TEST-112",
                "joined_on": "2026-11-16",
            },
            "TEST-112",
        )
        assert definition(page, "Name") == "[Test Records Assistant]"

        page.goto("/settings/")
        save(
            page,
            "Save Organisation Details",
            {
                "name": "[Test Continuing Airworthiness]",
                "address": "18 Test Road",
            },
            "18 Test Road",
        )
        save(
            page,
            "Save Deferral Limits",
            {
                "deferral_days_non_required": "11",
                "deferral_days_with_agreement": "10",
                "deferral_days_certifying_staff": "9",
            },
            "11 Days",
        )
        save(page, "Save Reweigh Threshold", {"threshold": "2.5"}, "Reweigh Threshold")
        expect(form_with(page, "threshold").locator('[name="threshold"]')).to_have_value("2.5")
        save(
            page,
            "Record an Approval Held",
            {
                "approval": "Part-145",
                "reference": "UK.145.[Test]",
            },
            "UK.145.[Test]",
        )
        row = page.locator("main tr:not(.detail)").filter(has_text="UK.145.[Test]")
        end = reveal(row).get_by_role("button", name="Record Part-145 as No Longer Held")
        fill(end.locator("xpath=ancestor::form[1]"), {"on": "2026-11-18"})
        submit(page, end)
        page.reload()
        expect(row).to_contain_text("No Longer Held From 18 November 2026")

        page.goto("/organisation/")
        save(
            page,
            "Record Approval",
            {
                "reference": "TEST-RECORDS-431",
                "dated": "2026-11-17",
            },
            "TEST-RECORDS-431",
        )
        save(page, "Record Parallel Run", {"started_on": "2026-05-18"}, "18 May 2026")


def test_open_transfer_checklist_keeps_aircraft_out_of_fleet(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/")
        registration = page.get_by_role("link", name="G-HKLM", exact=True)
        expect(registration).to_have_count(0)
        page.get_by_role("link", name="Transfers", exact=True).click()
        row = page.locator("main tbody tr:not(.detail)").filter(has=registration)
        expect(row).to_contain_text("Records 14 of 18 Received")
        form = reveal(row).locator("form")
        # Let the server validate the count, as it must for a stale form.
        form.locator("input[name=received]").evaluate("(input) => input.removeAttribute('max')")
        fill(form, {"received": "999"})
        submit(page, form.get_by_role("button", name="Save", exact=True))
        expect(page.get_by_role("alert")).to_have_text("Enter 18 or Fewer Records")
        count = page.get_by_label("Records Received", exact=True)
        expect(count).to_be_visible()
        expect(count).to_have_value("999")
        expect(row).to_contain_text("Records 14 of 18 Received")
        form = form_with(page, "received")
        fill(form, {"received": "16"})
        submit(page, form.get_by_role("button", name="Save", exact=True))
        expect(row).to_contain_text("Records 16 of 18 Received")
        form = reveal(row).locator("form")
        fill(form, {"received": "18"})
        submit(page, form.get_by_role("button", name="Save and Move to Fleet"))
        page.goto("/")
        expect(registration).to_have_count(0)
        page.get_by_role("link", name="Transfers", exact=True).click()
        expect(row).to_contain_text("Records 18 of 18 Received")
        checklist_row = page.locator("main tr:not(.detail)").filter(
            has_text="Exposition Scope of Work"
        )
        item = reveal(checklist_row).locator("form")
        fill(item, {"state": "Complete", "note": "Checked in test exposition revision 8"})
        submit(page, item.get_by_role("button"))
        page.reload()
        expect(checklist_row).to_contain_text("Checked in test exposition revision 8")

        page.goto("/")
        page.get_by_role("link", name="Add an Aircraft", exact=True).click()
        form = form_with(page, "records_expected")
        fill(
            form,
            {
                "registration": "G-TTFR",
                "type_rating": "Piper PA-28 Series (Lycoming)",
                "regime": "Part 21",
                "owner": "[Test Owner]",
                "records_expected": "3",
            },
        )
        submit(page, form.get_by_role("button"))
        page.goto("/transfers/")
        save(page, "Start the Checklist for G-TTFR", {}, "0 of 10 Complete")


def test_configuration_position_is_saved_before_baseline(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/transfers/")
        page.get_by_role("link", name="Set Up Configuration", exact=True).click()
        expect(page.locator("main h1")).to_have_text("Set Up Configuration, G-HKLM")
        expect(page.locator("main")).to_contain_text("A Configuration Baseline Is Not Signed")
        form = form_with(page, "product")
        form.locator('[name="tracked"]').check()
        fill(form, {"product": "Airframe", "chapter": "33", "name": "Test cabin light"})
        submit(page, form.get_by_role("button"))
        row = page.locator("main tr:not(.detail)").filter(has_text="Test cabin light")
        expect(row).to_contain_text("Not Recorded")
        record = reveal(row).locator("form")
        fill(
            record,
            {
                "part_number": "TEST-11",
                "serial_number": "TEST-12",
                "source": "Test inspection",
            },
        )
        submit(page, record.get_by_role("button"))
        page.reload()
        expect(row).to_contain_text("TEST-12")
        expect(row).to_contain_text("Test inspection")
        expect(page.get_by_role("button", name="Sign Configuration Baseline")).to_have_count(0)


def test_certifying_staff_evidence_is_retained_with_release_and_deferral(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    admin, _, _, planner, _ = personas["your-organisation"]
    scope = "G-ABCD Airframe, Inspection and Deferral"
    with signed_in(chromium, live_site, admin) as page:
        page.goto("/staff/")
        page.get_by_role("link", name="Sam Patel", exact=True).click()
        page.get_by_role("link", name="Record Maintenance Authorisation").click()
        save(
            page,
            "Save Authorisation",
            {"reference": "TEST-CA-81", "scope": scope, "valid_from": "2026-11-01"},
            "TEST-CA-81",
        )
    evidence = {
        "maintenance_authorisation": f"Sam Patel, TEST-CA-81, {scope}, From 1 November 2026",
        "scope_confirmed": "on",
    }
    with signed_in(chromium, live_site, planner) as page:
        page.goto("/defects/")
        page.get_by_role("link", name="Record a Defect", exact=True).click()
        save(
            page,
            "Record Defect",
            {
                **evidence,
                "aircraft": "G-ABCD",
                "title": "Test certified light deferral",
                "found_on": "2026-11-18",
                "chapter": "33",
                "system": "Lights",
                "decision": "Deferred",
                "basis": "Certifying Staff",
                "decided_on": "2026-11-18",
                "decided_by": "Sam Patel",
            },
            "Test certified light deferral",
        )
        assert definition(page, "Certification Evidence") == "TEST-CA-81, Scope Confirmed"

        choose_aircraft(page, "G-ABCD", "Maintenance Programme")
        page.get_by_role("link", name="Record Work Done", exact=True).click()
        work = "Inspection covered by TEST-CA-81"
        save(
            page,
            "Record Work",
            {"description": work, "dated": "2026-11-18", "hours": "6412.6", "cycles": "0"},
            work,
        )
        row = page.locator("main tr:not(.detail)").filter(has_text=work)
        reveal(row).get_by_role("link", name="Record Certificate of Release to Service").click()
        save(
            page,
            "Record Certificate",
            {
                **evidence,
                "performed_on": "2026-11-18",
                "cleared": "on",
                "panels": "No Panels Removed",
                "signed_evidence": "Fictitious signed ordinary release clearance",
                "accountability": "Fixture tools accounted for",
                "reference": "TEST-RELEASE-81",
                "kind": "Organisation Certifying Staff",
                "issued_by": "Sam Patel",
                "issued_on": "2026-11-18",
            },
            "Sam Patel",
        )
        page.goto("/release-to-service/")
        expect(reveal(row)).to_contain_text("TEST-CA-81, Scope Confirmed")
        expect(page.locator("main")).to_contain_text("Unverified Historical Evidence")


def _record_critical_card_completion(
    page: Page,
    reference: str,
    performer: str,
    *,
    with_dispatch_card: bool = False,
    structured: bool = False,
) -> None:
    page.goto("/maintenance-data/add/")
    save(
        page,
        "Record Maintenance Data",
        {
            "title": "Test Piper Maintenance Instructions",
            "author": "Piper",
            "kind": (
                "Instructions for Continued Airworthiness, From a Type or "
                "Supplementary Type Certificate Holder"
            ),
            "held": "on",
            "revision": "1",
            "revision_date": "2026-11-16",
            "check_due": "2026-11-30",
        },
        "Test Piper Maintenance Instructions",
    )
    page.goto("/work-packages/")
    page.get_by_role("link", name="Build a Work Package").click()
    save(
        page,
        "Build a Work Package",
        {
            "aircraft": "G-ABCD",
            "reference": reference,
            "title": "Test Landing Light",
            "location": "Bay 2",
            "starts_on": "2026-11-18",
            "ends_on": "2026-11-19",
        },
        reference,
    )
    page.get_by_role("link", name="Link Work Order").click()
    save(
        page,
        "Link Work Order",
        {"order": "Landing Light Replacement (12 November 2026)"},
        "Landing Light Replacement",
    )
    page.get_by_role("link", name="Add Work Card").click()
    extra = {"structured_steps": "Check test indicator\n*Verify test return"} if structured else {}
    save(
        page,
        "Add Work Card",
        {
            "title": "Test Landing Light Card",
            "data_set": "Test Piper Maintenance Instructions",
            "instruction": "Chapter 33",
            "planned_hours": "2.0",
            "critical": "on",
            "inspection_hours": "0.5",
            **extra,
        },
        "Test Landing Light Card",
    )
    if with_dispatch_card:
        page.get_by_role("link", name="Add Work Card").click()
        save(
            page,
            "Add Work Card",
            {
                "title": "Test Dispatch Cover Card",
                "data_set": "Test Piper Maintenance Instructions",
                "instruction": "Chapter 33",
                "planned_hours": "1.0",
            },
            "Test Dispatch Cover Card",
        )
    page.get_by_role("link", name="Issue Work Package").click()
    save(page, "Issue Work Package", {}, "Revision 1")
    if structured:
        for step in (1, 2):
            page.get_by_text("Test Landing Light Card", exact=True).last.click()
            page.get_by_role("link", name=f"Sign Step {step}").click()
            save(
                page,
                f"Sign Step {step}",
                {"evidence": f"Test result for step {step}", "consent": "on"},
                reference,
            )
    if with_dispatch_card:
        page.get_by_role("row").filter(has_text="Test Landing Light Card").get_by_role(
            "link", name="Record Signed Work"
        ).click()
    else:
        page.get_by_role("link", name="Record Signed Work").click()
    save(
        page,
        "Record Signed Work",
        {
            "performed_by": performer,
            "revision": "1",
            "completed_on": "2026-11-18",
            "sign_off_reference": "Signed test card",
            "hours": "6412.6",
            "cycles": "0",
        },
        "Awaiting Inspection",
    )


def test_pin_approval_on_legacy_issued_package(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/work-packages/")
        page.get_by_role("link", name="WP-LEGACY-CUSTODY", exact=True).click()
        page.get_by_role("link", name="Record Governing Approval").click()
        save(
            page,
            "Record Governing Approval",
            {"approval": "Part-CAO", "evidence": "Signed original package approval evidence"},
            "Signed original package approval evidence",
        )
        expect(page.locator("main")).to_contain_text("UK.CAO.[Number]")


def test_work_package_from_draft_to_release(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/staff/")
        page.get_by_role("link", name="Sam Patel", exact=True).click()
        page.get_by_role("link", name="Record Maintenance Authorisation").click()
        save(
            page,
            "Save Authorisation",
            {
                "reference": "TEST-PACKAGE-AUTH",
                "scope": "Piper PA-28 aircraft maintenance release",
                "valid_from": "2026-11-16",
            },
            "TEST-PACKAGE-AUTH",
        )

        for action in (
            "Register a Tool",
            "Approve a Control Basis",
            "Issue a Tool",
            "Record Use and Pre-use Inspection",
            "Accept Tool Return",
        ):
            page.goto("/tools/delegations/add/")
            save(
                page,
                "Record Tool Delegation",
                {
                    "approval": "Part-CAO",
                    "person": "[Planning and Records Name]",
                    "action": action,
                    "site": "Bay 2",
                    "starts_on": "2026-11-18",
                    "ends_on": "2026-12-31",
                    "procedure": "Fictitious CAE C.3 revision 2",
                    "authority": f"Fictitious signed grant for {action}",
                },
                f"Fictitious signed grant for {action}",
            )

    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/maintenance-data/add/")
        save(
            page,
            "Record Maintenance Data",
            {
                "title": "Test Piper Maintenance Instructions",
                "author": "Piper",
                "kind": (
                    "Instructions for Continued Airworthiness, From a Type or "
                    "Supplementary Type Certificate Holder"
                ),
                "held": "on",
                "revision": "1",
                "revision_date": "2026-11-16",
                "check_due": "2026-11-30",
            },
            "Test Piper Maintenance Instructions",
        )
        page.goto("/work-packages/")
        page.get_by_role("link", name="Build a Work Package").click()
        save(
            page,
            "Build a Work Package",
            {
                "aircraft": "G-ABCD",
                "reference": "WP-2026-TEST",
                "title": "Test Landing Light",
                "location": "Bay 2",
                "starts_on": "2026-11-18",
                "ends_on": "2026-11-19",
            },
            "WP-2026-TEST",
        )
        page.get_by_role("link", name="Link Work Order").click()
        save(
            page,
            "Link Work Order",
            {"order": "Landing Light Replacement (12 November 2026)"},
            "Landing Light Replacement",
        )
        page.get_by_role("link", name="Add Work Card").click()
        save(
            page,
            "Add Work Card",
            {
                "title": "Test Landing Light Card",
                "data_set": "Test Piper Maintenance Instructions",
                "instruction": "Chapter 33",
                "planned_hours": "2.0",
                "critical": "on",
                "inspection_hours": "0.5",
            },
            "Test Landing Light Card",
        )
        page.get_by_role("link", name="Issue Work Package").click()
        save(page, "Issue Work Package", {}, "Revision 1")
        package = page.url
        page.goto("/tools/add/")
        save(
            page,
            "Register a Tool",
            {
                "approval": "Part-CAO",
                "asset_id": "E2E-ADAPTER",
                "description": "Fictitious job adapter",
                "site": "Bay 2",
                "location": "Tools board",
                "owner": "Organisation",
            },
            "Fictitious job adapter",
        )
        tool = page.url
        page.get_by_role("link", name="Record Control Basis").click()
        save(
            page,
            "Record Control Basis",
            {
                "kind": "Before each use",
                "instruction": "Check fixture",
                "instruction_revision": "1",
                "method": "Inspect surfaces",
                "limits": "No damage",
                "decision_basis": "Fictitious fixture procedure",
                "scope": "Landing light fixture orientation",
            },
            "Check fixture",
        )
        page.get_by_role("link", name="Issue Tool", exact=True).click()
        issue_form = page.get_by_role("button", name="Issue Tool").locator("xpath=ancestor::form")
        fill(
            issue_form,
            {
                "package": "WP-2026-TEST",
                "custodian": "Sam Patel",
                "location": "Bay 2 fixture bench",
                "evidence": "Fictitious handover",
            },
        )
        attempts = issue_form.evaluate("""async form => {
            const first = new FormData(form);
            const second = new FormData(form);
            second.set("request_id", crypto.randomUUID());
            const submit = body => fetch(form.action, {method: "POST", body});
            const responses = await Promise.all([submit(first), submit(second)]);
            return Promise.all(responses.map(async response => ({
                url: response.url,
                duplicate: (await response.text()).includes("The tool already has an open issue"),
            })));
        }""")
        successes = [entry for entry in attempts if "/tools/issues/" in entry["url"]]
        assert len(successes) == 1 and sum(entry["duplicate"] for entry in attempts) == 1
        issue = successes[0]["url"]
        page.goto(issue)
        expect(page.locator("main")).to_contain_text("Fictitious handover")
        page.get_by_role("link", name="Record Pre-Use Inspection").click()
        save(
            page,
            "Record Pre-Use Inspection",
            {
                "card": "Test Landing Light Card",
                "revision": "1",
                "passed": "on",
                "evidence": "Faces sound",
            },
            "Faces sound",
        )
        page.get_by_role("link", name="Record Actual Use").click()
        inspection = page.locator('[name="inspection"] option').nth(1)
        save(
            page,
            "Record Actual Use",
            {
                "card": "Test Landing Light Card",
                "revision": "1",
                "inspection": inspection.inner_text(),
                "configuration": "Test orientation",
                "evidence": "Fictitious task-specific signed use reference",
            },
            "Fictitious task-specific signed use reference",
        )
        page.goto(tool)
        page.get_by_role("link", name="Record Historical Tool Claim").click()
        save(
            page,
            "Record Historical Tool Claim",
            {
                "occurred_on": "2026-11-17",
                "claim": "Earlier use reported",
                "attributed_to": "Fictitious engineer",
                "subject": "Fictitious aircraft",
                "source": "Fictitious worksheet",
                "gaps": "Actual custody unverified",
            },
            "Actual custody unverified",
        )
        page.goto(package)
        expect(page.locator("main")).to_contain_text(
            "Fictitious task-specific signed use reference"
        )
        page.get_by_role("link", name="Record Signed Work").click()
        save(
            page,
            "Record Signed Work",
            {
                "performed_by": "Sam Patel",
                "revision": "1",
                "completed_on": "2026-11-18",
                "sign_off_reference": "Signed test card",
                "hours": "6412.6",
                "cycles": "0",
            },
            "Awaiting Inspection",
        )
        review = page.locator(".package-review")
        expect(review).to_contain_text("1 Awaiting Inspection")
        expect(review).to_contain_text("Awaiting Signed Evidence")
        review.get_by_role("link", name="Review Tool Issues and Returns").press("Enter")
        expect(page.locator("#tool-accountability:target")).to_be_visible()
        expect(page.locator("section[aria-labelledby=tool-accountability]")).to_contain_text(
            "Issued at"
        )
        review.get_by_role("link", name="Test Landing Light Card", exact=True).press("Enter")
        row = page.locator("tr:target")
        expect(row).to_contain_text("Awaiting Inspection")
        row.get_by_role("link", name="Record Independent Inspection").click()
        save(
            page,
            "Record Independent Inspection",
            {
                "inspector": "Chris Moore",
                "inspected_on": "2026-11-18",
                "qualification": "Test inspection authorisation",
                "evidence": "Function checked",
            },
            "1 of 1 Cards",
        )
        expect(review.get_by_text("1 Awaiting Inspection")).to_have_count(0)
        expect(page.get_by_role("row").filter(has_text="Test Landing Light Card")).to_contain_text(
            "Signed"
        )
        release_values = {
            "reference": "TEST-PACKAGE-CRS",
            "issued_by": "Sam Patel",
            "issued_on": "2026-11-18",
            "maintenance_authorisation": "Sam Patel (TEST-PACKAGE-AUTH)",
            "scope_confirmed": "on",
            "performed_on": "2026-11-18",
            "cleared": "on",
            "panels": "All Removed Panels Refitted",
            "signed_evidence": "Signed fixture inspection after maintenance",
            "accountability": "Fixture issue accepted into quarantine custody",
        }
        page.get_by_role("link", name="Record Package Release").click()
        button = page.get_by_role("button", name="Record Package Release", exact=True)
        fill(button.locator("xpath=ancestor::form"), release_values)
        submit(page, button)
        expect(page.locator("main")).to_contain_text("Account for every open tool issue")
        page.goto(issue)
        page.get_by_role("link", name="Record Tool Return").click()
        save(
            page,
            "Record Tool Return",
            {
                "returned_by": "Sam Patel",
                "location": "Quarantine bench",
                "condition": "Unserviceable",
                "evidence": "Fictitious fresh damage observed",
            },
            "Quarantine bench",
        )
        page.goto(package)
        expect(page.locator("main")).to_contain_text(
            "Fictitious task-specific signed use reference"
        )
        page.get_by_role("link", name="Record Package Release").click()
        save(page, "Record Package Release", release_values, "Released")
        expect(review).to_contain_text("Signed fixture inspection after maintenance")
        expect(review).to_contain_text("Fixture issue accepted into quarantine custody")
        expect(page.locator("section[aria-labelledby=tool-accountability]")).to_contain_text(
            "Returned to Quarantine bench"
        )
        icons = page.locator('head link[rel="icon"]')
        expect(icons).to_have_count(2)
        schemes: tuple[Literal["light", "dark"], ...] = ("light", "dark")
        for scheme in schemes:
            page.emulate_media(color_scheme=scheme)
            url = icons.evaluate_all(
                "(links) => links.filter((link) => matchMedia(link.media).matches)"
                ".map((link) => link.href)"
            )
            assert len(url) == 1
            assert url[0].endswith(f"/favicon-{scheme}.svg")
            response = page.request.get(url[0])
            assert response.ok
            assert "image/svg+xml" in response.headers["content-type"]
        page.emulate_media(color_scheme=None)
        page.get_by_role("link", name="Release Certificate", exact=True).click()
        expect(page.get_by_role("heading", name="TEST-PACKAGE-CRS")).to_be_visible()


def test_synthetic_work_card_attestation_at_mobile_width(
    chromium: Browser, running_site: RunningSite, personas: dict[str, tuple[Account, ...]]
) -> None:
    accounts = personas["your-organisation"]
    with signed_in(chromium, running_site.address, accounts[0]) as page:
        page.goto("/staff/")
        name = "[Planning and Records Name]"
        page.get_by_role("link", name=name, exact=True).click()
        form = form_with(page, "staff_group")
        fill(form, {"staff_group": "Certifying Staff"})
        submit(page, form.get_by_role("button", name=f"Save the Record of {name}"))
        page.get_by_role("link", name="Record Maintenance Authorisation").click()
        save(
            page,
            "Save Authorisation",
            {
                "reference": "TEST-SYNTHETIC-AUTH",
                "scope": "Synthetic work-card completion: Piper PA-28 Series (Lycoming)",
                "valid_from": "2026-11-16",
            },
            "TEST-SYNTHETIC-AUTH",
        )

    with browser_page(chromium, running_site.address, width=390) as page:
        authenticator = sign_in(page, accounts[3])
        _record_critical_card_completion(page, "WP-SYNTHETIC-2026-TEST", name, structured=True)
        package_url = page.url

        def open_preview() -> None:
            page.get_by_text("Test Landing Light Card", exact=True).last.click()
            page.get_by_role("link", name="Review Synthetic Attestation").click()
            expect(
                page.get_by_role("heading", name="Synthetic Work Card Attestation")
            ).to_be_visible()
            expect(page.get_by_text("Pending", exact=True)).to_be_visible()
            expect(page.get_by_text("Person Attesting")).to_be_visible()
            expect(page.get_by_text("Verify test return (Critical)", exact=False)).to_be_visible()
            assert page.locator("html").evaluate("e => e.scrollWidth <= e.clientWidth")
            page.get_by_role("checkbox").check()

        open_preview()
        cookie = next(one for one in page.context.cookies() if one["name"] == "sessionid")
        running_site.advance_verification_age(cookie["value"])
        submit(page, page.get_by_role("button", name="Request Synthetic Attestation"))
        expect(page.get_by_text("Verify your identity to continue.")).to_be_visible()
        page.get_by_role("link", name="Cancel and Return to Work Packages").click()
        page.goto(package_url)
        open_preview()
        submit(page, page.get_by_role("button", name="Request Synthetic Attestation"))
        wait_for_next_code(authenticator.step)
        code, _ = totp(authenticator.key)
        page.get_by_label("Your Current Password").fill(accounts[3].new_password)
        page.get_by_label("Code From Your Authenticator Application").fill(code)
        submit(page, page.get_by_role("button", name="Confirm Synthetic Attestation"))
        expect(page.get_by_text("Pending Signature", exact=False)).to_be_visible()
        submit(page, page.get_by_role("button", name="Check Signature Status"))
        expect(page.get_by_text("Signed, Awaiting Archive", exact=False)).to_be_visible()
        with running_site.block_synthetic_archive_insert():
            submit(page, page.get_by_role("button", name="Archive Verified Evidence"))
            expect(page.get_by_role("alert")).to_contain_text("The archive write failed")
            expect(page.get_by_text("Signed, Awaiting Archive", exact=False)).to_be_visible()
            page.reload()
            expect(page.get_by_role("button", name="Retry Archive")).to_be_visible()
        submit(page, page.get_by_role("button", name="Retry Archive"))
        expect(page.get_by_text("Archive Confirmed", exact=False)).to_be_visible()
        page.get_by_role("link", name="Return to Work Package").click()
        expect(page.get_by_text("1 Outstanding", exact=False)).to_be_visible()
        page.reload()
        page.get_by_text("Test Landing Light Card", exact=True).last.click()
        expect(page.get_by_text("Archived. Evidence ID", exact=False)).to_be_visible()


def test_staffing_plan_records_part_145_shortfall_and_cover(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["second-organisation"][3]) as page:
        page.goto("/staffing/")
        page.get_by_role("link", name="Record Staffing Hours").click()
        values = {
            "approval": "Part-145, UK.145.[Number]",
            "month": "2026-12-01",
            "function": "Certifying Staff",
            "needed": "290",
            "employed": "192",
            "contracted": "0",
            "basis": "Required maintenance and time available before cover",
        }
        save(page, "Record Staffing Hours", values, "34%")
        open_row_action(page, "Certifying Staff", "Record a Shortfall Report")
        save(
            page,
            "Record a Shortfall Report",
            {"reported_on": "2026-11-16", "action": "Book extra qualified cover"},
            "Book extra qualified cover",
        )
        page.get_by_role("link", name="Record Staffing Hours").click()
        save(page, "Record Staffing Hours", {**values, "contracted": "88"}, "3%")
        page.get_by_role("link", name="Review the Plan", exact=True).click()
        save(
            page,
            "Review the Plan",
            {
                "approval": "Part-145, UK.145.[Number]",
                "reviewed_on": "2026-09-02",
                "outcome": "Reviewed for December",
            },
            "2 December 2026",
        )

    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/staffing/")
        page.get_by_role("link", name="Record an Absence").click()
        save(
            page,
            "Record an Absence",
            {
                "person": "Sam Patel",
                "kind": "Holiday",
                "starts_on": "2026-12-07",
                "ends_on": "2026-12-18",
            },
            "18 December 2026",
        )


def test_roster_records_fatigue_handover_and_publication(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/settings/planning/")
        page.get_by_role("link", name="Edit Planning Settings").click()
        save(page, "Save Planning Settings", {"load_margin_percent": "87"}, "87")
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/staffing/roster/")
        page.get_by_role("link", name="Add Shift").click()
        save(
            page,
            "Add Shift",
            {
                "approval": "Part-CAO, UK.CAO.[Number]",
                "person": "Sam Patel",
                "area": "Hangar",
                "shift_name": "Day Shift",
                "maintenance": "on",
                "starts_at": "2026-11-19T08:00",
                "ends_at": "2026-11-19T19:00",
                "break_minutes": "30",
                "other_minutes": "0",
                "mitigation": "Additional supervision",
            },
            "Long Shift",
        )
        page.goto("/staffing/capacity/")
        expect(page.locator("main")).to_contain_text("10.5")
        expect(page.locator("main")).to_contain_text("Due and Not Yet Planned")
        page.goto("/staffing/roster/")
        page.get_by_role("link", name="Publish Roster").click()
        save(page, "Publish Roster", {"note": "Duty hours reviewed"}, "Duty hours reviewed")
        page.get_by_role("link", name="Record Handover").click()
        save(
            page,
            "Record Handover",
            {
                "outgoing": "Sam Patel",
                "incoming": "[Browser Test Continuing Airworthiness Manager]",
                "handed_at": "2026-11-18T16:30",
                "stage": "Inspection outstanding",
                "parts": "Tools checked in",
            },
            "Awaiting Acknowledgement",
        )
        open_row_action(page, "Long Shift", "Withdraw Shift")
        save(page, "Withdraw Shift", {"reason": "Shift moved"}, "No Shifts Recorded")

    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/staffing/roster/")
        open_row_action(page, "Awaiting Acknowledgement", "Acknowledge")
        save(page, "Acknowledge Handover", {}, "Handovers")
        expect(page.get_by_text("Awaiting Acknowledgement", exact=True)).to_have_count(0)


def test_planning_policy_records_are_editable(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/settings/planning/")
        page.get_by_role("link", name="Record Bank Holiday").click()
        save(
            page,
            "Record Bank Holiday",
            {"on": "2026-12-25", "name": "Christmas Day"},
            "Christmas Day",
        )
        page.get_by_role("link", name="Record Shift Pattern").click()
        save(
            page,
            "Record Shift Pattern",
            {
                "name": "Day Shift",
                "area": "Hangar",
                "days": "Monday to Friday",
                "starts_at": "08:00",
                "ends_at": "16:30",
                "break_minutes": "30",
            },
            "Day Shift",
        )
        page.get_by_role("link", name="Record Staffing Minimum").click()
        save(
            page,
            "Record Staffing Minimum",
            {
                "approval": "Part-CAO, UK.CAO.[Number]",
                "function": "Certifying Staff",
                "minimum": "1",
                "normal": "2",
                "applies_on": "Hangar Working Days",
            },
            "Hangar Working Days",
        )
        page.goto("/staffing/capacity/?week=2026-12-21")
        expect(page.locator("main")).to_contain_text("40.0")


def test_supplier_register_and_evaluation_history(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/suppliers/")
        expect(
            page.get_by_role("link", name="[Propeller Organisation]", exact=True)
        ).to_be_visible()
        expect(page.get_by_role("link", name="[Oil Supplier]", exact=True)).to_be_visible()
        page.get_by_role("link", name="Evaluate a Supplier", exact=True).click()
        fields = {
            "name": "Test Browser Supplier",
            "approval": "Part-CAO",
            "supplies": "Standard Parts",
            "release_documents": "Certificate of Conformity",
            "evaluated_on": "2026-11-18",
            "next_evaluation_on": "2026-12-18",
            "status": "Approved",
            "evidence": "Initial Browser Evaluation",
        }
        save(page, "Record Evaluation", fields, "Test Browser Supplier")
        page.get_by_role("link", name="Record an Evaluation", exact=True).click()
        fields.pop("name")
        fields.update(status="Suspended", next_evaluation_on="", evidence="Follow-up Evaluation")
        save(page, "Record Evaluation", fields, "Test Browser Supplier")
        history = page.get_by_role("table")
        expect(history.get_by_text("Approved", exact=True)).to_be_visible()
        expect(history.get_by_text("Suspended", exact=True)).to_be_visible()
        page.goto("/suppliers/")
        row = page.get_by_role("row").filter(has_text="Test Browser Supplier")
        expect(row.get_by_text("Suspended", exact=True)).to_be_visible()


@pytest.mark.parametrize(
    ("organisation", "approval", "exposition_reference", "pre_audit_reference"),
    [
        ("your-organisation", "Part-CAO", "CAE B.7 Revision 4", ""),
        ("second-organisation", "Part-145", "MOE 2.1 Revision 4", "Pre-Audit 12"),
    ],
)
def test_subcontractor_controls_on_a_supplier(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
    organisation: str,
    approval: str,
    exposition_reference: str,
    pre_audit_reference: str,
) -> None:
    with signed_in(chromium, live_site, personas[organisation][1]) as page:
        page.goto("/suppliers/")
        page.get_by_role("link", name="Evaluate a Supplier", exact=True).click()
        save(
            page,
            "Record Evaluation",
            {
                "name": "Test Workshop",
                "approval": approval,
                "supplies": "Standard Parts",
                "release_documents": "Certificate of Conformity",
                "evaluated_on": "2026-11-18",
                "next_evaluation_on": "2026-12-18",
                "status": "Approved",
                "evidence": "Initial Browser Evaluation",
            },
            "Test Workshop",
        )
        assessment = page.get_by_role("link", name="Record Subcontractor Assessment", exact=True)
        assessment.click()
        fields = {
            "approval": approval,
            "assessed_on": "2026-11-18",
            "scope": "Test Steel Inspection",
            "exposition_reference": exposition_reference,
            "qualification_evidence": "Qualification Register Entry 7",
            "pre_audit_reference": pre_audit_reference,
            "controls": "Review Test Report",
            "outcome": "Controls Recorded",
        }
        save(page, "Record Assessment", fields, "Test Steel Inspection")
        assessment.click()
        fields.update(
            exposition_reference="",
            qualification_evidence="",
            pre_audit_reference="",
            controls="Qualification Withdrawn",
            outcome="Suspended",
        )
        save(page, "Record Assessment", fields, "Test Steel Inspection")
        page.reload()
        expect(
            page.get_by_role("heading", name="Maintenance Subcontracting Evidence")
        ).to_be_visible()
        assessments = page.locator("main tr:not(.detail)").filter(has_text="Test Steel Inspection")
        expect(assessments).to_have_count(2)
        expect(assessments.first.get_by_text("Suspended", exact=True)).to_be_visible()
        expect(reveal(assessments.first)).to_contain_text("Qualification Withdrawn")
        original = assessments.last
        expect(original.get_by_text("Controls Recorded", exact=True)).to_be_visible()
        evidence = reveal(original)
        expect(evidence).to_contain_text("Review Test Report")
        if pre_audit_reference:
            expect(evidence).to_contain_text(pre_audit_reference)
        expect(page.get_by_role("row").get_by_text("Approved", exact=True)).to_be_visible()
