"""Hazard Log, Actions and Compliance Monitoring (REQ-511 to REQ-533).

Golden cases are worked by hand from design-system/SampleData.md,
Management System, and the Compliance Monitoring, Actions and Hazard Log
boards. Today in the sample world is 18 November 2026, and the calendar
lead time is the recorded 30 days.
"""

import re
from collections.abc import Iterator
from datetime import date

import pytest
from django.db import IntegrityError, transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Role
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.management_system import findings, services
from airworthiness_plus.management_system.models import Action, Audit, Finding, Hazard
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample.management_system import ManagementSystem, add_management_system
from tests.support import Sample, get, page, post, sidebar_of, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)


@pytest.fixture(autouse=True)
def sample_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def system(sample: Sample) -> ManagementSystem:
    return add_management_system(sample.ours, sample.administrator)


def person(sample: Sample, name: str) -> Person:
    with working_for(sample.ours.id, sample.reader.id):
        return Person.objects.get(full_name=name)


def sign_in_as(sample: Sample, name: str, role: Role) -> User:
    """Give the named person of the sample a sign-in with one role."""
    with working_for(sample.ours.id, sample.administrator.id):
        found = Person.objects.get(full_name=name)
        return User.objects.create_user(
            organisation=sample.ours,
            username=f"{name.strip('[]').lower().replace(' ', '.')}@your-organisation.example",
            full_name=name,
            person=found,
            roles=[role],
        )


@pytest.fixture
def quality(sample: Sample, system: ManagementSystem) -> User:
    return sign_in_as(sample, "[Quality Manager]", Role.COMPLIANCE_MONITORING)


@pytest.fixture
def safety(sample: Sample, system: ManagementSystem) -> User:
    return sign_in_as(sample, "[Safety Manager]", Role.SAFETY_MANAGER)


def rows(body: str, heading: str) -> list[list[str]]:
    """Return the cells of each row of the table under ``heading``."""
    table = body.split(f"<h2>{heading}</h2>", 1)[1].split("</table>", 1)[0]
    found = []
    for row in re.findall(r"<tr>\s*(<td>.*?)</tr>", table, flags=re.S):
        cells = re.findall(r"<td>(.*?)</td>", row, flags=re.S)
        found.append([re.sub(r"<[^>]+>", "", cell).strip() for cell in cells])
    return found


@pytest.fixture
def working(sample: Sample) -> Iterator[None]:
    with working_for(sample.ours.id, sample.lucy.id):
        yield


# Actions (REQ-520 to REQ-523)

ACTIONS = [
    ["Add the Battery Date to the Maintenance Programme as a Recurring Item",
     "Hazard 2026-0004", "Lucy Grant", "30 November 2026", "Due Soon"],
    ["Alert the Owner and the Organisation 60 Days and 30 Days Before Expiry",
     "Hazard 2026-0005", "Lucy Grant", "30 November 2026", "Due Soon"],
    ["Review Date Added to Every Programme, Alert 30 Days Before", "Finding 2026-F04",
     "[Continuing Airworthiness Manager]", "2 December 2026", "Awaiting Verification"],
    ["Review Contractor Performance Monthly, Hold the Aircraft Until the Release Is Received",
     "Hazard 2026-0006, Finding 2026-F03", "[Quality Manager]", "23 December 2026", "Open"],
    ["Import Totals Directly From the Technical Log, Reject Any Entry Where Hours Go Backwards",
     "Hazard 2026-0007", "[Continuing Airworthiness Manager]", "31 December 2026", "Open"],
    ["Show a Countdown on Every Deferred Defect, Block Release Once the Limit Passes",
     "Hazard 2026-0002", "[Safety Manager]", "31 December 2026", "Open"],
    ["Re-Check Directive Applicability Whenever a Component Is Changed", "Hazard 2026-0003",
     "[Continuing Airworthiness Manager]", "15 January 2027", "Open"],
    ["Minute Taker Named on Every Agenda, Minutes Stored Within 5 Days", "Finding 2026-F05",
     "[Safety Manager]", "20 January 2027", "Open"],
    ["Ask for Current Calibration Certificates at Every Visit", "Hazard 2026-0001",
     "[Quality Manager]", "28 February 2027", "Open"],
]  # fmt: skip


def test_the_actions_page_lists_the_nine_actions_of_the_sample(
    sample: Sample, system: ManagementSystem
) -> None:
    """REQ-520, REQ-523. SampleData.md: 9 actions, 7 from hazards and 3 from findings.

    By hand: 8 Open; due within 30 days of 18 November 2026, by 18 December,
    the two of 30 November; none Overdue; F04's action Awaiting Verification.
    """
    body = page(signed_in(sample.reader), "/actions/")
    assert rows(body, "Open Actions") == ACTIONS
    assert "<dt>Open Actions</dt><dd>8</dd>" in body
    assert "<dt>Due in 30 Days</dt><dd>2</dd>" in body
    assert "<dt>Overdue</dt><dd>0</dd>" in body
    assert "<dt>Awaiting Verification</dt><dd>1</dd>" in body


def test_an_action_comes_from_a_hazard_or_a_finding(
    sample: Sample, system: ManagementSystem, working: None
) -> None:
    """REQ-520. The service and the database both refuse an action from nothing."""
    owner = person(sample, "Lucy Grant")
    with pytest.raises(services.RefusedError, match="From a Hazard or a Finding"):
        services.add_action(organisation=sample.ours, text="Do It", owner=owner, due_on=TODAY)
    with (
        pytest.raises(IntegrityError, match="action_comes_from_a_hazard_or_a_finding"),
        transaction.atomic(),
    ):
        Action.objects.filter(text__startswith="Ask for Current").update(hazard=None)


def test_a_hazard_action_is_verified_by_a_safety_manager_not_its_owner(
    sample: Sample, system: ManagementSystem, safety: User, quality: User
) -> None:
    """REQ-521, REQ-522. Verified, the hazard's mitigation is in place."""
    with working_for(sample.ours.id, sample.lucy.id):
        action = Action.objects.get(hazard__reference="2026-0004")
    lucy = signed_in(sample.lucy)
    assert (
        post(lucy, f"/actions/{action.id}/done/", on="2026-11-18", note="Added").status_code == 302
    )
    refused = post(signed_in(quality), f"/actions/{action.id}/verify/", on="2026-11-18")
    assert "An Action From a Hazard Is Verified by a Safety Manager" in refused.content.decode()
    assert post(lucy, f"/actions/{action.id}/verify/", on="2026-11-18").status_code == 403
    assert (
        post(signed_in(safety), f"/actions/{action.id}/verify/", on="2026-11-18").status_code == 302
    )
    with working_for(sample.ours.id, sample.reader.id):
        hazard = Hazard.objects.get(reference="2026-0004")
        assert hazard.mitigated_on == TODAY
        assert services.hazard_line(hazard, TODAY, 30).status == "Mitigation in Place"
        verified = Action.objects.get(pk=action.pk)
        assert services.action_status(verified) == "Closed"
        assert verified.verified_by == person(sample, "[Safety Manager]")


def test_nobody_verifies_an_action_they_own(
    sample: Sample, system: ManagementSystem, safety: User
) -> None:
    """REQ-521. The Safety Manager owns 2026-0002's action, so cannot verify it."""
    with working_for(sample.ours.id, sample.lucy.id):
        action = Action.objects.get(hazard__reference="2026-0002")
        services.record_done(action, on=TODAY, note="Countdown Shown")
    refused = post(signed_in(safety), f"/actions/{action.id}/verify/", on="2026-11-18")
    assert refused.status_code == 400
    assert "Verified by Someone Other Than Its Owner" in refused.content.decode()
    with (
        working_for(sample.ours.id, safety.id),
        pytest.raises(IntegrityError, match="action_verified_after_done_by_another"),
        transaction.atomic(),
    ):
        Action.objects.filter(pk=action.pk).update(verified_on=TODAY, verified_by=action.owner)


# Compliance Monitoring (REQ-524 to REQ-531)

FINDINGS = [
    ["2026-F05", "No Minutes Kept for the July Safety Committee Meeting", "Level 2",
     "20 October 2026", "20 January 2027", "[Safety Manager]", "Open"],
    ["2026-F03", "Certificates of Release to Service Sent Late on Three Occasions", "Level 2",
     "23 September 2026", "23 December 2026", "[Quality Manager]", "Open"],
    ["2026-F04", "Annual Review of the Maintenance Programme Not Recorded for Two Aircraft",
     "Level 2", "2 September 2026", "2 December 2026", "[Continuing Airworthiness Manager]",
     "Awaiting Verification"],
    ["2026-F02", "Certificate of Release to Service Entered in Records After 30 Days", "Level 2",
     "17 June 2026", "17 September 2026", "[Continuing Airworthiness Manager]", "Closed"],
    ["2026-F01", "Directive Check Sheet Missing a Signature", "Level 2", "8 April 2026",
     "8 July 2026", "[Continuing Airworthiness Manager]", "Closed"],
]  # fmt: skip


def test_the_compliance_monitoring_page_shows_the_cycle_findings_and_programme(
    sample: Sample, system: ManagementSystem
) -> None:
    """REQ-524, REQ-526, REQ-527, REQ-529, REQ-531. Golden, from the Compliance Monitoring board.

    By hand: 8 of 10 audits complete; 3 findings not Closed; no Level 1. The
    first audit, completed 21 January 2026, is next due 21 January 2027. The
    two not done are planned 26 and 30 November 2026, 8 and 12 days away:
    Due Soon.
    """
    body = page(signed_in(sample.reader), "/compliance-monitoring/")
    assert "<dd>1 December 2025 to 30 November 2026</dd>" in body
    assert "<dt>Audits Complete</dt><dd>8 of 10</dd>" in body
    assert "<dt>Findings Open</dt><dd>3</dd>" in body
    assert "<dt>Level 1 Findings</dt><dd>0</dd>" in body
    assert [row[:7] for row in rows(body, "Findings")] == FINDINGS
    programme = rows(body, "Audit Programme")
    assert len(programme) == 10
    assert programme[0][:7] == [
        "Continuing Airworthiness Management", "1 January 2026", "Planned", "21 January 2026",
        "0", "21 January 2027", "Completed",
    ]  # fmt: skip
    assert programme[-1][:7] == [
        "Compliance Monitoring System", "30 November 2026", "Planned", "Not Yet Done", "",
        "Within 12 Months of Completion", "Due Soon",
    ]  # fmt: skip
    assert programme[-1][7:] == ["[Independent Auditor]", "[Quality Manager]"]
    assert "Findings Are Verified by the Quality Manager" in body
    shown = page(signed_in(sample.reader), "/compliance-monitoring/?show=verify")
    assert [row[0] for row in rows(shown, "Findings")] == ["2026-F04"]


def test_the_auditor_is_independent_of_the_area(
    sample: Sample, system: ManagementSystem, working: None
) -> None:
    """REQ-525. GM1 CAO.A.100(a)(b). Service and database."""
    quality = person(sample, "[Quality Manager]")
    cycle = system.audits["Compliance Monitoring System"].cycle
    with pytest.raises(services.RefusedError, match="Not the Person Responsible"):
        services.plan_audit(
            cycle=cycle,
            area="Quality System",
            planned_on=date(2026, 11, 27),
            kind="Planned",
            auditor=quality,
            responsible=quality,
        )
    with (
        pytest.raises(IntegrityError, match="audit_auditor_is_independent_of_the_area"),
        transaction.atomic(),
    ):
        Audit.objects.filter(area="Compliance Monitoring System").update(auditor=quality)


def test_a_cycle_is_at_most_12_months(sample: Sample, working: None) -> None:
    """REQ-524. AMC1 CAO.A.100(b)(e): every aspect verified every year."""
    with pytest.raises(services.RefusedError, match="at Most 12 Months"):
        services.add_cycle(
            organisation=sample.ours, starts_on=date(2026, 12, 1), ends_on=date(2027, 12, 1)
        )
    cycle = services.add_cycle(
        organisation=sample.ours, starts_on=date(2026, 12, 1), ends_on=date(2027, 11, 30)
    )
    assert cycle.ends_on == date(2027, 11, 30)


def test_only_compliance_monitoring_raises_and_verifies(
    sample: Sample, system: ManagementSystem, quality: User
) -> None:
    """REQ-527, REQ-529. The owner records the response; Compliance Monitoring the rest."""
    audit = system.audits["Staff, Training and Authorisations"]
    lucy = signed_in(sample.lucy)
    values = {
        "title": "Two Authorisations Not Signed",
        "level": "Level 2",
        "raised_on": "2026-11-26",
        "due_on": "2027-02-26",
        "owner": str(person(sample, "[Accountable Manager]").id),
    }
    assert (
        post(lucy, f"/compliance-monitoring/audits/{audit.id}/findings/add/", **values).status_code
        == 403
    )
    client = signed_in(quality)
    refused = post(client, f"/compliance-monitoring/audits/{audit.id}/findings/add/", **values)
    assert "A Finding Is Raised From an Audit Completed" in refused.content.decode()
    page_body = page(client, f"/compliance-monitoring/audits/{audit.id}/")
    assert "Record It Completed" in page_body
    assert "Raise a Finding" not in page_body


def test_a_finding_closes_by_verification_with_its_actions(
    sample: Sample, system: ManagementSystem, quality: User
) -> None:
    """REQ-522, REQ-529. F04's action is done, so F04 awaits verification; verified, both close."""
    finding = system.findings["2026-F04"]
    assert findings.status(finding, TODAY).word == "Awaiting Verification"
    client = signed_in(quality)
    assert (
        post(
            client, f"/compliance-monitoring/findings/{finding.id}/verify/", on="2026-11-18"
        ).status_code
        == 302
    )
    with working_for(sample.ours.id, sample.reader.id):
        closed = Finding.objects.get(pk=finding.pk)
        assert (closed.verified_on, closed.verified_by) == (
            TODAY,
            person(sample, "[Quality Manager]"),
        )
        assert findings.status(closed, TODAY).word == "Closed"
        action = closed.actions.get()
        assert services.action_status(action) == "Closed"
        assert Event.of(closed).last().actor_id == quality.id  # type: ignore[union-attr]


def test_a_finding_is_not_verified_by_its_owner_or_with_an_action_open(
    sample: Sample, system: ManagementSystem, quality: User
) -> None:
    """REQ-529. F03 is the Quality Manager's own; F05 has its action open."""
    client = signed_in(quality)
    own = post(
        client,
        f"/compliance-monitoring/findings/{system.findings['2026-F03'].id}/verify/",
        on="2026-11-18",
    )
    assert "A Finding Is Verified by Someone Other Than Its Owner" in own.content.decode()
    open_action = post(
        client,
        f"/compliance-monitoring/findings/{system.findings['2026-F05'].id}/verify/",
        on="2026-11-18",
    )
    assert "Once Every Action of It Is Done" in open_action.content.decode()
    with (
        working_for(sample.ours.id, quality.id),
        pytest.raises(IntegrityError, match="finding_verified_by_another_with_a_day"),
        transaction.atomic(),
    ):
        Finding.objects.filter(reference="2026-F03").update(
            verified_on=TODAY, verified_by=person(sample, "[Quality Manager]")
        )


def test_the_owner_records_the_root_cause_and_plan(
    sample: Sample, system: ManagementSystem, safety: User
) -> None:
    """REQ-528. CAMO.A.150(a): root cause, plan; the accepted plan is kept as accepted."""
    finding = system.findings["2026-F05"]
    client = signed_in(safety)
    refused = post(
        client,
        f"/compliance-monitoring/findings/{finding.id}/response/",
        root_cause="Nobody Given the Job of Taking Minutes",
        correction="Outcomes Reconstructed",
        corrective_action_plan="A Different Plan",
    )
    assert "a Changed Plan Is a New Action" in refused.content.decode()
    assert (
        post(
            client,
            f"/compliance-monitoring/findings/{finding.id}/response/",
            root_cause="Minute Taking Not Assigned",
            correction="Outcomes Reconstructed",
            corrective_action_plan=finding.corrective_action_plan,
        ).status_code
        == 302
    )


def test_the_finding_shape_is_shared() -> None:
    """REQ-530. The shape is an abstract record, and the internal finding is one of it."""
    assert findings.FindingRecord._meta.abstract
    assert issubclass(Finding, findings.FindingRecord)
    shape = {field.name for field in findings.FindingRecord._meta.fields}
    assert {
        "reference", "title", "level", "raised_on", "due_on", "owner", "root_cause",
        "correction", "corrective_action_plan", "plan_accepted_on", "submitted_on",
        "verified_on", "verified_by",
    } <= shape  # fmt: skip


def test_the_post_is_named_by_the_approval(sample: Sample, working: None) -> None:
    """REQ-500. CAO.A.100(a) Quality Manager; CAMO.A.305(a)(4) Compliance Monitoring Manager."""
    assert services.compliance_post(sample.ours) == "Quality Manager"


# The record rules, the role matrix and the sidebar (REQ-532, REQ-533)


def test_another_organisations_records_are_not_found(
    sample: Sample, system: ManagementSystem
) -> None:
    """REQ-532, REQ-003. The other organisation sees none of ours, on any page."""
    stranger = signed_in(sample.stranger)
    for path in (
        f"/compliance-monitoring/findings/{system.findings['2026-F05'].id}/",
        f"/compliance-monitoring/audits/{system.audits['Safety Risk Management'].id}/",
    ):
        assert get(stranger, path).status_code == 404
    assert "2026-F05" not in page(stranger, "/compliance-monitoring/")
    with working_for(sample.other.id, sample.stranger.id):
        assert not Hazard.objects.exists() and not Action.objects.exists()


def test_read_only_changes_nothing(sample: Sample, system: ManagementSystem) -> None:
    """REQ-532, REQ-007. Every change is refused to Read Only, and its forms are not shown."""
    reader = signed_in(sample.reader)
    finding = system.findings["2026-F05"]
    for path in (
        f"/compliance-monitoring/findings/{finding.id}/verify/",
        "/compliance-monitoring/cycles/add/",
    ):
        assert post(reader, path).status_code == 403, path
    body = page(reader, f"/compliance-monitoring/findings/{finding.id}/")
    assert "<form" not in body.split("<main", 1)[1].split("</main>", 1)[0]


def test_the_pages_are_in_the_sidebar_for_every_approval(
    sample: Sample, system: ManagementSystem
) -> None:
    """REQ-533. Decision 5: shown to Part-CAO as to Part-CAMO and Part-145."""
    nav = sidebar_of(page(signed_in(sample.reader), "/actions/"))
    for label, address in (
        ("Compliance Monitoring", "/compliance-monitoring/"),
        ("Actions", "/actions/"),
    ):
        assert f'href="{address}"' in nav and label in nav


def test_only_an_actions_owner_can_record_it_done(sample: Sample, system: ManagementSystem) -> None:
    """REQ-520. The register attributes completion to the owner."""
    with working_for(sample.ours.pk, sample.reader.pk):
        action = Action.objects.get(hazard__reference="2026-0004")
    client = signed_in(sample.planner)
    assert "Record It Done" not in page(client, f"/actions/{action.pk}/")
    assert (
        post(client, f"/actions/{action.pk}/done/", on="2026-11-18", note="Checked").status_code
        == 403
    )


def test_only_a_findings_owner_can_change_the_response(
    sample: Sample, system: ManagementSystem
) -> None:
    """REQ-528. Other staff can see the de-identified corrective action, but cannot change it."""
    finding = system.findings["2026-F05"]
    client = signed_in(sample.lucy)
    assert "Root Cause and Plan" not in page(
        client, f"/compliance-monitoring/findings/{finding.pk}/"
    )
    result = post(
        client,
        f"/compliance-monitoring/findings/{finding.pk}/response/",
        root_cause="Plan",
        correction="Change",
        corrective_action_plan=finding.corrective_action_plan,
    )
    assert result.status_code == 403


def test_a_stale_completion_cannot_replace_the_recorded_evidence(
    sample: Sample, system: ManagementSystem, working: None
) -> None:
    action = Action.objects.get(hazard__reference="2026-0004")
    stale = Action.objects.get(pk=action.pk)
    services.record_done(action, on=TODAY, note="First evidence")
    with pytest.raises(services.RefusedError, match="Already Recorded Done"):
        services.record_done(stale, on=TODAY, note="Second evidence")
    action.refresh_from_db()
    assert action.done_note == "First evidence"


def test_a_finding_cannot_be_verified_before_its_completed_action(
    sample: Sample, system: ManagementSystem, working: None
) -> None:
    finding = system.findings["2026-F04"]
    with pytest.raises(services.RefusedError, match="On or After"):
        services.verify_finding(
            finding, by=person(sample, "[Quality Manager]"), on=date(2026, 11, 13)
        )
