"""Browser journeys for provider scope, calibration custody and evidence."""

from playwright.sync_api import Browser, expect

from tests.e2e.browser import fill, save, signed_in
from tests.e2e.conftest import Account

HOME = "/tools/providers/"
SITE = "Calibration Browser Workshop"


def test_calibration_scope_order_and_certificate_workflows(
    chromium: Browser,
    live_site: str,
    personas: dict[str, tuple[Account, ...]],
) -> None:
    administrator, manager, _, _, reader = personas["your-organisation"][:5]
    with signed_in(chromium, live_site, reader) as page:
        page.goto(HOME)
        page.get_by_role("link", name="2026-C07", exact=True).click()
        expect(page.locator("main")).to_contain_text("20 November 2026")
        expect(page.locator("main")).to_contain_text("28 November 2026")
        page.goto(HOME)
        page.get_by_role("link", name="2026-C06", exact=True).click()
        expect(page.locator("main")).to_contain_text("Certificate lacks traceability")
        expect(page.locator("main")).to_contain_text("Calibration hold")

    with signed_in(chromium, live_site, administrator) as page:
        for action in (
            "Register a Tool",
            "Approve a Control Basis",
            "Authorise a Tool Service Provider",
            "Place a Calibration Order",
            "Record Calibration Custody",
            "Record a Calibration Result",
            "Decide Certificate Acceptance",
            "Authorise Return to Use",
            "Assess Affected Work",
            "Close or Reopen Affected Work",
        ):
            page.goto("/tools/delegations/add/")
            save(
                page,
                "Record Tool Delegation",
                {
                    "approval": "Part-CAO",
                    "person": "[Browser Test Continuing Airworthiness Manager]",
                    "action": action,
                    "site": SITE,
                    "starts_on": "2026-11-18",
                    "ends_on": "2027-12-31",
                    "procedure": "Fictitious CAE C.3, revision 1",
                    "authority": f"Fictitious authority for {action}",
                },
                f"Fictitious authority for {action}",
            )

    with signed_in(chromium, live_site, manager) as page:
        page.goto(HOME)
        page.get_by_role("link", name="Record Provider Scope").click()
        save(
            page,
            "Record Provider Scope",
            {
                "approval": "Part-CAO",
                "supplier": "[Calibration Laboratory]",
                "site": SITE,
                "facility": "Browser Laboratory",
                "measurement": "Torque",
                "method": "Browser Torque Method Revision 1",
                "unit": "Nm",
                "range_from": "20",
                "range_to": "20",
                "valid_from": "2026-11-01",
                "valid_to": "2027-11-02",
                "evidence": "Fictitious browser scope evidence",
            },
            "Fictitious browser scope evidence",
        )
        page.goto("/tools/add/")
        save(
            page,
            "Register a Tool",
            {
                "approval": "Part-CAO",
                "asset_id": "E2E-CAL-1",
                "description": "Browser Torque Tool",
                "owner": "Organisation",
                "site": SITE,
                "location": "Tool Board",
                "serial": "E2E-0142",
            },
            "Browser Torque Tool",
        )
        tool = page.url
        page.get_by_role("link", name="Record Control Basis").click()
        save(
            page,
            "Record Control Basis",
            {
                "kind": "Calibration",
                "interval_months": "6",
                "instruction": "Browser instruction",
                "instruction_revision": "1",
                "method": "Browser Torque Method Revision 1",
                "limits": "Plus or minus 4 percent",
                "decision_basis": "Fictitious browser rule",
                "scope": "Browser Torque Tool, 20 Nm",
                "standard": "Fictitious approved standard",
            },
            "Browser instruction",
        )
        page.get_by_role("link", name="Place Calibration Order").click()
        save(
            page,
            "Place Calibration Order",
            {
                "provider": "[Calibration Laboratory] · Browser Laboratory · Calibration · "
                "Torque · Browser Torque Method Revision 1 · Nm",
                "reference": "BROWSER-2026-C05",
                "measurement": "Torque",
                "unit": "Nm",
                "range_from": "20",
                "range_to": "20",
                "points": "20",
                "configuration": "Clockwise",
                "error_limit": "4",
                "error_unit": "Percent",
                "limits_source": "Browser instruction",
                "uncertainty_required": "on",
            },
            "BROWSER-2026-C05",
        )
        order = page.url
        for kind, stamp, extra in (
            ("Despatched", "2026-11-12", {"expected_on": "2026-11-28"}),
            ("Returned", "2026-11-16", {}),
        ):
            page.get_by_role("link", name="Record Calibration Custody").click()
            save(
                page,
                "Record Calibration Custody",
                {
                    "kind": kind,
                    "occurred_on": stamp,
                    "evidence": f"Fictitious {kind} evidence",
                    **extra,
                },
                f"Fictitious {kind} evidence",
            )
        certificate_fields = {
            "number": "BROWSER-CERT-1",
            "source": "Fictitious browser certificate",
            "calibrated_on": "2026-11-14",
            "received_on": "2026-11-16",
            "serial": "E2E-0142",
            "facility": "Browser Laboratory",
            "standard": "Fictitious approved standard",
            "method": "Browser Torque Method Revision 1",
            "configuration": "Clockwise",
            "traceability": "Fictitious chain to a standard",
            "rule": "Fictitious reported rule",
        }
        for revision in ("1", "2"):
            page.get_by_role("link", name="Record Certificate Version").click()
            save(
                page,
                "Record Calibration Certificate",
                {**certificate_fields, "revision": revision},
                "BROWSER-CERT-1",
            )
            as_found = (
                ("20.1", "0.5", "Conforming", "")
                if revision == "1"
                else ("21.04", "5.2", "Nonconforming", "0.2")
            )
            for phase, (reading, error, statement, uncertainty) in (
                ("As Found", as_found),
                ("As Left", ("20.1", "0.5", "Conforming", "0.2")),
            ):
                page.get_by_role("link", name="Record Calibration Result").click()
                save(
                    page,
                    "Record Calibration Result",
                    {
                        "phase": phase,
                        "reference_value": "20",
                        "measured_value": reading,
                        "error": error,
                        "uncertainty": uncertainty,
                        "coverage": "k=2",
                        "convention": "Indication less reference",
                        "statement": statement,
                    },
                    statement,
                )
            if revision == "1":
                page.get_by_role("link", name="Decide Certificate Acceptance").click()
                submit = page.get_by_role(
                    "button", name="Decide Certificate Acceptance", exact=True
                )
                fill(
                    submit.locator("xpath=ancestor::form"),
                    {"outcome": "Accepted", "reason": "Review of incomplete as-found evidence"},
                )
                submit.click()
                expect(page.locator("main")).to_contain_text(
                    "The ordered scope requires uncertainty and coverage"
                )
                page.goto(order)
        page.get_by_role("link", name="Decide Certificate Acceptance").click()
        save(
            page,
            "Decide Certificate Acceptance",
            {
                "outcome": "Accepted",
                "reason": "Browser evidence review",
            },
            "Browser evidence review",
        )
        page.goto(tool)
        expect(page.locator("main")).to_contain_text("Calibration hold")
        page.goto(order)
        expect(page.locator("main")).to_contain_text("Open affected-work case")
        page.get_by_role("link", name="Authorise Return to Use").click()
        save(
            page,
            "Authorise Return to Use",
            {
                "evidence": "Fictitious browser return-to-use decision",
            },
            "Fictitious browser return-to-use decision",
        )
        expect(page.locator("main")).to_contain_text("Open affected-work case")
        page.goto(tool)
        expect(page.locator("main")).to_contain_text("14 May 2027")

        page.goto(order)
        page.get_by_role("link", name="Review Affected Work").click()
        review = page.url
        page.get_by_role("link", name="Record Inclusive Search").click()
        save(
            page,
            "Record Inclusive Search",
            {
                "starts_on": "2025-11-12",
                "ends_on": "2026-11-14",
                "known_good": "Fictitious earlier signed result",
                "removed": "Despatch preceded the reported use; search through discovery",
                "sources": "Fictitious workshop and release register",
                "rationale": "Include both boundary days",
            },
            "Include both boundary days",
        )
        page.get_by_role("link", name="Record External Evidence or Gap").click()
        save(
            page,
            "Record External Evidence or Gap",
            {
                "kind": "Coverage gap",
                "occurred_on": "2026-11-12",
                "period_end": "2026-11-14",
                "subject": "Fictitious missing ledger pages",
                "source": "Workshop ledger index",
                "evidence": "Pages could not be retrieved at the first inspection",
            },
            "Fictitious missing ledger pages",
        )
        page.get_by_role("link", name="Require a Follow-Up").click()
        save(
            page,
            "Require a Follow-Up",
            {
                "kind": "Communication",
                "requirement": "Obtain the missing pages from the supervisor",
            },
            "Obtain the missing pages from the supervisor",
        )
        page.get_by_role("link", name="Record a Technical Disposition").click()
        save(
            page,
            "Record a Technical Disposition",
            {
                "outcome": "Gap resolved",
                "evidence": "Dated duplicate accounted for the gap",
            },
            "Dated duplicate accounted for the gap",
        )
        page.get_by_role("link", name="Close Affected-Work Review").click()
        button = page.get_by_role("button", name="Close Affected-Work Review")
        fill(
            button.locator("xpath=ancestor::form"), {"evidence": "Reviewed the search and coverage"}
        )
        button.click()
        expect(page.get_by_role("alert")).to_contain_text("required follow-up")
        page.goto(review)
        page.get_by_role("link", name="Verify the Follow-Up").click()
        save(
            page,
            "Verify the Follow-Up",
            {"evidence": "Supervisor supplied a signed duplicate"},
            "Supervisor supplied a signed duplicate",
        )
        page.get_by_role("link", name="Close Affected-Work Review").click()
        closure = page.get_by_role("button", name="Close Affected-Work Review")
        form = closure.locator("xpath=ancestor::form")
        fill(form, {"evidence": "Reviewed the signed scope and follow-up"})
        responses = form.evaluate("""async form => {
            const submit = () => fetch(form.action, {method: "POST", body: new FormData(form)});
            return (await Promise.all([submit(), submit()])).map(response => ({
                redirected: response.redirected, url: response.url,
            }));
        }""")
        assert responses == [{"redirected": True, "url": review}] * 2
        page.goto(review)
        expect(
            page.get_by_text("Reviewed the signed scope and follow-up", exact=False)
        ).to_have_count(1)
        page.get_by_role("link", name="Reopen Affected-Work Review").click()
        save(
            page,
            "Reopen Affected-Work Review",
            {"evidence": "A late signed claim needs review"},
            "A late signed claim needs review",
        )
        expect(page.locator("main")).to_contain_text("Original Calibration Finding")
