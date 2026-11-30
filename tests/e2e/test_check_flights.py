"""A maintenance check flight planned on a release and its result (REQ-484 to REQ-488)."""

from playwright.sync_api import Browser

from tests.e2e.browser import definition, save, signed_in
from tests.e2e.conftest import Account


def test_maintenance_check_flight_is_planned_and_its_result_recorded(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/check-flights/")
        page.get_by_role("link", name="Plan a Maintenance Check Flight", exact=True).click()
        save(
            page,
            "Plan a Maintenance Check Flight",
            {
                "aircraft": "G-CDEF",
                "scenario": "Chosen After Maintenance Properly Carried Out",
                "reason": "Test Check After Spinner Replacement",
                "data_reference": "Test Reference",
                "limitations": "Day Only",
                "after_flight": "None",
                "release": "[Release Reference WP-2026-043]",
                "planned_on": "2026-11-16",
            },
            "Test Check After Spinner Replacement",
        )
        page.get_by_role("link", name="Record the Result", exact=True).click()
        save(
            page,
            "Record the Result",
            {"flown_on": "2026-11-16", "outcome": "Satisfactory", "findings": "Test Smooth"},
            "Test Smooth",
        )
        assert definition(page, "Status") == "Satisfactory"
