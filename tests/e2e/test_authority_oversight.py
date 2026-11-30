"""Record a Level 1 authority finding from the audit board."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, form_with, signed_in, submit
from tests.e2e.conftest import Account


def test_record_authority_audit_finding_and_response(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    title = "Sample Additional Authority Visit"
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/organisation/oversight/")
        form = form_with(page, "planned_month")
        fill(form, {"title": title, "planned_month": "2026-11"})
        submit(page, form.get_by_role("button", name="Record an Audit"))
        evidence = page.locator("details").filter(
            has=page.get_by_text("Audit Evidence for " + title, exact=True)
        )
        evidence.locator("summary").click()
        fill(
            evidence.locator("form"),
            {"audited_on": "2026-11-10", "report_reference": "[Sample Authority Report]"},
        )
        submit(page, evidence.get_by_role("button", name="Record Audit Evidence"))
        finding = page.locator("details").filter(
            has=page.get_by_text("Record a Finding for " + title, exact=True)
        )
        finding.locator("summary").click()
        form = finding.locator("form")
        fill(
            form,
            {
                "reference": "BROWSER-F1",
                "title": "Sample Authority Finding",
                "level": "Level 1",
                "raised_on": "2026-11-11",
            },
        )
        form.locator('[name="owner"]').select_option(index=1)
        submit(page, finding.get_by_role("button", name="Record Authority Finding"))
        expect(page.locator("main")).to_contain_text("Immediate Authority Action")
        response = page.locator("details").filter(
            has=page.get_by_text("Respond to BROWSER-F1", exact=True)
        )
        response.locator("summary").click()
        fill(
            response.locator("form"),
            {
                "root_cause": "Sample contributing factor",
                "correction": "Sample correction",
                "corrective_action_plan": "Sample plan",
            },
        )
        submit(page, response.get_by_role("button", name="Record Finding Response"))
        expect(page.locator("main")).to_contain_text("Sample contributing factor")
