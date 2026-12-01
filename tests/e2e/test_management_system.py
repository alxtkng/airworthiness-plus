"""Management System browser journeys: Hazard Log and Compliance Monitoring."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, form_with, save, signed_in, submit
from tests.e2e.conftest import Account


def test_hazard_log_assessment_and_closure(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    """REQ-426 to REQ-429: Add a hazard, record second assessment, and close it."""
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/management-system/hazards/")
        page.get_by_role("link", name="Add a Hazard", exact=True).click()
        save(
            page,
            "Save Hazard",
            {
                "reference": "HAZ-E2E-01",
                "title": "Unsecured ground power cable",
                "source": "Ramp Safety Report",
                "raised_on": "2026-11-18",
                "existing_mitigation": "Warning cones around cable",
                "current_severity": "4 — Hazardous",
                "current_likelihood": "3 — Remote",
                "further_mitigation": "Fit high-visibility cable ramp",
                "revised_severity": "2 — Minor",
                "revised_likelihood": "2 — Improbable",
                "owner": "Lucy Manager",
                "action_due_on": "2026-12-01",
                "next_review_on": "2027-02-18",
            },
            "HAZ-E2E-01",
        )
        form = form_with(page, "second_assessor")
        fill(
            form,
            {
                "second_assessor": "Alex Review",
                "further_mitigation": "Cable ramp fitted and inspected",
                "revised_severity": "1 — Negligible",
                "revised_likelihood": "1 — Extremely Improbable",
                "endorsed_by": "Lucy Manager",
                "endorsed_on": "2026-11-18",
            },
        )
        submit(page, form.get_by_role("button", name="Save Assessment", exact=True))
        expect(page.get_by_text("Alex Review")).to_be_visible()

        page.get_by_role("link", name="Close Hazard", exact=True).click()
        close_form = form_with(page, "closed_on")
        fill(close_form, {"closed_on": "2026-11-18"})
        submit(page, close_form.get_by_role("button", name="Close Hazard", exact=True))
        expect(page.get_by_role("definition").filter(has_text="Closed")).to_be_visible()


def test_compliance_audit_and_finding_lifecycle(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    """REQ-420 to REQ-425: Plan and complete an audit; raise, update, and verify a finding."""
    with signed_in(chromium, live_site, personas["your-organisation"][1]) as page:
        page.goto("/management-system/compliance-monitoring/")
        page.get_by_role("link", name="Plan an Audit", exact=True).click()
        save(
            page,
            "Save Audit",
            {
                "area": "Tool Calibration Records",
                "audit_type": "Planned",
                "planned_on": "2026-11-18",
                "auditor": "Lucy Manager",
            },
            "Tool Calibration Records",
        )
        page.get_by_role("link", name="Record Completion", exact=True).first.click()
        complete_form = form_with(page, "completed_on")
        fill(complete_form, {"completed_on": "2026-11-18"})
        submit(page, complete_form.get_by_role("button", name="Record Completion", exact=True))

        page.get_by_role("link", name="Raise a Finding", exact=True).click()
        save(
            page,
            "Raise Finding",
            {
                "reference": "FND-E2E-01",
                "title": "Torque wrench certificate missing date",
                "level": "Level 2",
                "raised_on": "2026-11-18",
                "owner": "Lucy Manager",
                "due_on": "2026-12-18",
                "immediate_action": "Quarantine tool pending check",
            },
            "FND-E2E-01",
        )
        update_form = form_with(page, "root_cause")
        fill(
            update_form,
            {
                "root_cause": "Goods-in checklist missed certificate date",
                "corrective_action_plan": "Update goods-in sign-off sheet",
                "plan_accepted_on": "2026-11-18",
                "action_submitted_on": "2026-11-18",
            },
        )
        submit(page, update_form.get_by_role("button", name="Save Response", exact=True))
        expect(page.get_by_text("Awaiting Verification")).to_be_visible()

        page.get_by_role("link", name="Verify and Close Finding", exact=True).click()
        verify_form = form_with(page, "verified_on")
        fill(
            verify_form,
            {
                "verified_on": "2026-11-18",
                "verified_by": "Alex Auditor",
                "verification_notes": "Updated checklist sampled and verified.",
            },
        )
        submit(page, verify_form.get_by_role("button", name="Verify and Close", exact=True))
        expect(page.get_by_role("definition").filter(has_text="Closed")).to_be_visible()
