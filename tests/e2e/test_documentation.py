"""Live journeys for the Documentation boards."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, reveal, save, signed_in, submit
from tests.e2e.conftest import Account


def test_controlled_document_and_revision_routes(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/documents/")
        page.get_by_role("link", name="Add a Document").click()
        save(
            page,
            "Add Document",
            {
                "title": "Sample Procedures",
                "kind": "Manual",
                "owner": "[Maintenance Manager]",
                "revision": "Issue 1",
                "effective_on": "2026-11-10",
                "route": "Internal",
                "next_review_on": "2027-11-10",
            },
            "Sample Procedures",
        )
        save(page, "Change Document", {"next_review_on": "2027-10-20"}, "20 October 2027")

        page.goto("/documents/")
        page.get_by_role("link", name="Combined Airworthiness Exposition", exact=True).click()
        save(page, "Put in Review", {}, "Revision 8, In Review")
        save(page, "Return to Draft", {}, "Revision 8, Draft")
        save(page, "Put in Review", {}, "Revision 8, In Review")
        save(
            page,
            "Issue Revision",
            {"issued_on": "2026-11-17", "next_review_on": "2027-11-17"},
            "Issued 17 November 2026",
        )
        save(page, "Record Amendment Sent", {"submitted_on": "2026-11-18"}, "18 November 2026")
        form = page.get_by_role("button", name="Start Revision").locator("xpath=ancestor::form")
        fill(form, {"label": "Revision 9", "started_on": "2026-11-18", "route": "Prior Approval"})
        form.locator('input[value="A.1"]').check()
        submit(page, form.get_by_role("button", name="Start Revision"))
        save(page, "Record Approval", {"approved_on": "2026-11-18"}, "18 November 2026")
        save(page, "Withdraw Revision", {"withdrawn_on": "2026-11-18"}, "Withdrawn")
        page.goto("/revisions/")
        expect(page.locator("main")).to_contain_text("Revision 9")
        page.goto("/documents/exposition/")
        expect(page.locator("main")).to_contain_text("Statement by the Accountable Manager")


def test_notice_assignment_and_personal_acknowledgement(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/notices/")
        page.get_by_role("link", name="Issue a Notice").click()
        save(
            page,
            "Issue Notice",
            {
                "kind": "Quality Notice",
                "subject": "Sample reading journey",
                "body": "Read the revised form.",
                "issued_on": "2026-11-18",
            },
            "Read the revised form.",
        )
        page.get_by_role("link", name="Required Reading", exact=True).last.click()
        page.get_by_role("link", name="Assign Reading", exact=True).click()
        form = page.locator("main form")
        option = form.locator('[name="notice"] option').filter(has_text="Sample reading journey")
        form.locator('[name="notice"]').select_option(label=option.inner_text())
        fill(form, {"audience": "All Staff", "due_on": "2026-11-25"})
        submit(page, form.get_by_role("button", name="Assign Reading"))
        row = page.locator("main tbody tr:not(.detail)").filter(has_text="Sample reading journey")
        submit(page, reveal(row).get_by_role("button", name="Acknowledge"))
        page.reload()
        expect(row).to_contain_text("1 of ")
        expect(reveal(row).get_by_role("button", name="Acknowledge")).to_have_count(0)


def test_customer_holding_and_query_correspondence(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/maintenance-data/")
        page.get_by_role(
            "link", name="[Supplementary Type Certificate Instructions]", exact=True
        ).first.click()
        control = page.get_by_role("button", name="Record Holding Basis")
        form = control.locator("xpath=ancestor::form")
        fill(form, {"aircraft": "G-BXYZ", "held_until": "End of Work"})
        submit(page, control)
        page.goto("/maintenance-data/")
        expect(page.locator("main")).to_contain_text("End of Work")
        page.get_by_role("link", name="Grob G 115 Maintenance Manual", exact=True).first.click()
        page.get_by_role("link", name="Record a Data Query").click()
        save(
            page,
            "Record Query",
            {
                "safety_reference": "SR-2026-042",
                "subject": "Sample query about an instruction",
                "raised_on": "2026-11-17",
            },
            "To Assess",
        )
        save(
            page,
            "Record Correspondence",
            {
                "kind": "Author Notified",
                "dated": "2026-11-18",
                "evidence": "Sample letter to author",
            },
            "Sample letter to author",
        )
        save(
            page,
            "Record Correspondence",
            {
                "kind": "Clarified by Author",
                "dated": "2026-11-18",
                "evidence": "Sample written reply",
            },
            "Sample written reply",
        )
        expect(page.get_by_role("button", name="Record Correspondence")).to_have_count(0)
