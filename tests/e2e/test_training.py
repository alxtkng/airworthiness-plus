"""Live journeys through the Training section."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, reveal, signed_in, submit
from tests.e2e.conftest import Account


def test_training_administrator_changes_cycle_records_completion_and_exemption(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/training/recurrent/")
        page.get_by_role("link", name="Change Human Factors Cycle").click()
        page.get_by_label("Renewed Every, Months").fill("18")
        submit(page, page.get_by_role("button", name="Save Cycle"))
        expect(page.get_by_text("Every 18 Months")).to_be_visible()
        page.get_by_role("link", name="Record Training", exact=True).click()
        fill(
            page.locator("main form"),
            {
                "person": "Chris Moore, Certifying Staff",
                "subject": "Human Factors",
                "stage": "Recurrent",
                "completed_on": "2026-11-18",
                "evidence_reference": "TEST-HF-18",
            },
        )
        submit(page, page.get_by_role("button", name="Record Training"))
        person = page.get_by_role("link", name="Chris Moore", exact=True)
        expect(person.locator("xpath=ancestor::tr")).to_contain_text("18 May 2028")
        person.click()
        expect(page.locator("main")).to_contain_text("TEST-HF-18")
        page.goto("/training/recurrent/")
        page.get_by_role("link", name="Record Not Required for Role").click()
        fill(
            page.locator("main form"),
            {
                "person": "Chris Moore, Certifying Staff",
                "subject": "Fuel Tank Safety",
                "reason": "Wooden Structure Test Scope",
            },
        )
        submit(page, page.get_by_role("button", name="Record Not Required"))
        exemption = (
            page.get_by_role("table", name="Not Required for Role")
            .get_by_role("row")
            .filter(has_text="Wooden Structure Test Scope")
        )
        submit(page, reveal(exemption).get_by_role("button", name="Required From Today"))
        expect(exemption).to_have_count(0)
        expect(person.locator("xpath=ancestor::tr")).to_contain_text("14 August 2027")


def test_planner_books_training_for_two_people(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/training/recurrent/")
        page.get_by_role("link", name="Book Training", exact=True).click()
        page.get_by_label("People", exact=True).select_option(
            label=["Chris Moore, Certifying Staff", "Sam Patel, Certifying Staff"]
        )
        page.get_by_label("Human Factors", exact=True).check()
        page.get_by_label("Continuation Training", exact=True).check()
        page.get_by_label("Date", exact=True).fill("2026-12-18")
        page.get_by_label("Delivered By").fill("Test Training Provider")
        submit(page, page.get_by_role("button", name="Book Training"))
        page.reload()
        booking = page.get_by_role("row").filter(has_text="Test Training Provider")
        for value in (
            "18 December 2026",
            "Human Factors and Continuation Training",
            "Chris Moore",
            "Sam Patel",
        ):
            expect(booking).to_contain_text(value)


def test_assessor_and_candidate_complete_a_competency_assessment(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    accounts = personas["your-organisation"]
    with signed_in(chromium, live_site, accounts[0]) as admin:
        admin.goto("/training/competency/")
        admin.get_by_role("link", name="Change Assessment Standard").click()
        admin.get_by_label("Organisation Minimum").fill("6")
        submit(admin, admin.get_by_role("button", name="Save Standard"))
        expect(admin.locator("main")).to_contain_text("Organisation Minimum 6")
    with signed_in(chromium, live_site, accounts[1]) as page:
        page.goto("/training/competency/")
        page.get_by_role("link", name="Start an Assessment").click()
        for field, name in (
            ("Candidate", "[Planning and Records Name]"),
            ("Assessor", "[Browser Test Continuing Airworthiness Manager]"),
        ):
            select = page.get_by_label(field, exact=True)
            value = select.locator("option").filter(has_text=name).get_attribute("value")
            assert value
            select.select_option(value)
        page.get_by_label("Position or Scope").fill("Planning Forecasts")
        page.get_by_label("Assessment Date").fill("2026-11-18")
        submit(page, page.get_by_role("button", name="Book Assessment"))
        detail_url = page.url
        expect(page.locator("main")).to_contain_text("Planning Forecasts")
        page.get_by_role("link", name="Record Pre-Interview Checks").click()
        for check in page.locator("main select").all():
            check.select_option(label="Yes")
        submit(page, page.get_by_role("button", name="Save Checks"))
        # Use the question links exposed by the form; a reload must keep all forty-eight answers.
        links = page.locator("details a").evaluate_all("(links) => links.map(link => link.href)")
        assert len(links) == 48
        for i, url in enumerate(links):
            page.goto(url)
            page.get_by_label("Rating", exact=True).select_option(
                "4" if i == 0 else "Outside Scope"
            )
            if i == 0:
                page.get_by_label("Feedback").fill("Needs Mentoring")
            submit(page, page.get_by_role("button", name="Save Answer"))
        page.get_by_role("link", name="Record Observation").click()
        fill(
            page.locator("main form"),
            {
                "observed_on": "2026-11-18",
                "activity": "Prepared a Forecast",
                "rating": "8",
                "development": "Check Scope",
            },
        )
        submit(page, page.get_by_role("button", name="Save Observation"))
        page.get_by_role("link", name="Add Support Measure").click()
        fill(
            page.locator("main form"),
            {
                "kind": "Mentoring",
                "need": "Verify Forecasts",
                "due_on": "2027-01-18",
                "progress": "First Session Booked",
            },
        )
        submit(page, page.get_by_role("button", name="Record Support"))
        page.get_by_role("link", name="Update Progress").click()
        page.get_by_label("Progress", exact=True).fill("Two Mentored Forecasts")
        submit(page, page.get_by_role("button", name="Save Progress"))
        page.get_by_role("link", name="Sign as Assessor").click()
        fill(
            page.locator("main form"),
            {"result": "Competent", "effect": "Full", "statement": "Observed the Forecast"},
        )
        submit(page, page.get_by_role("button", name="Sign as Assessor"))
        expect(page.locator("main")).to_contain_text("Scores Below the Minimum Require Support")
        fill(
            page.locator("main form"),
            {
                "result": "Support Measures Before Authorisation",
                "effect": "Work Under Supervision",
                "reassess_on": "2027-01-18",
            },
        )
        submit(page, page.get_by_role("button", name="Sign as Assessor"))
        expect(page.locator("main")).to_contain_text("Assessor Signed 18 November 2026")
        page.get_by_role("link", name="Competency Assessments", exact=True).last.click()
        page.get_by_role("link", name="Record Change in Ability").click()
        select = page.get_by_label("Person", exact=True)
        value = (
            select.locator("option")
            .filter(has_text="[Planning and Records Name]")
            .get_attribute("value")
        )
        assert value
        select.select_option(value)
        fill(
            page.locator("main form"),
            {
                "reported_on": "2026-11-18",
                "change": "Adjusted Duties",
                "next_step": "Discuss at Reassessment",
            },
        )
        submit(page, page.get_by_role("button", name="Record Change"))
        expect(page.locator("main")).to_contain_text("Discuss at Reassessment")
    with signed_in(chromium, live_site, accounts[3]) as planner:
        planner.goto(detail_url)
        planner.get_by_role("link", name="Sign as Candidate").click()
        planner.get_by_label("Candidate Feedback").fill("Agreed the Supervision Plan")
        submit(planner, planner.get_by_role("button", name="Sign as Candidate"))
        planner.reload()
        expect(planner.locator("main")).to_contain_text("Agreed the Supervision Plan")
