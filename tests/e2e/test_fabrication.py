"""A fabricated part, from the listed scope to its inspection (REQ-475 to REQ-478)."""

from playwright.sync_api import Browser

from tests.e2e.browser import definition, save, signed_in
from tests.e2e.conftest import Account


def test_fabricated_part_is_listed_made_and_inspected(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/stores/fabricated/")
        page.get_by_role("link", name="List a Kind of Part", exact=True).click()
        save(
            page,
            "List a Kind of Part",
            {
                "approval": "Part-CAO",
                "kind": "Test Shims",
                "exposition_reference": "Test Exposition C.8",
                "listed_on": "2026-11-01",
            },
            "Test Shims",
        )
        page.get_by_role("link", name="Record a Fabricated Part", exact=True).click()
        save(
            page,
            "Record a Fabricated Part",
            {
                "scope": "Test Shims, Test Exposition C.8",
                "part_number": "TEST-SHIM-1",
                "description": "Test Shim",
                "quantity": "4",
                "data_reference": "Test Repair Manual, Revision 1",
                "data_source": "Type Certificate Holder",
                "material": "Test Sheet, Batch 1",
                "processes": "Cutting and Dimensional Inspection",
                "processes_held": "on",
                "marking": "TEST-SHIM-1 UK.CAO.[Number]",
                "fabricated_on": "2026-11-16",
                "fabricated_by": "Sam Patel",
                "record_reference": "Test Fabrication Record",
            },
            "Awaiting Inspection",
        )
        page.get_by_role("link", name="Inspect the Part", exact=True).click()
        save(
            page,
            "Inspect the Part",
            {
                "inspected_on": "2026-11-17",
                "inspector": "Chris Moore",
                "outcome": "Conforms to the Approved Data",
                "statement": "Test Statement",
            },
            "Test Statement",
        )
        assert definition(page, "Status") == "Fit for Use Within the Organisation"
