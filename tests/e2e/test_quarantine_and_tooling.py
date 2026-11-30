"""Quarantine and Scrap, Alternative Tooling and Tooling Need Evaluations in the browser."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import definition, reveal, save, signed_in
from tests.e2e.conftest import Account


def test_quarantine_item_is_decided_and_done_by_the_named_person(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/stores/quarantine/")
        page.get_by_role("link", name="Name a Responsibility", exact=True).click()
        save(
            page,
            "Name the Person",
            {
                "person": "Sam Patel",
                "duty": "Decision on Unserviceable Components",
                "starts_on": "2026-01-01",
                "procedure": "Exposition C.3",
                "evidence": "Test Appointment",
            },
            "Quarantine and Scrap",
        )
        expect(page).to_have_url(live_site + "/stores/quarantine/")
        page.get_by_role("link", name="Quarantine an Item", exact=True).click()
        save(
            page,
            "Record the Item",
            {
                "item": "Test Magneto",
                "identity": "Part Number T-1",
                "reason": "No Information to Determine Status or Eligibility",
                "detail": "No Release Document",
                "source": "Found in Bay A at the Stock Check",
                "quarantined_on": "2026-11-09",
                "location": "[Secure Quarantine Store] (Quarantine)",
                "tag": "Unserviceable Tag",
            },
            "Test Magneto",
        )
        page.get_by_role("link", name="Record a Decision", exact=True).click()
        save(
            page,
            "Record the Decision",
            {
                "decision": "Maintain",
                "decided_on": "2026-11-10",
                "decided_by": "Sam Patel",
                "basis": "Inspection and CAA Form 1",
            },
            "Awaiting Despatch",
        )
        page.get_by_role("link", name="Record What Was Done", exact=True).click()
        save(
            page,
            "Record What Was Done",
            {
                "completed_on": "2026-11-11",
                "done": "Despatched for Inspection",
                "recipient": "[Engine Overhaul Organisation]",
                "evidence": "Test Despatch Note",
            },
            "Despatched for Maintenance",
        )
        assert definition(page, "Status") == "Despatched for Maintenance"
        expect(page.get_by_role("link", name="Record a Decision")).to_have_count(0)
        page.goto("/stores/quarantine/")
        appointment = page.get_by_role("row").filter(
            has_text="Decision on Unserviceable Components"
        )
        reveal(appointment.filter(has_text="Sam Patel")).get_by_role(
            "link", name="End This Responsibility"
        ).click()
        save(
            page,
            "Record the Last Day",
            {"ends_on": "2026-11-12", "reason": "Test Handover"},
            "Ended 12 November 2026",
        )


def test_alternative_tool_is_assessed_and_a_type_rating_evaluated(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/tools/alternatives/")
        page.get_by_role("link", name="Start an Assessment", exact=True).click()
        save(
            page,
            "Start an Assessment",
            {
                "approval": "Part-CAO",
                "named_tool": "Timing Indicator, [Part Number]",
                "data_reference": "Engine Maintenance Manual, [Reference]",
                "alternative": "Test Timing Indicator",
                "assessor": "Chris Moore",
                "started_on": "2026-11-01",
            },
            "In Progress, Technical Specification",
        )
        for done_on, extra in (
            ("2026-11-02", {}),
            ("2026-11-03", {}),
            ("2026-11-10", {"tool": "Jack Point Adapter 0301"}),
            ("2026-11-10", {}),
            ("2026-11-10", {}),
            ("2026-11-10", {}),
            ("2026-11-11", {}),
        ):
            page.get_by_role("link", name="Record a Step", exact=True).click()
            save(
                page,
                "Record a Step",
                {"done_on": done_on, "satisfactory": "Yes", "evidence": "Test Evidence", **extra},
                "Test Evidence",
            )
        page.get_by_role("link", name="Record the Decision", exact=True).click()
        save(
            page,
            "Record the Decision",
            {"outcome": "Released", "decided_on": "2026-11-11", "reason": "Equivalent"},
            "Released",
        )
        page.goto("/tools/needs/")
        page.get_by_role("link", name="Start an Evaluation", exact=True).click()
        save(
            page,
            "Start an Evaluation",
            {
                "type_rating": "Grob G115/120 Series (Lycoming)",
                "approval": "Part-CAO",
                "evaluated_on": "2026-11-12",
                "evaluator": "Chris Moore",
                "basis": "Test Scope",
            },
            "Grob G115/120 Series (Lycoming)",
        )
        page.get_by_role("link", name="Add a Task", exact=True).click()
        save(
            page,
            "Add a Task",
            {
                "task": "Test Jacking",
                "data_reference": "Aircraft Maintenance Manual, [Reference]",
                "named_tool": "Jack Point Adapter, [Part Number]",
                "control": "Inspection Before Use",
                "availability": "Held",
                "tool": "Jack Point Adapter 0301",
            },
            "Test Jacking",
        )
