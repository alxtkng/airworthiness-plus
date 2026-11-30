"""Audit, finding, corrective action and verification in two distinct sign-ins."""

from playwright.sync_api import Browser, Page, expect

from airworthiness_plus.accounts.roles import Role
from tests.e2e.browser import signed_in
from tests.e2e.conftest import Account


def submit_values(page: Page, button: str, values: dict[str, str]) -> None:
    form = page.locator("form").filter(has=page.get_by_role("button", name=button, exact=True))
    for name, value in values.items():
        control = form.locator(f"[name='{name}']")
        if control.evaluate("(element) => element.tagName") == "SELECT":
            control.select_option(label=value)
        else:
            control.fill(value)
    form.get_by_role("button", name=button, exact=True).click()


def test_audit_cycle_finding_and_corrective_action(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    accounts = {a.role: a for a in personas["your-organisation"]}
    with signed_in(chromium, live_site, accounts[Role.COMPLIANCE_MONITORING]) as quality:
        quality.goto("/compliance-monitoring/")
        submit_values(quality, "Record Cycle", {"starts_on": "2026-01-01", "ends_on": "2026-12-31"})
        submit_values(
            quality,
            "Plan Audit",
            {
                "area": "Controlled Parts Audit",
                "planned_on": "2026-11-18",
                "kind": "Planned",
                "auditor": "Lucy Grant",
                "responsible": "[Safety Manager]",
            },
        )
        quality.get_by_role("link", name="Controlled Parts Audit", exact=True).click()
        submit_values(
            quality,
            "Record Completed",
            {"completed_on": "2026-11-18", "report": "Checked the controlled parts record"},
        )
        owner = "[Browser Test Safety Manager]"
        submit_values(
            quality,
            "Raise Finding",
            {
                "title": "Parts Record Incomplete",
                "level": "Level 2",
                "raised_on": "2026-11-18",
                "due_on": "2026-12-18",
                "owner": owner,
            },
        )
        quality.get_by_role("link", name="Parts Record Incomplete", exact=False).click()
        finding = quality.url
        with signed_in(chromium, live_site, accounts[Role.SAFETY_MANAGER]) as safety:
            safety.goto(finding)
            submit_values(
                safety,
                "Record Response",
                {
                    "root_cause": "Missing check",
                    "correction": "Corrected the entry",
                    "corrective_action_plan": "Verify the form",
                },
            )
            submit_values(
                safety,
                "Add Action",
                {"text": "Check the Parts Form", "owner": owner, "due_on": "2026-12-18"},
            )
            safety.get_by_role("link", name="Check the Parts Form").click()
            action = safety.url
            submit_values(safety, "Record Done", {"on": "2026-11-19", "note": "Checked each field"})
        quality.goto(finding)
        submit_values(quality, "Accept Plan", {"on": "2026-11-18"})
        quality.goto(action)
        submit_values(quality, "Verify Action", {"on": "2026-11-20"})
        expect(quality.locator("main")).to_contain_text("Closed")
        quality.goto(finding)
        submit_values(quality, "Verify Finding", {"on": "2026-11-20"})
        expect(quality.locator("main")).to_contain_text("Closed")
