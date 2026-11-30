"""Audit, finding, corrective action and verification in two distinct sign-ins."""

from datetime import UTC, datetime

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


def test_hazard_assessment_verification_and_review(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    account = next(a for a in personas["your-organisation"] if a.role == Role.SAFETY_MANAGER)
    with signed_in(chromium, live_site, account) as page:
        page.goto("/hazard-log/add/")
        submit_values(
            page,
            "Record Hazard",
            {
                "title": "Mismatch in Inspection Record",
                "source": "Internal Report",
                "raised_on": "2026-11-18",
                "existing_controls": "Independent check",
                "severity_now": "Major 3",
                "likelihood_now": "Occasional 4",
                "further_mitigation": "Add a second check",
                "severity_after": "Major 3",
                "likelihood_after": "Improbable 2",
                "owner": "Lucy Grant",
                "due_on": "2026-12-18",
                "assessed_by": "Lucy Grant",
                "next_review_on": "2026-12-18",
            },
        )
        expect(page.locator("main")).to_contain_text("12 Unacceptable")
        submit_values(
            page, "Record Second Assessment", {"by": "[Safety Manager]", "on": "2026-11-19"}
        )
        submit_values(
            page, "Record Endorsement", {"by": "[Accountable Manager]", "on": "2026-11-20"}
        )
        submit_values(
            page, "Record Review", {"reviewed_on": "2026-11-21", "next_review_on": "2026-12-21"}
        )
        submit_values(
            page,
            "Add Action",
            {"text": "Amend Inspection Form", "owner": "Lucy Grant", "due_on": "2026-12-18"},
        )
        expect(page.get_by_role("link", name="Amend Inspection Form")).to_be_visible()


def test_external_occurrence_and_its_follow_up(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    actor = next(a for a in personas["your-organisation"] if a.role == Role.SAFETY_MANAGER)
    with signed_in(chromium, live_site, actor) as page:
        page.goto("/occurrence-reports/")
        expect(page.get_by_role("link", name="OR-2026-002")).to_be_visible()
        page.get_by_role("link", name="Record an Occurrence").click()
        submit_values(
            page,
            "Record Occurrence",
            {
                "description": "Fuel Sample Discoloured",
                "identified_at": "2026-11-18T11:00",
                "identified_by": "Lucy Grant",
            },
        )
        submit_values(
            page,
            "Record Sending",
            {
                "recipient": "Civil Aviation Authority",
                "sent_at": "2026-11-18T14:00",
                "reference": "Sample Receipt",
            },
        )
        submit_values(
            page,
            "Record Follow-Up",
            {"followed_on": "2026-11-20", "preventive_action": "Replaced Fuel Sample Cup"},
        )
        expect(page.locator("main")).to_contain_text("Closed")
        expect(page.locator("main")).to_contain_text("Replaced Fuel Sample Cup")


def test_confidential_safety_report_assessment_and_feedback(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    accounts = {a.role: a for a in personas["your-organisation"]}
    day = datetime.now(UTC).date().isoformat()
    with signed_in(chromium, live_site, accounts[Role.PLANNING_AND_RECORDS]) as reporter:
        reporter.goto("/safety-reports/report/")
        expect(reporter.locator("main")).to_contain_text("SR-2026-014")
        submit_values(
            reporter,
            "Submit Safety Report",
            {
                "event_at": "2026-11-18T12:00",
                "location": "Inspection Bay",
                "kind": "Concern",
                "description": "Synthetic private torque detail",
                "likelihood": "Probable",
                "outcome": "Serious Incident",
                "section": "Records",
            },
        )
        address = reporter.url
        expect(reporter.locator("main")).to_contain_text("Synthetic private torque detail")
        with signed_in(chromium, live_site, accounts[Role.READ_ONLY]) as reader:
            reader.goto(address)
            expect(reader.locator("main")).not_to_contain_text("Synthetic private torque detail")
        with signed_in(chromium, live_site, accounts[Role.SAFETY_MANAGER]) as manager:
            manager.goto(address)
            submit_values(
                manager,
                "Record Assessment",
                {
                    "assessed_on": day,
                    "title": "Check Work Card",
                    "summary": "The value differed",
                    "assessment": "Open a hazard review",
                },
            )
            submit_values(
                manager,
                "Record Feedback",
                {"feedback_on": day, "feedback": "A checked card is available"},
            )
        reporter.reload()
        expect(reporter.locator("main")).to_contain_text("A checked card is available")
