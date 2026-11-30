"""The Part-66 licence route through its rendered forms (REQ-710 to REQ-718)."""

from playwright.sync_api import Browser, Locator, Page, expect

from tests.e2e.browser import fill, reveal, save, signed_in, submit
from tests.e2e.conftest import Account

PLANNER = "[Planning and Records Name]"
TYPE = "Cessna/Reims-Cessna 172/F172 Series (Lycoming)"


def section_table(page: Page, heading: str) -> Locator:
    return page.locator("main h2", has_text=heading).locator("xpath=following-sibling::table[1]")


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
        employment = page.locator("main h3", has_text="Employment").last.locator(
            "xpath=following-sibling::table[1]"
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
        employment = page.locator("main h3", has_text="Employment").last.locator(
            "xpath=following-sibling::table[1]"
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
        entries = page.locator("main h2", has_text=PLANNER).locator(
            "xpath=following-sibling::table[1]"
        )
        details = reveal(row_of(entries, "Tyre Pressures Checked"))
        countersign = details.get_by_role("button", name="Record the Countersignature", exact=True)
        fill(
            countersign.locator("xpath=ancestor::form[1]"),
            {"countersigned_on": "2026-11-17", "supervision_confirmed": "on"},
        )
        submit(page, countersign)
        expect(page.locator("main")).to_contain_text("Countersigned 17 November 2026")

        page.get_by_role("link", name=f"Export for Licence Application, {PLANNER}").click()
        expect(page.locator("main h3")).to_contain_text(f"ATA Chapter 12, {TYPE}")
        expect(page.locator("main")).to_contain_text("Chris Moore, Countersigned 17 November 2026")
