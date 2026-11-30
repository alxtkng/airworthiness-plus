"""Live journeys through the Training section."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, reveal, signed_in, submit
from tests.e2e.conftest import Account


def test_training_administrator_changes_cycle_records_completion_and_exemption(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/training/recurrent/")
        page.get_by_role("link", name="Change Human Factors Cycle").click()
        page.get_by_label("Renewed Every, Months").fill("18")
        submit(page, page.get_by_role("button", name="Save Cycle"))
        expect(page.get_by_text("Every 18 Months")).to_be_visible()
        page.get_by_role("link", name="Record Training", exact=True).click()
        fill(
            page.locator("main form"),
            {
                "person": "Chris Moore, Certifying Staff",
                "subject": "Human Factors",
                "stage": "Recurrent",
                "completed_on": "2026-11-18",
                "evidence_reference": "TEST-HF-18",
            },
        )
        submit(page, page.get_by_role("button", name="Record Training"))
        person = page.get_by_role("link", name="Chris Moore", exact=True)
        expect(person.locator("xpath=ancestor::tr")).to_contain_text("18 May 2028")
        person.click()
        expect(page.locator("main")).to_contain_text("TEST-HF-18")
        page.goto("/training/recurrent/")
        page.get_by_role("link", name="Record Not Required for Role").click()
        fill(
            page.locator("main form"),
            {
                "person": "Chris Moore, Certifying Staff",
                "subject": "Fuel Tank Safety",
                "reason": "Wooden Structure Test Scope",
            },
        )
        submit(page, page.get_by_role("button", name="Record Not Required"))
        exemption = (
            page.get_by_role("table", name="Not Required for Role")
            .get_by_role("row")
            .filter(has_text="Wooden Structure Test Scope")
        )
        submit(page, reveal(exemption).get_by_role("button", name="Required From Today"))
        expect(exemption).to_have_count(0)
        expect(person.locator("xpath=ancestor::tr")).to_contain_text("14 August 2027")


def test_planner_books_training_for_two_people(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/training/recurrent/")
        page.get_by_role("link", name="Book Training", exact=True).click()
        page.get_by_label("People", exact=True).select_option(
            label=["Chris Moore, Certifying Staff", "Sam Patel, Certifying Staff"]
        )
        page.get_by_label("Human Factors", exact=True).check()
        page.get_by_label("Continuation Training", exact=True).check()
        page.get_by_label("Date", exact=True).fill("2026-12-18")
        page.get_by_label("Delivered By").fill("Test Training Provider")
        submit(page, page.get_by_role("button", name="Book Training"))
        page.reload()
        booking = page.get_by_role("row").filter(has_text="Test Training Provider")
        for value in (
            "18 December 2026",
            "Human Factors and Continuation Training",
            "Chris Moore",
            "Sam Patel",
        ):
            expect(booking).to_contain_text(value)
