"""Commercial settings and enquiry outcomes through their rendered forms."""

from playwright.sync_api import Browser

from tests.e2e.browser import save, signed_in
from tests.e2e.conftest import Account


def test_enquiry_reply_and_outcome(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/enquiries/record/")
        save(
            page,
            "Record Enquiry",
            {
                "name": "[Prospective Customer]",
                "asked_for": "Annual Check Estimate",
                "received_on": "2026-11-17",
                "source": "Referral",
            },
            "Annual Check Estimate",
        )
        save(page, "Record Reply", {"replied_on": "2026-11-18"}, "Answered")
        save(
            page, "Close Enquiry", {"outcome": "Withdrawn", "closed_on": "2026-11-18"}, "Withdrawn"
        )


def test_commercial_reply_setting(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/settings/commercial/change/")
        save(page, "Save Commercial Settings", {"reply_working_days": "3"}, "3 Working Days")
