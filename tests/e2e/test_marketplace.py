"""Prepare sample directory correspondence, then record its external reference."""

import re

from playwright.sync_api import Browser, expect

from tests.e2e.browser import save, signed_in
from tests.e2e.conftest import Account


def test_marketplace_correspondence_and_supplier_evaluation(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/marketplace/")
        page.get_by_role("link", name="[Sample Directory Workshop]", exact=True).click()
        listing = page.url
        page.get_by_role("link", name="Prepare an Enquiry").click()
        save(
            page,
            "Prepare Enquiry",
            {
                "subject": "Sample Annual Inspection",
                "message": "Please provide an estimate.",
                "aircraft": "G-EJKL",
            },
            "Please provide an estimate.",
        )
        expect(page.get_by_role("link", name="Open Email Draft")).to_have_attribute(
            "href", re.compile(r"^mailto:\?")
        )
        page.get_by_role("link", name="Record Sent Enquiry").click()
        save(
            page,
            "Record Sent Enquiry",
            {"sent_on": "2026-11-18", "reference": "[Sample Sent Message]"},
            "[Sample Sent Message]",
        )
        page.goto(listing)
        page.get_by_role("link", name="Add to Suppliers").click()
        expect(page.locator('[name="name"]')).to_have_value("[Sample Directory Workshop]")
        expect(page.locator('[name="evidence"]')).to_be_empty()
