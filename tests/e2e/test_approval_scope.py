"""Record approval privileges and follow a scope line through removal in the browser."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, form_with, reveal, signed_in, submit
from tests.e2e.conftest import Account


def test_administrator_records_part_camo_privileges(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["second-organisation"][0]) as page:
        page.goto("/organisation/")
        group = page.get_by_role(
            "group", name="Privileges Held That Need Specific Approval, Part-CAMO"
        )
        group.get_by_label("Airworthiness Review", exact=True).check()
        permit = group.get_by_label("Permit to Fly", exact=True)
        new_state = not permit.is_checked()
        permit.set_checked(new_state)
        submit(page, page.get_by_role("button", name="Record Privileges of Part-CAMO"))
        page.reload()
        expect(permit).to_be_checked(checked=new_state)
        expect(group.get_by_label("Airworthiness Review", exact=True)).to_be_checked()


def test_administrator_adds_and_removes_an_approval_scope_line(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    rating = "C3 Communications and Navigation"
    with signed_in(chromium, live_site, personas["your-organisation"][0]) as page:
        page.goto("/organisation/")
        form = form_with(page, "rating")
        fill(
            form,
            {
                "scope_class": "Components",
                "rating": rating,
                "maintenance": "Yes",
                "management": "Not Applicable",
                "review": "Not Applicable",
                "in_scope_from": "2026-11-09",
            },
        )
        submit(page, form.get_by_role("button", name="Add to the Scope of Work"))
        active = page.get_by_role("row").filter(
            has=page.get_by_role("cell", name=rating, exact=True)
        )
        details = reveal(active)
        details.get_by_label(f"Removed From Scope, {rating}").fill("2026-11-18")
        submit(page, details.get_by_role("button", name=f"Remove {rating} From the Scope"))
        expect(
            page.get_by_role("heading", name="Removed From the Scope of Part-CAO")
        ).to_be_visible()
        expect(page.get_by_role("row").filter(has_text=rating)).to_contain_text("18 November 2026")
