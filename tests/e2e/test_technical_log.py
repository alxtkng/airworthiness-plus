"""The technical log system of an aircraft and the details of a flight (REQ-489 to REQ-494)."""

from playwright.sync_api import Browser

from tests.e2e.browser import choose_aircraft, definition, save, signed_in
from tests.e2e.conftest import Account


def test_technical_log_system_and_flight_details_are_recorded(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        choose_aircraft(page, "G-CDEF", "Technical Log")
        page.get_by_role("link", name="Record the Technical Log System", exact=True).click()
        save(
            page,
            "Record the Technical Log System",
            {
                "basis": "Commercial Training Organisation",
                "operator": "Test Flying School, Test Address",
                "reference": "Test Technical Log System",
                "approval_reference": "Test Approval",
                "approved_on": "2026-10-01",
                "amendment_procedure": "Exposition E.4",
                "support": "Test Out of Hours Contact",
                "effective_on": "2026-10-02",
            },
            "Test Out of Hours Contact",
        )
        page.get_by_role("link", name="Record the Current Aircraft Certificate", exact=True).click()
        save(
            page,
            "Record the Current Aircraft Certificate",
            {
                "release": "[Release Reference WP-2026-043] · 100-Hour Check · 4 November 2026",
                "source_reference": "Signed Test Log, Section 2",
            },
            "Signed Test Log, Section 2",
        )
        page.get_by_role("link", name="Record a Flight", exact=True).click()
        save(
            page,
            "Record a Flight",
            {
                "reference": "TEST-LOG-1",
                "flown_on": "2026-11-17",
                "departure": "EGKA",
                "arrival": "EGKB",
            },
            "TEST-LOG-1",
        )
        page.get_by_role("link", name="Record the Flight Details", exact=True).click()
        save(
            page,
            "Record the Flight Details",
            {
                "took_off_at": "09:10",
                "landed_at": "10:25",
                "flight_hours": "1.3",
                "landings": "1",
                "total_hours": "9999.3",
                "fuel": "Test Fuel",
                "oil": "Test Oil",
                "pre_flight_by": "Test Pilot",
                "commander": "Test Pilot",
                "nil_defects": "on",
                "source_reference": "Test Page 1",
            },
            "Test Page 1",
        )
        assert definition(page, "Running Total of Flying Hours") == "9999.3"
