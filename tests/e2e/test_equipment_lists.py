"""A minimum equipment list, notified, with an item (REQ-479 to REQ-483)."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import save, signed_in
from tests.e2e.conftest import Account


def test_minimum_equipment_list_is_recorded_notified_and_used(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/defects/equipment-lists/")
        page.get_by_role("link", name="Record a Minimum Equipment List", exact=True).click()
        save(
            page,
            "Record a Minimum Equipment List",
            {
                "aircraft": "G-ABCD",
                "reference": "TEST-MEL",
                "revision": "1",
                "master_list": "Test Master List, Revision 1",
                "effective_on": "2026-11-01",
            },
            "TEST-MEL",
        )
        page.get_by_role("link", name="Add an Item", exact=True).click()
        save(
            page,
            "Add an Item",
            {
                "chapter": "33",
                "number": "7",
                "title": "Test Taxi Light",
                "installed": "1",
                "required": "0",
                "interval": "Category C",
                "interval_days": "10",
            },
            "Test Taxi Light",
        )
        page.get_by_role("link", name="Record the Notice", exact=True).click()
        save(
            page,
            "Record the Notice",
            {"notified_on": "2026-11-02", "evidence": "Test Email"},
            "2 November 2026",
        )
        page.get_by_role("link", name="Link a Deferral", exact=True).click()
        expect(page.get_by_role("heading", name="Link a Deferral")).to_be_visible()
