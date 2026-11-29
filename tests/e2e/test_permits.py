"""Flight conditions, conformity and a permit to fly in the browser (REQ-468 to REQ-474)."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import definition, save, signed_in
from tests.e2e.conftest import Account


def test_permit_to_fly_is_issued_on_attested_conformity(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/permits/")
        page.get_by_role("link", name="Record Flight Conditions", exact=True).click()
        save(
            page,
            "Record Flight Conditions",
            {
                "aircraft": "G-DGHI",
                "purpose": "Flying to a Location for Maintenance, Review or Storage",
                "approved_by": "Civil Aviation Authority",
                "approval_reference": "TEST-18B-01",
                "approved_on": "2026-11-16",
                "configuration": "Trim Fixed Neutral",
                "restrictions": "Day, Visual Conditions, Flight Crew Only",
                "substantiation": "Test Substantiation",
                "configuration_control": "Placard and Logbook Entry",
            },
            "TEST-18B-01",
        )
        expect(page.get_by_role("link", name="Attest Conformity")).to_have_count(0)
    with signed_in(chromium, live_site, personas["your-organisation"][2]) as page:
        page.goto("/permits/")
        page.get_by_role("link", name="TEST-18B-01", exact=True).click()
        page.get_by_role("link", name="Attest Conformity", exact=True).click()
        save(
            page,
            "Attest Conformity",
            {
                "attested_on": "2026-11-18",
                "attested_by": "Lucy Grant",
                "inspection": "Test Inspection",
                "compliance": "Test Compliance",
                "briefing": "Test Briefing",
            },
            "Test Inspection",
        )
        page.get_by_role("link", name="Issue the Permit", exact=True).click()
        save(
            page,
            "Issue the Permit to Fly",
            {"issued_on": "2026-11-18", "valid_to": "2026-11-30", "issued_by": "Lucy Grant"},
            "CAA Form 20b",
        )
        assert definition(page, "Aircraft Registration") == "G-DGHI"
        page.get_by_role("link", name="Record What Followed", exact=True).click()
        save(
            page,
            "Record What Followed",
            {
                "kind": "Copy Sent to the Civil Aviation Authority",
                "on": "2026-11-18",
                "detail": "Test Email",
            },
            "Test Email",
        )
        expect(page.locator("main")).to_contain_text("Sent 18 November 2026")
