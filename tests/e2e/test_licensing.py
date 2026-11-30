"""The Part-66 licence route through its rendered forms (REQ-710 to REQ-718)."""

from playwright.sync_api import Browser, Locator, Page, expect

from tests.e2e.browser import fill, reveal, save, signed_in, submit
from tests.e2e.conftest import Account

PLANNER = "[Planning and Records Name]"
TYPE = "Cessna/Reims-Cessna 172/F172 Series (Lycoming)"


def section_table(page: Page, heading: str) -> Locator:
    return page.get_by_role("table", name=heading, exact=True)


def row_of(table: Locator, text: str) -> Locator:
    return table.locator("tr:not(.detail)").filter(has_text=text).first


def test_examinations_logbook_and_export_are_recorded(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/training/licence/")
        expect(page.locator("main")).to_contain_text("Ellie Ward, Toward Part-66 B1.2")
        page.get_by_role("link", name="Record a Licence Aim", exact=True).click()
        save(
            page,
            "Save Licence Aim",
            {
                "person": PLANNER,
                "category": "B2",
                "route": "Part-147 Approved Basic Training Course",
            },
            f"{PLANNER}, Toward Part-66 B2",
        )

        page.get_by_role("link", name="Record a Category Held", exact=True).click()
        save(
            page,
            "Save Category Held",
            {
                "person": "[Contract Engineer]",
                "category": "B1.2",
                "licence_number": "UK.66.[Test]",
                "held_since": "2020-01-01",
            },
            "UK.66.[Test]",
        )

        examination = {
            "person": PLANNER,
            "category": "B2",
            "module": "Module 1",
            "sat_on": "2026-11-02",
            "examiner": "Part-147 Organisation",
            "examining_organisation": "[Test Part-147 Organisation], UK.147.[Test]",
            "multi_choice_mark": "60",
        }
        page.get_by_role("link", name="Record an Examination", exact=True).click()
        save(page, "Save Examination", examination, "Again From 31 January 2027")
        page.goto("/training/licence/")
        page.get_by_role("link", name="Record an Examination", exact=True).click()
        fill(
            page.locator("main form"),
            {**examination, "sat_on": "2026-11-10", "multi_choice_mark": "80"},
        )
        submit(page, page.get_by_role("button", name="Save Examination", exact=True))
        expect(page.get_by_role("alert").first).to_contain_text("Not Sat Again for 90 Days")

        page.goto("/training/licence/")
        page.get_by_role("link", name="Record an Examination", exact=True).click()
        save(
            page,
            "Save Examination",
            {**examination, "module": "Module 2", "sat_on": "2026-11-17", "multi_choice_mark": ""},
            "Booked",
        )
        page.goto("/training/licence/")
        details = reveal(row_of(section_table(page, f"{PLANNER}, Toward Part-66 B2"), "Module 2"))
        result = details.get_by_role("button", name="Record the Result", exact=True)
        fill(result.locator("xpath=ancestor::form[1]"), {"multi_choice_mark": "80"})
        submit(page, result)
        expect(
            row_of(section_table(page, f"{PLANNER}, Toward Part-66 B2"), "Module 2")
        ).to_contain_text("Passed")

        page.goto("/training/licence/logbook/")
        page.get_by_role("link", name="Record Employment", exact=True).click()
        form = page.locator("main form")
        fill(
            form,
            {
                "person": PLANNER,
                "employer": "[Test Employer]",
                "position": "Mechanic",
                "duties": "Line Maintenance",
                "aircraft_types": "Piston Aeroplanes",
                "first_day": "2025-11-01",
            },
        )
        form.locator('[name="recent_for"][value="B2"]').set_checked(True)
        submit(page, page.get_by_role("button", name="Save Employment", exact=True))
        employment = page.get_by_role("table", name="Employment", exact=True).filter(
            has_text="[Test Employer]"
        )
        expect(row_of(employment, "[Test Employer]")).to_contain_text("Awaiting Confirmation")
        details = reveal(row_of(employment, "[Test Employer]"))
        confirm = details.get_by_role("button", name="Record the Confirmation", exact=True)
        fill(
            confirm.locator("xpath=ancestor::form[1]"),
            {
                "confirmed_by": "[Test Manager]",
                "confirmed_by_position": "Chief Engineer",
                "confirmed_on": "2026-11-16",
            },
        )
        submit(page, confirm)
        employment = page.get_by_role("table", name="Employment", exact=True).filter(
            has_text="[Test Employer]"
        )
        expect(row_of(employment, "[Test Employer]")).to_contain_text("[Test Manager]")
        details = reveal(row_of(employment, "[Test Employer]"))
        end = details.get_by_role("button", name="Record the Last Day", exact=True)
        fill(end.locator("xpath=ancestor::form[1]"), {"last_day": "2026-11-16"})
        submit(page, end)
        expect(page.locator("main")).to_contain_text("16 November 2026")

        page.get_by_role("link", name="Add an Entry", exact=True).click()
        save(
            page,
            "Save Entry",
            {
                "person": PLANNER,
                "done_on": "2026-11-16",
                "aircraft_registration": "G-BXYZ",
                "aircraft_type": TYPE,
                "ata_chapter": "12",
                "job_number": "[Test Job Card]",
                "task_detail": "Tyre Pressures Checked",
                "activity_type": "Service and Ground Handling",
                "supervisor": "Chris Moore",
            },
            "Tyre Pressures Checked",
        )
        entries = page.get_by_role("table", name="Entries", exact=True).filter(
            has_text="Tyre Pressures Checked"
        )
        details = reveal(row_of(entries, "Tyre Pressures Checked"))
        countersign = details.get_by_role("button", name="Record the Countersignature", exact=True)
        fill(
            countersign.locator("xpath=ancestor::form[1]"),
            {"countersigned_on": "2026-11-17", "supervision_confirmed": "on"},
        )
        submit(page, countersign)
        expect(page.locator("main")).to_contain_text("Countersigned 17 November 2026")

        page.get_by_role("link", name="Export for Licence Application").filter(
            has_text=PLANNER
        ).click()
        expect(page.locator("main h3")).to_contain_text(f"ATA Chapter 12, {TYPE}")
        expect(page.locator("main")).to_contain_text("Chris Moore, Countersigned 17 November 2026")


def test_type_course_through_certificate(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/training/licence/")
        page.get_by_role("link", name="Type Training", exact=True).click()
        page.get_by_role("link", name="Record a Type Examination").click()
        save(
            page,
            "Save Type Examination",
            {
                "person": PLANNER,
                "type_rating": "Trial examination type",
                "category": "B1.2",
                "aircraft_group": "Group 3",
                "sat_on": "2026-09-30",
                "examiner": "Civil Aviation Authority",
                "examiner_independent": "on",
                "passed": "Passed",
                "report_reference": "Trial report",
            },
            "Examination Passed",
        )
        page.get_by_role("link", name="Book a Type Course").click()
        save(
            page,
            "Save Type Course",
            {
                "person": PLANNER,
                "type_rating": "Sample type C",
                "category": "C",
                "aircraft_group": "Group 3",
                "provider": "Sample Part-147",
                "theory_starts_on": "2026-09-01",
                "theory_ends_on": "2026-09-10",
            },
            "Sample type C",
        )
        row = row_of(section_table(page, "Type Courses"), "Sample type C")
        reveal(row).get_by_role("link", name="Record Results").click()
        save(
            page,
            "Save Results",
            {
                "attendance_percent": "100",
                "examination_on": "2026-09-10",
                "examination_mark": "82",
                "certificate_reference": "Trial Certificate",
                "certificate_on": "2026-09-11",
            },
            "Sample type C",
        )
        expect(
            reveal(row_of(section_table(page, "Type Courses"), "Sample type C"))
        ).to_contain_text("Trial Certificate")


def test_on_the_job_task_and_countersignature(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/training/licence/")
        page.get_by_role("link", name="On the Job Training", exact=True).click()
        expect(page.locator("main")).to_contain_text("31 of 40 Tasks Countersigned")
        page.get_by_role("link", name="Record a Task").click()
        form = page.locator("main form")
        fill(
            form,
            {
                "done_on": "2026-11-17",
                "aircraft_registration": "G-BXYZ",
                "task": "Trial engine inspection",
                "job_card": "Sample job card",
                "supervisor": "Sam Patel",
            },
        )
        form.get_by_label("Signed by the Trainee").check()
        submit(page, form.get_by_role("button", name="Save Task"))
        row = page.locator("tr:not(.detail)").filter(has_text="Trial engine inspection")
        details = reveal(row)
        details.get_by_label("Countersigned On").fill("2026-11-18")
        details.get_by_label("Supervisor Confirms Personal Supervision").check()
        submit(page, details.get_by_role("button", name="Record Countersignature"))
        expect(page.locator("main")).to_contain_text("32 of 40 Tasks Countersigned")


def test_designations_and_assessment(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    board = "/training/licence/on-the-job-training/"
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto(board)
        save(page, "Save Rules", {"retake_months": "4"}, "Organisation Rules")
        page.get_by_role("link", name="Designate Training Staff").click()
        save(
            page,
            "Save Designation",
            {
                "person": "Chris Moore",
                "role": "Mentor",
                "designated_on": "2026-10-01",
                "reference": "Trial mentor appointment",
            },
            "Trial mentor appointment",
        )
        row = page.locator("tr:not(.detail)").filter(has_text="Trial mentor appointment")
        details = reveal(row)
        details.get_by_label("Ended On").fill("2026-11-10")
        submit(page, details.get_by_role("button", name="End Designation"))
        expect(
            reveal(page.locator("tr:not(.detail)").filter(has_text="Trial mentor appointment"))
        ).to_contain_text("10 November 2026")
    with signed_in(chromium, live_site, personas["your-organisation"][3]) as page:
        page.goto("/training/licence/type-training/")
        page.get_by_role("link", name="Book a Type Course").click()
        save(
            page,
            "Save Type Course",
            {
                "person": "Ellie Ward",
                "type_rating": "Trial OJT type",
                "category": "B1.2",
                "aircraft_group": "Group 3",
                "provider": "Sample provider",
                "theory_starts_on": "2026-09-01",
                "theory_ends_on": "2026-09-11",
            },
            "Trial OJT type",
        )
        page.goto(board)
        page.get_by_role("link", name="Start a Task Programme").click()
        save(
            page,
            "Save Task Programme",
            {
                "person": "Ellie Ward",
                "kind": "On the Job Training",
                "type_rating": "Trial OJT type",
                "category": "B1.2",
                "reference": "Trial OJT",
                "tasks_required": "1",
                "location": "Trial hangar",
                "mentor": "Sam Patel",
                "assessor": "Chris Moore",
            },
            "Trial OJT type",
        )
        programme = page.get_by_role("region", name="Ellie Ward, Trial OJT type")
        programme.get_by_role("link", name="Record a Task").click()
        save(
            page,
            "Save Task",
            {
                "done_on": "2026-10-01",
                "aircraft_registration": "G-BXYZ",
                "task": "Trial task",
                "job_card": "Trial job",
                "signed_by_trainee": "on",
                "supervisor": "Sam Patel",
            },
            "Trial task",
        )
        details = reveal(programme.locator("tr:not(.detail)").filter(has_text="Trial task"))
        details.get_by_label("Countersigned On").fill("2026-10-01")
        details.get_by_label("Supervisor Confirms Personal Supervision").check()
        submit(page, details.get_by_role("button", name="Record Countersignature"))
        programme.get_by_label("Mentor Recommended On").fill("2026-10-02")
        submit(page, programme.get_by_role("button", name="Record Recommendation"))
        programme.get_by_role("link", name="Record the Final Assessment").click()
        save(
            page,
            "Save Final Assessment",
            {
                "assessed_on": "2026-10-03",
                "passed": "Passed",
                "diversity_confirmed": "on",
                "candidate_signed": "on",
                "note": "Trial assessment",
            },
            "Trial assessment",
        )
        expect(programme).to_contain_text("Chris Moore, Passed")
