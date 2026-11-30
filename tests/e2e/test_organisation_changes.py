"""Track a sample organisation change from implementation to notification."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, form_with, signed_in, submit
from tests.e2e.conftest import Account


def test_administrator_records_a_change_and_its_notification(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    title = "Revision to the sample training procedure"
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/organisation/changes/")
        form = form_with(page, "title")
        fill(
            form,
            {
                "title": title,
                "category": "Change Covered by the Approved Exposition Procedure",
                "basis": "Approved sample exposition procedure",
                "made_on": "2026-11-09",
            },
        )
        submit(page, form.get_by_role("button", name="Record a Change", exact=True))
        row = page.get_by_role("row").filter(has=page.get_by_role("rowheader", name=title))
        expect(row).to_contain_text("24 November 2026")
        row.get_by_text(f"Evidence for {title}", exact=True).click()
        evidence = row.locator("form")
        fill(
            evidence,
            {"notified_on": "2026-11-12", "notification_reference": "Sample submission 12"},
        )
        submit(page, evidence.get_by_role("button", name="Record Evidence"))
        expect(row).to_contain_text("Submitted 12 November 2026")
