"""Invoice, receipt and correction controls for a sample customer."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import save, signed_in
from tests.e2e.conftest import Account


def test_record_and_correct_an_invoice(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/invoices/")
        page.get_by_role("link", name="Raise an Invoice").click()
        save(
            page,
            "Raise Invoice",
            {
                "kind": "Other Work",
                "customer": "[Owner Name G-FMNO]",
                "work": "Records Copy",
                "raised_on": "2026-11-17",
                "line_1_description": "Records Copy",
                "line_1_amount": "15.00",
            },
            "£18.00",
        )
        page.get_by_role("link", name="Record Payment").click()
        save(
            page,
            "Record Payment",
            {"received_on": "2026-11-18", "amount": "10.00", "method": "Bank Transfer"},
            "£8.00",
        )
        page.get_by_role("link", name="Withdraw Payment of £10.00").click()
        save(
            page,
            "Withdraw Payment",
            {"on": "2026-11-18", "reason": "Duplicate receipt"},
            "Duplicate receipt",
        )
        page.get_by_role("link", name="Make Invoice Void").click()
        save(
            page,
            "Make Invoice Void",
            {"on": "2026-11-18", "reason": "Duplicate invoice"},
            "Duplicate invoice",
        )
        expect(page.get_by_role("link", name="Record Payment")).to_have_count(0)
