"""The Management System of the sample: hazards, actions and compliance monitoring.

Everything here is from design-system/SampleData.md, Management System,
and the Compliance Monitoring, Actions and Hazard Log boards. It is written
through the services the pages use. Nobody is found by a name that anyone
could have changed since: the people are those the sample made, looked up
once, by the names it gave them.
"""

from dataclasses import dataclass
from datetime import date

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.session import working_for
from airworthiness_plus.management_system import services
from airworthiness_plus.management_system.models import (
    Action,
    Audit,
    AuditCycle,
    AuditKind,
    Finding,
    Hazard,
)
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people import services as people_services
from airworthiness_plus.people.models import Person, StaffGroup
from airworthiness_plus.sample.models import Added, Part

ACCOUNTABLE = "[Accountable Manager]"
MANAGER = "[Continuing Airworthiness Manager]"
MAINTENANCE = "[Maintenance Manager]"
QUALITY = "[Quality Manager]"
SAFETY = "[Safety Manager]"
AUDITOR = "[Independent Auditor]"
LUCY = "Lucy Grant"

# The audit programme of the Compliance Monitoring board, cycle 1 December 2025
# to 30 November 2026: area, planned, kind, completed, responsible, auditor.
D = date
P, U = "Planned", "Unannounced"
CONTRACTED = "Contracted Maintenance, [Contracted Maintenance Organisation]"

AUDITS = (
    ("Continuing Airworthiness Management", D(2026, 1, 1), P, D(2026, 1, 21), MANAGER, QUALITY),
    ("Airworthiness Directives", D(2026, 4, 1), P, D(2026, 4, 8), MANAGER, QUALITY),
    ("Records and Technical Logs", D(2026, 6, 1), P, D(2026, 6, 17), MANAGER, QUALITY),
    ("Airworthiness Reviews", D(2026, 7, 1), P, D(2026, 7, 15), MANAGER, QUALITY),
    ("Product Audit, G-BXYZ", D(2026, 8, 1), U, D(2026, 8, 5), MANAGER, QUALITY),
    ("Maintenance Programmes", D(2026, 9, 1), P, D(2026, 9, 2), MANAGER, QUALITY),
    (CONTRACTED, D(2026, 9, 1),
     U, D(2026, 9, 23), MAINTENANCE, QUALITY),
    ("Safety Risk Management", D(2026, 10, 1), P, D(2026, 10, 20), SAFETY, QUALITY),
    ("Staff, Training and Authorisations", D(2026, 11, 26), P, None, ACCOUNTABLE, QUALITY),
    ("Compliance Monitoring System", D(2026, 11, 30), P, None, QUALITY, AUDITOR),
)  # fmt: skip

# The findings of the board, oldest first so they are numbered F01 to F05:
# audit, title, raised, due, owner, root cause, correction, plan, plan accepted,
# verified.
FINDINGS = (
    ("Airworthiness Directives", "Directive Check Sheet Missing a Signature", D(2026, 4, 8),
     D(2026, 7, 8), MANAGER, "Check Sheet Had No Signature Box",
     "Sheet Signed by the Person Who Did the Check", "Check Sheet Redesigned With a Signature Box",
     D(2026, 4, 15), D(2026, 5, 3)),
    ("Records and Technical Logs",
     "Certificate of Release to Service Entered in Records After 30 Days",
     D(2026, 6, 17), D(2026, 9, 17), MANAGER, "Paper Release Held Until the Next Office Visit",
     "Release Entered for G-EJKL", "Releases Scanned in on the Day of Issue",
     D(2026, 6, 24), D(2026, 7, 28)),
    (CONTRACTED,
     "Certificates of Release to Service Sent Late on Three Occasions", D(2026, 9, 23),
     D(2026, 12, 23), QUALITY, "Contract Deadline Not Followed in Practice",
     "Outstanding Releases Obtained for All Three Aircraft",
     "Monthly Contractor Performance Review, Aircraft Held Until the Release Is Received",
     D(2026, 9, 30), None),
    ("Maintenance Programmes",
     "Annual Review of the Maintenance Programme Not Recorded for Two Aircraft",
     D(2026, 9, 2), D(2026, 12, 2), MANAGER, "Review Dates Not Tracked, Relied on Memory",
     "Reviews Carried Out and Recorded for G-BXYZ and G-FMNO",
     "Review Date Added to Every Programme, Alert 30 Days Before", D(2026, 9, 9), None),
    ("Safety Risk Management", "No Minutes Kept for the July Safety Committee Meeting",
     D(2026, 10, 20), D(2027, 1, 20), SAFETY, "Nobody Given the Job of Taking Minutes",
     "Meeting Outcomes Reconstructed and Signed by the Attendees",
     "Minute Taker Named on Every Agenda, Minutes Stored Within 5 Days", D(2026, 10, 27), None),
)  # fmt: skip

# The hazards of the Hazard Log board, oldest first so they are numbered 0001
# to 0007: title, source, raised, controls, now, mitigation, after, owner, due,
# second assessor, last review, next review.
HAZARDS = (
    ("Calibration Overdue on Tooling Used by a Contracted Engineer", "Management of Change",
     D(2026, 1, 20), "Calibration Certificates Checked When the Contract Starts", (2, 2),
     "Ask for Current Calibration Certificates at Every Visit", (2, 1), QUALITY,
     D(2027, 2, 28), SAFETY, D(2026, 9, 30), D(2026, 12, 31)),
    ("Defect Deferred Beyond Its Limit Without Approval", "Safety Survey", D(2026, 3, 3),
     "Deferral Limit Written on the Defect Form", (3, 2),
     "Show a Countdown on Every Deferred Defect, Block Release Once the Limit Passes", (3, 1),
     SAFETY, D(2026, 12, 31), ACCOUNTABLE, D(2026, 9, 30), D(2026, 12, 31)),
    ("Airworthiness Directive Applicability Missed After a Propeller Change",
     "Internal Safety Investigation", D(2026, 4, 9),
     "Directive Applicability Checked at Each Airworthiness Review", (4, 2),
     "Re-Check Directive Applicability Whenever a Component Is Changed", (4, 1), MANAGER,
     D(2027, 1, 15), SAFETY, D(2026, 9, 30), D(2026, 12, 31)),
    ("Emergency Locator Transmitter Battery Replacement Date Not Recorded",
     "Airworthiness Review, G-CDEF", D(2026, 11, 11), "None in Place", (2, 3),
     "Add the Battery Date to the Maintenance Programme as a Recurring Item", (2, 1), LUCY,
     D(2026, 11, 30), SAFETY, D(2026, 11, 11), D(2026, 12, 31)),
    ("Airworthiness Review Certificate Expiry Not Tracked for Syndicate Aircraft", "Hazard Report",
     D(2026, 6, 22), "Planner Keeps a Calendar Reminder", (3, 3),
     "Alert the Owner and the Organisation 60 Days and 30 Days Before Expiry", (3, 1), LUCY,
     D(2026, 11, 30), SAFETY, D(2026, 9, 30), D(2026, 12, 31)),
    ("Contracted Maintenance Organisation Late Sending Certificates of Release to Service",
     "Finding 2026-F03", D(2026, 9, 25), "Contract Sets a Deadline for Sending the Release",
     (2, 4),
     "Review Contractor Performance Monthly, Hold the Aircraft Until the Release Is Received",
     (2, 2), QUALITY, D(2026, 12, 23), None, D(2026, 9, 30), D(2026, 12, 31)),
    ("Hours Carried Forward Incorrectly When Paper Logbook Entries Are Transferred",
     "Safety Report SR-2026-014", D(2026, 11, 4),
     "Second Person Checks the Totals When a Logbook Is Transferred", (3, 4),
     "Import Totals Directly From the Technical Log, Reject Any Entry Where Hours Go Backwards",
     (3, 2), MANAGER, D(2026, 12, 31), None, D(2026, 11, 4), D(2026, 12, 18)),
)  # fmt: skip


@dataclass(frozen=True)
class ManagementSystem:
    """What the sample's Management System holds, by the references the boards give."""

    hazards: dict[str, Hazard]
    findings: dict[str, Finding]
    audits: dict[str, Audit]


def _sample_people(ours: Organisation, by: User) -> dict[str, Person]:
    from airworthiness_plus.sample.build import SIGN_INS

    people = {}
    rows = Person.objects.filter(organisation=ours, left_on__isnull=True)
    for name, role in (
        (ACCOUNTABLE, "Accountable Manager"),
        (MANAGER, "Continuing Airworthiness Manager"),
        (MAINTENANCE, "Maintenance Manager"),
        (AUDITOR, "Auditor"),
        (LUCY, "Airworthiness Review Staff"),
        (SAFETY, "Safety Manager"),
    ):
        if name == ACCOUNTABLE:
            matches = rows.filter(user=by, role=role)
        elif name in SIGN_INS:
            matches = rows.filter(user__username=SIGN_INS[name], role=role)
        else:
            matches = rows.filter(full_name=name, role=role)
        if matches.count() == 1:
            people[name] = matches.get()
    quality = rows.filter(full_name=QUALITY, role="Quality Manager") | rows.filter(
        full_name="[Compliance Monitoring Manager]", role="Compliance Monitoring Manager"
    )
    if quality.count() == 1:
        people[QUALITY] = quality.get()
    return people


def add_management_system(
    ours: Organisation, by: User, *, people: dict[str, Person] | None = None
) -> ManagementSystem:
    """Add the sample's Management System to the organisation, as ``by``."""
    with working_for(ours.id, by.id):
        if people is None:
            people = _sample_people(ours, by)
        accountable = people[ACCOUNTABLE]
        if SAFETY not in people:
            people[SAFETY] = people_services.add_person(
                organisation=ours,
                full_name=SAFETY,
                role="Safety Manager",
                staff_group=StaffGroup.MANAGEMENT,
                reports_to=accountable,
            )
        cycle = services.add_cycle(
            organisation=ours, starts_on=date(2025, 12, 1), ends_on=date(2026, 11, 30)
        )
        audits = {}
        for area, planned, kind, completed, responsible, auditor in AUDITS:
            audit = services.plan_audit(
                cycle=cycle,
                area=area,
                planned_on=planned,
                kind=AuditKind(kind),
                auditor=people[auditor],
                responsible=people[responsible],
            )
            if completed is not None:
                services.complete_audit(audit, completed_on=completed, report=f"{area}: Sampled")
            audits[area] = audit
        found = {}
        for area, title, raised, due, owner, cause, correction, plan, accepted, _ in FINDINGS:
            finding = services.raise_finding(
                audit=audits[area],
                title=title,
                level="Level 2",
                raised_on=raised,
                due_on=due,
                owner=people[owner],
            )
            services.record_response(
                finding, root_cause=cause, correction=correction, corrective_action_plan=plan
            )
            services.accept_plan(finding, on=accepted)
            found[finding.reference] = finding
        hazards = {}
        for (title, source, raised, controls, now, mitigation, after, owner, due, second,
             last, following) in HAZARDS:  # fmt: skip
            hazard = services.add_hazard(
                organisation=ours,
                title=title,
                source=source,
                raised_on=raised,
                existing_controls=controls,
                severity_now=now[0],
                likelihood_now=now[1],
                further_mitigation=mitigation,
                severity_after=after[0],
                likelihood_after=after[1],
                owner=people[owner],
                due_on=due,
                assessed_by=people[owner],
                next_review_on=following,
            )
            if last != raised:
                services.record_review(hazard, reviewed_on=last, next_review_on=following)
            if second is not None:
                services.record_second_assessment(hazard, by=people[second], on=last)
            linked = found["2026-F03"] if hazard.reference == "2026-0006" else None
            services.add_action(
                organisation=ours,
                text=mitigation,
                owner=people[owner],
                due_on=due,
                hazard=hazard,
                finding=linked,
            )
            hazards[hazard.reference] = hazard
        for reference in ("2026-F04", "2026-F05"):
            finding = found[reference]
            action = services.add_action(
                organisation=ours,
                text=finding.corrective_action_plan,
                owner=finding.owner,
                due_on=finding.due_on,
                finding=finding,
            )
            if reference == "2026-F04":
                services.record_done(
                    action, on=date(2026, 11, 14), note="Review Dates Added to Every Programme"
                )
                finding.refresh_from_db()
        quality = people[QUALITY]
        for (_, _, _, _, _, _, _, _, _, verified), reference in zip(
            FINDINGS, sorted(found), strict=True
        ):
            if verified is not None:
                services.verify_finding(found[reference], by=quality, on=verified)
    return ManagementSystem(hazards, found, audits)


def top_up(ours: Organisation, by: User) -> None:
    """Add the fictitious board records once on both new and existing sample sites."""
    with working_for(ours.id, by.id):
        Organisation.objects.select_for_update().get(pk=ours.pk)
        from airworthiness_plus.sample.top_up import aircraft_of_the_sample

        if Added.objects.filter(organisation=ours, part=Part.MANAGEMENT).exists():
            return
        if any(
            model.objects.filter(organisation=ours).exists()
            for model in (AuditCycle, Hazard, Action)
        ):
            return
        # The product audit and two findings identify these specific aircraft.
        if not {"G-BXYZ", "G-EJKL", "G-FMNO"} <= aircraft_of_the_sample(ours).keys():
            return
        people = _sample_people(ours, by)
        if not {ACCOUNTABLE, MANAGER, MAINTENANCE, AUDITOR, LUCY, QUALITY} <= people.keys():
            return
        if (
            SAFETY not in people
            and Person.objects.filter(organisation=ours, full_name=SAFETY).exists()
        ):
            return
        add_management_system(ours, by, people=people)
        Added.objects.create(organisation=ours, part=Part.MANAGEMENT)
