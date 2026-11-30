"""The Part-145 and Part-CAMO procedures of Phase 10, in the second sample organisation."""

from playwright.sync_api import Browser

from tests.e2e.browser import definition, save, signed_in
from tests.e2e.conftest import Account


def test_data_inaccuracy_is_reported_told_and_clarified(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    """REQ-741, REQ-742. 145.A.45(c): recorded, notified to the author, clarified."""
    with signed_in(chromium, live_site, personas["second-organisation"][1]) as page:
        page.goto("/maintenance-data/inaccuracies/")
        page.get_by_role("link", name="Report a Data Inaccuracy", exact=True).click()
        save(
            page,
            "Report a Data Inaccuracy",
            {
                "data_set": "Piper PA-28 Series Maintenance Manual",
                "revision": "[Revision Number]",
                "location": "Test Chapter 5, Test Table",
                "problem": "Incomplete",
                "description": "Test Interval Missing",
                "effect": "Test Task Held",
                "found_on": "2026-11-16",
                "found_by": "[Second Certifying Staff Name]",
                "safety_report": "SR-TEST-1",
            },
            "Author Not Yet Told",
        )
        page.get_by_role("link", name="Record a Follow-Up", exact=True).click()
        save(
            page,
            "Record a Follow-Up",
            {
                "kind": "Notified to the Author",
                "dated": "2026-11-17",
                "by": "[Second Continuing Airworthiness Manager]",
                "detail": "Test Query to the Author",
            },
            "Awaiting the Author",
        )
        page.get_by_role("link", name="Record a Follow-Up", exact=True).click()
        save(
            page,
            "Record a Follow-Up",
            {
                "kind": "Clarified by the Author",
                "dated": "2026-11-18",
                "by": "[Second Continuing Airworthiness Manager]",
                "detail": "Test Amendment",
                "staff_told": "Test Notice to Staff",
            },
            "Test Notice to Staff",
        )
        assert definition(page, "Status") == "Clarified by the Author"


def test_external_team_host_release_agreement(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    """REQ-746. CAP 2375 3.18.2: the host retains certification of subcontracted work."""
    with signed_in(chromium, live_site, personas["second-organisation"][1]) as page:
        page.goto("/planning/external-teams/")
        page.get_by_role("link", name="Record an External Working Team").click()
        save(
            page,
            "Record an External Working Team",
            {
                "team": "[Test Team]",
                "facility": "[Test Hangar]",
                "scope": "[Test Work Order]",
                "engaged_by": "Host Organisation",
                "release_basis": "Host Organisation Approval",
                "hazards": "[Test Concurrent Work Hazard]",
                "controls": "[Test Segregation]",
                "arrangements": "[Test Training, Supervision and Release Arrangements]",
                "dated": "2026-11-18",
                "by": "[Second Maintenance Manager]",
            },
            "[Test Concurrent Work Hazard]",
        )
        assert definition(page, "Release Responsibility") == "Host Organisation Approval"


def test_concession_records_the_authority_response(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["second-organisation"][1]) as page:
        page.goto("/management/concessions/")
        page.get_by_role("link", name="Record a Concession Request").click()
        save(
            page,
            "Record a Concession Request",
            {
                "title": "[Test Temporary Storage Procedure]",
                "procedure": "[Exposition Paragraph]",
                "justification": "[Temporary Works]",
                "conditions": "[Additional Review]",
                "compliance": "[Requirements Review]",
                "valid_from": "2026-11-18",
                "valid_to": "2026-12-18",
                "dated": "2026-11-15",
                "by": "[Second Maintenance Manager]",
            },
            "Awaiting Internal Validation",
        )
        for kind, evidence, expected in (
            (
                "Internally Validated",
                "[Validation and Submission]",
                "Awaiting the Civil Aviation Authority",
            ),
            (
                "Refused by the Civil Aviation Authority",
                "[Authority Response]",
                "Refused by the Civil Aviation Authority",
            ),
        ):
            page.get_by_role("link", name="Record Concession Progress").click()
            save(
                page,
                "Record Concession Progress",
                {
                    "kind": kind,
                    "evidence": evidence,
                    "dated": "2026-11-18",
                    "by": "[Second Continuing Airworthiness Manager]",
                },
                expected,
            )
        assert definition(page, "Status") == "Refused by the Civil Aviation Authority"


def test_design_acceptance_precedes_the_submission(
    chromium: Browser, live_site: str, personas: dict[str, tuple[Account, ...]]
) -> None:
    with signed_in(chromium, live_site, personas["second-organisation"][1]) as page:
        page.goto("/engineering/designs/")
        page.get_by_role("link", name="Record a Modification or Repair Design").click()
        save(
            page,
            "Record a Modification or Repair Design",
            {
                "title": "[Test Design]",
                "category": "Repair",
                "revision": "[Test Revision]",
                "applicability": "[Applicable Type and Configuration]",
                "documents": "[Supporting Drawing Reference]",
                "dated": "2026-11-15",
                "by": "[Second Maintenance Manager]",
            },
            "Awaiting Acceptance",
        )
        for kind, evidence, expected in (
            ("Accepted for Submission", "[Acceptance Reference]", "Accepted for Submission"),
            (
                "Submitted to the Civil Aviation Authority",
                "[Submission Reference]",
                "Awaiting the Civil Aviation Authority",
            ),
        ):
            page.get_by_role("link", name="Record Design Progress").click()
            save(
                page,
                "Record Design Progress",
                {
                    "kind": kind,
                    "evidence": evidence,
                    "dated": "2026-11-18",
                    "by": "[Second Continuing Airworthiness Manager]",
                },
                expected,
            )
        assert definition(page, "Status") == "Awaiting the Civil Aviation Authority"
