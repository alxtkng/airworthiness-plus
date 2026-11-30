"""Quote decisions create the work order or retain the customer's decline."""

from playwright.sync_api import Browser

from tests.e2e.browser import save, signed_in
from tests.e2e.conftest import Account


def test_quote_acceptance_and_decline(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        for button, date_field, status in (
            ("Record Acceptance", "accepted_on", "Work Order"),
            ("Record Declined", "declined_on", "Declined"),
        ):
            page.goto("/quotes/write/")
            save(
                page,
                "Record Quote",
                {
                    "aircraft": "G-FMNO",
                    "work": "Inspection Estimate",
                    "sent_on": "2026-11-17",
                    "line_1_description": "Inspection Labour",
                    "line_1_amount": "18.50",
                },
                "£18.50",
            )
            save(page, button, {date_field: "2026-11-18"}, status)
