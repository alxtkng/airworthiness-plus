"""What Help says: one entry for each item of the sidebar, and the limits behind alerts.

REQ-660 to REQ-665. The Help board of the canvas (``canvas/Guide.dc.html``)
gives the shape. Its references are corrected from the record, never taken
from the board: ``design-system/Decisions.md`` (Regulation Facts) and the
code. Each correction is kept with the entry, so the page can list it.

``ENTRIES`` holds one entry for each item of ``navigation.BOARD``, tied to
it by the item's label. ``tests/test_help.py`` fails if an item has no
entry, if an entry has no item, or if an entry still says Not Yet Built
once its item has a page. A phase that builds an item rewrites its entry
from what it built, sets ``not_yet_built`` to ``False`` and clears
``comes_with``. Who an item shows for, its section and its views are not
written here: they are read from ``BOARD`` and the role matrix.

``TIME_LIMITS`` are the limits behind alerts. Every number is read, when
the page is made, from the constant or the organisation's setting the
system works with, so Help and the system cannot differ. A limit the
system does not yet hold has no number here: it says To Be Confirmed when
the phase that builds it lands.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from airworthiness_plus.aircraft import views as aircraft_views
from airworthiness_plus.interface import formatting, navigation
from airworthiness_plus.logistics.models import ItemClass
from airworthiness_plus.management_system import occurrences
from airworthiness_plus.management_system import services as monitoring
from airworthiness_plus.organisations import changes, configuration
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.oversight import services as oversight
from airworthiness_plus.programme import due
from airworthiness_plus.reviews.forms import ExtensionForm
from airworthiness_plus.training import services as training
from airworthiness_plus.training.models import Subject
from airworthiness_rules import (
    acceptance,
    components,
    contracts,
    defects,
    intervals,
    maintenance_experience,
    personnel,
    programme,
    records,
    review,
)
from airworthiness_rules.intervals import Unit

NO_PHASE = "No Phase of the Canvas Build"

REGULATION_FACTS = "Regulation Facts, Decisions.md"


@dataclass(frozen=True)
class Correction:
    """What the Help board gives, and what the record says in its place."""

    board: str
    record: str


@dataclass(frozen=True)
class Entry:
    """Help for one item of the sidebar, tied to it by ``item``, the item's label.

    ``not_yet_built`` marks an entry written from the board, the brief and
    Decisions.md before its page exists; ``comes_with`` names the phase that
    builds it.
    """

    item: str
    holds: str
    point: str
    not_yet_built: bool = False
    comes_with: str = ""
    corrections: tuple[Correction, ...] = ()


def unmatched(entries: Iterable[Entry]) -> tuple[set[str], set[str]]:
    """Return the items of ``BOARD`` with no entry, and the entries with no item."""
    items = {item.label for group in navigation.BOARD for item in group.items}
    labels = {entry.item for entry in entries}
    return items - labels, labels - items


ENTRIES: tuple[Entry, ...] = (
    Entry(
        "Dashboard",
        "What Falls Due Across the Organisation, One Panel for Each Section, Each Row "
        "Read From the Page That Owns It",
        "None: Each Row Carries the Point of the Rule Behind It",
    ),
    Entry(
        "Aircraft",
        "Each Aircraft, Its Status and Next Due, Hours and Cycles, Airworthiness Reviews "
        "and Their Certificates, and Transfers In and Out",
        "ML.A.901, ML.A.903; ML.A.307 for Transfers",
        corrections=(
            Correction(
                "ML.A.901, ML.A.903",
                f"ML.A.307 Added for the Transfer of Records, as {REGULATION_FACTS} Records It",
            ),
        ),
    ),
    Entry(
        "Defects",
        "Open and Deferred Defects With Their Deferral Limits, and Repeat Defects With the "
        "Action Taken",
        "ML.A.403",
    ),
    Entry(
        "Maintenance Programmes",
        "The Programme of Each Aircraft, Its Tasks and Their Next Due, Departures From the "
        "Manufacturer's Instructions, and the Annual Review",
        "ML.A.302",
    ),
    Entry(
        "Aircraft Configuration",
        "Components and Life Limits, Airworthiness Directives, Modifications and Repairs, "
        "and Weight and Balance",
        "ML.A.503, ML.A.303, ML.A.304, ML.A.305(d)",
        corrections=(
            Correction(
                "ML.A.503, ML.A.304",
                "ML.A.303 Added for Airworthiness Directives and ML.A.305(d) for the Mass and "
                f"Balance Report, as {REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Release to Service",
        "Certificates of Release to Service, Whether Each Reached the Records in Time, and "
        "Who May Release",
        "ML.A.801, ML.A.305(a)",
        corrections=(
            Correction(
                "Owner, Part-CAO, Part-145. ML.A.801, ML.A.305",
                "Part-CAO and Part-145 Hold the Sidebar Item. ML.A.305(a) Covers Entry of "
                "the Certificate in the Records",
            ),
        ),
    ),
    Entry(
        "Contracts",
        "Continuing Airworthiness Management Contracts With Owners, and the Work Orders "
        "Placed Under Them",
        "Appendix I to Part-ML; CAO.A.055(b) for the Written Work Order",
        corrections=(
            Correction(
                "Appendix I to Part-ML",
                f"CAO.A.055(b) Added for the Written Work Order, as {REGULATION_FACTS} Records It",
            ),
        ),
    ),
    Entry(
        "Hazard Log",
        "Hazards, Their Assessment Before and After Mitigation, and the Mitigation",
        "CAMO.A.200(a)(3), 145.A.200(a)(3). Part-CAO Has No Such Point: Shown to It by "
        "Decision 5 of the Canvas Build",
        corrections=(
            Correction(
                "CAMO.A.200, 145.A.200; Shown for Part-CAMO and Part-145",
                "Point (a)(3), Read in the UK Text on 29 November 2026; Shown for Part-CAO "
                "as Well, Decision 5",
            ),
        ),
    ),
    Entry(
        "Safety Reports",
        "Confidential Internal Safety Reports From Staff, How Each Was Assessed, and "
        "Feedback to the Reporter",
        "CAMO.A.202, 145.A.202. Part-CAO Has No Such Point: Shown to It by Decision 5 of "
        "the Canvas Build",
        corrections=(
            Correction(
                "Shown for Part-CAMO and Part-145",
                "Shown for Part-CAO as Well, Decision 5",
            ),
        ),
    ),
    Entry(
        "Occurrence Reports",
        "Reports Sent Outside the Organisation, the Reporting Deadline and the Follow-Up Report",
        "ML.A.202, M.A.202; CAMO.A.160 and 145.A.60 for the Organisation",
        corrections=(
            Correction(
                "ML.A.202, M.A.202",
                "CAMO.A.160 and 145.A.60 Added, Read in the UK Text on 29 November 2026",
            ),
        ),
    ),
    Entry(
        "Compliance Monitoring",
        "The Audit Programme and Its Findings, Each With Root Cause, Corrective Action and "
        "Verification, at Level 1 or Level 2",
        "CAO.A.100, CAMO.A.200(a)(6), 145.A.200(a)(6)",
        corrections=(
            Correction(
                "CAO.A.100, CAMO.A.200",
                "Point (a)(6), the Compliance Monitoring Function, and 145.A.200(a)(6) for "
                "Part-145, Read in the UK Text on 29 November 2026",
            ),
        ),
    ),
    Entry(
        "Actions",
        "One List of Actions From Hazards and From Findings",
        "CAO.A.100, CAO.A.115",
        corrections=(
            Correction(
                "CAO.A.100",
                "CAO.A.115, Findings, Added, Read in the UK Text on 29 November 2026",
            ),
        ),
    ),
    Entry(
        "Work Packages",
        "Packages of Work Cards Against a Work Order, Critical Tasks and Their Independent "
        "Inspection, and Release",
        "CAO.A.055, CAO.A.060, 145.A.48(c), ML.A.801",
        corrections=(
            Correction(
                "CAO.A.070",
                "CAO.A.070 Is the Component Certificate of Release to Service. The Points the "
                "Build Uses Are CAO.A.055, CAO.A.060, 145.A.48(c) and ML.A.801 (Decisions.md, "
                "Phase 3 Planning)",
            ),
        ),
    ),
    Entry(
        "Staffing and Capacity",
        "The Staffing Plan, Load and Capacity, the Staff Roster With Handovers, and Dispatch",
        "CAO.A.035(d), CAMO.A.305(d), 145.A.30(d), AMC1 145.A.30(d), 145.A.47",
        corrections=(
            Correction(
                "145.A.30, Under the Name Manhours and Capacity",
                "Named Staffing and Capacity by Alex King on 27 November 2026, With the Points "
                f"of Each Approval, as {REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Goods In",
        "Each Item Received, Through Receiving Inspection, to Stores, Return or Quarantine",
        "CAO.A.050(c), M.A.501(a), 145.A.42(a); CAP 3037 as Guidance",
        corrections=(
            Correction(
                "CAP 3037",
                "CAP 3037 Informs the Checks; the Points Are CAO.A.050(c), M.A.501(a) and "
                f"145.A.42(a), as {REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Stores",
        "Stock by Class and Location, Shelf Life, Reservations Against Work Packages, Every "
        "Issue, and Items Placed in Quarantine",
        "ML.A.504, CAO.A.030(b), AMC1 CAO.A.030 Point (n)",
        corrections=(
            Correction(
                "ML.A.504",
                f"CAO.A.030(b) and AMC1 CAO.A.030 Point (n) Added, as {REGULATION_FACTS} "
                "Records Them",
            ),
        ),
    ),
    Entry(
        "Tools and Equipment",
        "Every Tool, Its Control and Next Due, Issue and Return, Calibration and Service Providers",
        "145.A.40(a), (b); CAO.A.050(a), (b)",
        corrections=(
            Correction(
                "145.A.40",
                f"CAO.A.050(a) and (b) Added for Part-CAO, as {REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Suppliers",
        "Approved Suppliers and Subcontractors, and Their Evaluation",
        "AMC1 145.A.42(b)(i), GM3 145.A.42(b)(i); CAO.A.050",
        corrections=(
            Correction(
                "145.A.42, CAO.A.050",
                "Supplier Evaluation Is AMC1 and GM3 145.A.42(b)(i) (Decisions.md, Phase 4 "
                "Logistics)",
            ),
        ),
    ),
    Entry(
        "Staff",
        "Everyone, Employed or Contracted, With Role, Licence and Recurrent Training, the "
        "Organisation Chart, and Former Staff With How Long Their Records Are Kept",
        "CAO.A.035(e), CAMO.A.220, 145.A.55, CAO.A.045(e)",
        corrections=(
            Correction(
                "CAO.A.040",
                "CAO.A.040 Is Certifying Staff, Under Authorisations. Staff Records Are "
                f"CAO.A.035(e), CAMO.A.220 and 145.A.55, as {REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Authorisations",
        "Authorisations of Certifying Staff and Airworthiness Review Staff, With Scope, "
        "Validity and Recency",
        "CAO.A.040, CAO.A.045, 66.A.20(b), 145.A.35, CAMO.A.310",
        corrections=(
            Correction(
                "145.A.35, CAO.A.045",
                "CAO.A.040 and 66.A.20(b) Added for Certifying Staff, and CAMO.A.310 for the "
                f"Review Staff of a Part-CAMO, as {REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Recurrent Training",
        "Training Repeated on a Cycle for Each Person: Human Factors, Electrical Wiring "
        "Interconnection System, Fuel Tank Safety and Continuation Training, With Due Dates",
        "145.A.30(e), 145.A.35(d)",
        corrections=(
            Correction(
                "145.A.30(e)",
                f"145.A.35(d) Added for Recurrent Training of Certifying Staff, as "
                f"{REGULATION_FACTS} Records It",
            ),
        ),
    ),
    Entry(
        "Aircraft Maintenance Licence",
        "Basic Examinations, the Experience Logbook, Type Training and On the Job Training",
        "66.A.25, 66.A.30, 66.A.45, Appendices II and III to Part-66",
        corrections=(
            Correction(
                "Part-66",
                f"The Points of Each View, as {REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Competency Assessments",
        "Assessments of Knowledge, Performance, Ability and Behaviours, Their Effect on "
        "Authorisation, Support Measures and Triggers, and the Assessment Form",
        "145.A.30(e), CAO.A.035(e)",
        corrections=(
            Correction(
                "145.A.30(e)",
                "CAO.A.035(e) Added: the Organisation Assesses and Records the Qualification "
                f"of All Personnel, as {REGULATION_FACTS} Records It",
            ),
        ),
    ),
    Entry(
        "Manuals and Procedures",
        "The Register of Controlled Documents, With Revision, Owner and Next Review, "
        "Including the Combined Airworthiness Exposition",
        "CAO.A.025, AMC1 CAO.A.025",
        corrections=(
            Correction("CAO.A.025", "AMC1 CAO.A.025 Added for the Layout of the Exposition"),
        ),
    ),
    Entry(
        "Maintenance Data",
        "The Maintenance Data Held, Its Revisions and Amendment Checks, and the Status of "
        "Customer-Supplied Data and Data Queries With Their Correspondence",
        "ML.A.401, 145.A.45, CAO.A.055",
    ),
    Entry(
        "Revisions",
        "Revisions in Progress and Issued, and What Changed",
        "CAO.A.025",
    ),
    Entry(
        "Required Reading",
        "Documents and Notices Assigned to Staff, and Who Has Acknowledged Them",
        "AMC2 CAO.A.025 Point (a), Familiarity With Relevant Exposition Sections. "
        "GM1 145.A.200(a)(4), Safety Promotion",
        corrections=(
            Correction(
                "GM1 145.A.200(a)(4)",
                "Guidance on Sharing Safety Information. AMC2 CAO.A.025 Point (a) Added for "
                "Familiarity With Relevant Exposition Sections. Acknowledgement Is Our Procedure",
            ),
        ),
    ),
    Entry(
        "Notices",
        "Safety and Quality Notices to Staff",
        "GM1 145.A.200(a)(4), Safety Promotion",
        corrections=(
            Correction(
                "GM1 145.A.200(a)(4)",
                "Guidance on Sharing Safety Information. Staff Notices Are Our Procedure",
            ),
        ),
    ),
    Entry(
        "Approval and Scope",
        "The Organisation Record, Its Approval Certificate, Privileges and Scope of Work, "
        "and the Written Approval to Keep Records in the System",
        "CAO.A.020, CAO.A.095, CAMO.A.125, 145.A.75",
        corrections=(
            Correction(
                "CAO.A.020",
                "CAO.A.095, CAMO.A.125 and 145.A.75 Added for the Privileges, as "
                f"{REGULATION_FACTS} Records Them",
            ),
        ),
    ),
    Entry(
        "Changes",
        "Changes to the Approval, and Whether the Civil Aviation Authority Was Told in Time",
        "CAO.A.105, CAMO.A.130, 145.A.85",
        corrections=(
            Correction(
                "CAO.A.105",
                "CAMO.A.130 and 145.A.85 Added, Read in the UK Text on 29 November 2026",
            ),
        ),
    ),
    Entry(
        "Oversight",
        "The Civil Aviation Authority's Audits of the Organisation and Their Findings",
        "CAO.B.055, CAO.B.060, CAMO.B.305, CAMO.B.350, 145.B.305, 145.B.350",
        corrections=(
            Correction(
                "CAO.B.055",
                "The Findings Points and the Part-CAMO and Part-145 Oversight Programmes "
                "Added, Read in the UK Text on 29 November 2026",
            ),
        ),
    ),
    Entry(
        "Records",
        "Import of Existing Records With Their Verification, the Records Export, and the "
        "Problem Log",
        "CAP 562 Leaflet C-90",
    ),
    Entry(
        "Users",
        "The Sign-Ins of the Organisation, Their Roles, and the Access Log",
        "CAP 562 Leaflet C-90: Write Access by Role",
    ),
    Entry(
        "Marketplace",
        "Approved Organisations From the Civil Aviation Authority Lists, by Legal Entity, to "
        "Send an Enquiry or Add as a Supplier",
        "None: Ours, Decision 8 of the Canvas Build",
        corrections=(Correction("No Point Given", "Ours, Decision 8 of the Canvas Build"),),
    ),
    Entry(
        "Enquiries and Quotes",
        "Requests for Work With a Reply Deadline, Priced Quotes, and an Accepted Quote as "
        "the Written Work Order",
        "CAO.A.055(b)",
    ),
    Entry(
        "Customers",
        "One Record for Each Owner or Operator, With Their Aircraft",
        "Appendix I to Part-ML",
    ),
    Entry(
        "Invoices",
        "Invoices for Released Work and Contract Fees, and What Is Unpaid",
        "None: Ours, Decision 7 of the Canvas Build",
    ),
    Entry(
        "Settings",
        "The Organisation's Details, Approvals Held, Deferral Limits, Alert Lead Times and "
        "Reweigh Threshold, and the Rules of Planning",
        "None: Each Is the Organisation's Own, Shown Beside the Point It Serves",
    ),
    Entry(
        "Modification and Repair Designs",
        "Design Revisions, Applicability, Internal Acceptance and "
        "Evidence of Submission to the Authority",
        "CAMO.A.315(b)(3), ML.A.304; CAP 2153 1.9",
    ),
    Entry(
        "Concessions",
        "Concession Requests, Validation, Authority Decisions, Granted "
        "Conditions and Compliance Follow-Up",
        "AMC1 145.A.70(a); CAP 2375 3.16",
    ),
    Entry(
        "External Working Teams",
        "Agreements With External Teams, Oversight, Concurrent Work and Responsibility for Release",
        "145.A.47(d), GM1 145.A.47(d), GM2 145.A.205; CAP 2375 3.18",
    ),
    Entry(
        "Procedures by Approval",
        "Exposition Chapters for Each Approval, With Supporting Pages and Procedures "
        "Covered by Exposition Text",
        "AMC1 CAMO.A.300, AMC1 145.A.70(a); CAP 2153, CAP 2375",
    ),
    Entry(
        "Data Inaccuracy Reports",
        "Maintenance Data Problems, Notification to the Author and Clarification Received",
        "145.A.45(c), AMC1 145.A.45(c); CAP 2375 2.27",
    ),
    Entry(
        "Help",
        "What Each Item of the Sidebar Holds, Who It Shows For, Its Point, the Status Marks, "
        "the Time Limits Behind Alerts and the Competency Assessment Scale",
        "None",
    ),
)


class Source(StrEnum):
    """Where a time limit comes from."""

    REGULATION = "The Regulation's, Held in Airworthiness+"
    SETTING = "The Organisation's Setting, Changed in Settings"
    TRAINING = "The Organisation's Setting, Changed in Recurrent Training"
    OURS = "Ours, Not the Regulation's, Held in Airworthiness+"
    TO_BE_CONFIRMED = "Not Yet in Airworthiness+"


@dataclass(frozen=True)
class TimeLimit:
    """One limit behind an alert. ``limit`` writes it from what the system holds."""

    rule: str
    point: str
    source: Source
    limit: Callable[[Organisation], str] | None = None
    lands_with: str = ""
    corrections: tuple[Correction, ...] = ()

    def says(self, organisation: Organisation) -> str:
        """Write the limit as the system holds it, or say when it will be confirmed."""
        if self.limit is None and self.lands_with == NO_PHASE:
            return f"To Be Confirmed: {NO_PHASE} Holds It Yet"
        if self.limit is None:
            return f"To Be Confirmed When {self.lands_with}, Lands"
        return self.limit(organisation)


def _days(value: int) -> str:
    return formatting.amount(Unit.CALENDAR, value)


def _months(value: int) -> str:
    return f"{value} Month" if value == 1 else f"{value} Months"


def _years(value: int) -> str:
    return f"{value} Year" if value == 1 else f"{value} Years"


def _times(value: int) -> str:
    return {1: "Once", 2: "Twice"}.get(value, f"{value} Times")


def _hours(value: Decimal | None) -> str:
    return formatting.amount(Unit.HOURS, value) if value is not None else ""


# Each limit below reads its module's constant when the page is made, so that
# a change in the rules changes Help with it.


def _release(_: Organisation) -> str:
    return f"Within {_days(records.RELEASE_RECORD_DAYS)} of Completion"


def _pilot_owner(_: Organisation) -> str:
    return f"Within {_days(programme.PILOT_OWNER_NOTIFICATION_DAYS)} of the Task"


def _validity(_: Organisation) -> str:
    conditions = ". ".join(str(field.label) for field in ExtensionForm.base_fields.values())
    return (
        f"{_years(review.VALIDITY_YEARS)}, Extended at Most "
        f"{_times(review.MAX_CONSECUTIVE_EXTENSIONS)} in a Row by "
        f"{_years(review.VALIDITY_YEARS)} Each. The Appropriately Approved Organisation "
        f"Confirms All Three Conditions. {conditions}"
    )


def _early_extension(_: Organisation) -> str:
    return f"Up to {_days(review.EXTENSION_ANTICIPATION_DAYS)} Before Expiry, Keeping the Pattern"


def _early_review(_: Organisation) -> str:
    return f"Up to {_days(review.REVIEW_ANTICIPATION_DAYS)} Before Expiry, Keeping the Pattern"


def _copy(_: Organisation) -> str:
    return f"Within {_days(review.COPY_TO_AUTHORITY_DAYS)} of Issue or Extension"


def _review_recency(_: Organisation) -> str:
    return (
        f"{_months(review.RECENCY_INVOLVEMENT_MONTHS)} of Continuing Airworthiness "
        f"Management in Every {_months(review.INVOLVEMENT_WINDOW_MONTHS)}, or a Review in the Last "
        f"{_months(review.RECENCY_REVIEW_MONTHS)}"
    )


def _certifying_experience(_: Organisation) -> str:
    return (
        f"{_months(maintenance_experience.STANDARD_MONTHS)}, or "
        f"{_days(int(maintenance_experience.STANDARD_DAYS))}, of Maintenance Experience in "
        f"{_years(maintenance_experience.WINDOW_YEARS)}. At Most "
        f"{_days(int(maintenance_experience.SUBSTITUTE_LIMIT))} From "
        "Related Training, Technical Support or Planning"
    )


def _minimum_inspection(_: Organisation) -> str:
    interval = intervals.MINIMUM_INSPECTION_PROGRAMME_INTERVAL
    tolerance = intervals.MINIMUM_INSPECTION_PROGRAMME_TOLERANCE
    sailplane = intervals.MINIMUM_INSPECTION_PROGRAMME_INTERVAL_SAILPLANE
    sailplane_tolerance = intervals.MINIMUM_INSPECTION_PROGRAMME_TOLERANCE_SAILPLANE
    return (
        f"Every {_months(interval.months or 0)} or {_hours(interval.hours)}, Whichever "
        f"First, Tolerance {_months(tolerance.months or 0)} or {_hours(tolerance.hours)}; "
        f"Sailplanes Every {_months(sailplane.months or 0)}, Tolerance "
        f"{_months(sailplane_tolerance.months or 0)}"
    )


def _programme_review(_: Organisation) -> str:
    return f"At Least Every {_months(programme.PROGRAMME_REVIEW_MONTHS)}"


def _contract_ended(_: Organisation) -> str:
    return (
        "The Owner Tells the Civil Aviation Authority Within "
        f"{_days(contracts.OWNER_NOTICE_DAYS)} From the Day It Ended"
    )


def _review_staff_records(_: Organisation) -> str:
    return f"Kept {_years(personnel.REVIEW_STAFF_YEARS)} After the Person Leaves"


def _personnel_records(_: Organisation) -> str:
    return f"Kept {_years(personnel.PERSONNEL_YEARS)} After the Person Leaves"


def _component_classes(_: Organisation) -> str:
    return ", ".join(str(label) for label in ItemClass.labels)


def _due_soon_days(organisation: Organisation) -> str:
    return _days(due.thresholds_of(organisation).days)


def _due_soon_hours(organisation: Organisation) -> str:
    return formatting.amount(Unit.HOURS, due.thresholds_of(organisation).hours)


def _due_soon_cycles(organisation: Organisation) -> str:
    return formatting.amount(Unit.CYCLES, due.thresholds_of(organisation).cycles)


def _review_alert(organisation: Organisation) -> str:
    if organisation.review_alert_days is None:
        return "Off"
    return _days(due.certificate_thresholds(organisation).days)


def _deferral(index: int) -> Callable[[Organisation], str]:
    def limit(organisation: Organisation) -> str:
        return configuration.deferral_lines(organisation)[index].limit

    return limit


def _fleet_window(_: Organisation) -> str:
    return f"Due in {_days(aircraft_views.DUE_WITHIN_DAYS)}"


def _components_window(_: Organisation) -> str:
    return f"Due in {_months(components.DUE_WITHIN_MONTHS)}"


def _repeat(_: Organisation) -> str:
    return (
        f"{defects.REPEAT_AT} of the Same Defect on One Type in "
        f"{_months(defects.REPEAT_MONTHS)} Is a Repeat; {defects.WATCH_AT} Are Watched"
    )


def _parallel_run(_: Organisation) -> str:
    return f"{_months(acceptance.PARALLEL_RUN_MONTHS)} Beside the Existing Records"


TIME_LIMITS: tuple[TimeLimit, ...] = (
    TimeLimit("Due Soon, Calendar Limits", "None", Source.SETTING, _due_soon_days),
    TimeLimit("Due Soon, Hours", "None", Source.SETTING, _due_soon_hours),
    TimeLimit("Due Soon, Cycles", "None", Source.SETTING, _due_soon_cycles),
    TimeLimit(
        "Earlier Alert for Review Certificates",
        "None",
        Source.SETTING,
        _review_alert,
        corrections=(
            Correction(
                "Alerts at 60 and 30 Days",
                "One Earlier Alert the Organisation May Turn On, Decision 4 of the Canvas Build",
            ),
        ),
    ),
    TimeLimit(
        "Deferred Defect, Pilot-in-Command, Non-Required Equipment",
        "ML.A.403(b)(1), (c)",
        Source.SETTING,
        _deferral(0),
    ),
    TimeLimit(
        "Deferred Defect, Pilot-in-Command, Minimum Equipment List",
        "ML.A.403(b)(2)",
        Source.SETTING,
        _deferral(1),
    ),
    TimeLimit(
        "Deferred Defect, Pilot-in-Command, With Agreement",
        "ML.A.403(b)(3), (c)",
        Source.SETTING,
        _deferral(2),
    ),
    TimeLimit(
        "Deferred Defect, Certifying Staff",
        "ML.A.403(b)(4), (c)",
        Source.SETTING,
        _deferral(3),
    ),
    TimeLimit(
        "Certificate of Release to Service in the Records",
        "ML.A.305(a)",
        Source.REGULATION,
        _release,
        corrections=(Correction("ML.A.305, M.A.305", f"ML.A.305(a), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Pilot-Owner Tells the Contracted Organisation",
        "Appendices I and II to Part-ML",
        Source.REGULATION,
        _pilot_owner,
        corrections=(
            Correction(
                "Appendix I to Part-ML",
                "Appendices I and II to Part-ML, as the Rule Held in Airworthiness+ Gives Them",
            ),
        ),
    ),
    TimeLimit(
        "Airworthiness Review Certificate Validity",
        "ML.A.901(a), (c)",
        Source.REGULATION,
        _validity,
        corrections=(
            Correction(
                "Extendable Twice by 1 Year in a Controlled Environment",
                f"An Appropriately Approved Organisation Confirms Every Condition of ML.A.901(c), "
                f"{REGULATION_FACTS}",
            ),
        ),
    ),
    TimeLimit(
        "Early Extension",
        "ML.A.901(d)",
        Source.REGULATION,
        _early_extension,
        corrections=(Correction("Not on the Board", f"ML.A.901(d), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Early Airworthiness Review",
        "ML.A.903(d)",
        Source.REGULATION,
        _early_review,
        corrections=(Correction("ML.A.901", f"ML.A.903(d), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Copy of the Review Certificate to the Civil Aviation Authority",
        "ML.A.903(f)",
        Source.REGULATION,
        _copy,
        corrections=(Correction("ML.A.904, Appendix I", f"ML.A.903(f), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Airworthiness Review Staff Recency",
        "CAO.A.045(c), AMC1 CAO.A.045(c); CAMO.A.310(d), AMC1 CAMO.A.310(d) for Part-CAMO",
        Source.REGULATION,
        _review_recency,
        corrections=(
            Correction(
                "CAO.A.045, CAMO.A.305",
                "For Part-CAMO the Two Routes Are in CAMO.A.310(d) and Its AMC, Not CAMO.A.305, "
                f"{REGULATION_FACTS}",
            ),
        ),
    ),
    TimeLimit(
        "Lapsed Airworthiness Review Staff",
        "AMC1 CAO.A.045(d)",
        Source.REGULATION,
        lambda _: "Restored by a Review Under Supervision",
        corrections=(Correction("AMC CAO.A.045", f"AMC1 CAO.A.045(d), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Certifying Staff Experience",
        "66.A.20(b)(2), AMC 66.A.20(b)(2), CAO.A.040(a), 145.A.35(c)",
        Source.REGULATION,
        _certifying_experience,
        corrections=(
            Correction(
                "Licence Valid, 6 Months or 100 Days of Experience in 2 Years, Recurrent "
                "Training in 2 Years; CAO.A.040, 66.A.20(b), 145.A.35",
                "The 100 Days Are in AMC 66.A.20(b)(2); Licence Validity and Recurrent Training "
                f"Are Part-145 Points, 145.A.35(b) and (d), Not CAO.A.040, {REGULATION_FACTS}",
            ),
        ),
    ),
    TimeLimit(
        "Recurrent Training of Certifying Staff",
        "145.A.35(d)",
        Source.TRAINING,
        lambda org: training.settings_of(org)[Subject.CONTINUATION].then_text,
    ),
    TimeLimit(
        "Minimum Inspection Programme",
        "ML.A.302(d)(1)(a), (b); AMC1 ML.A.302(d)",
        Source.REGULATION,
        _minimum_inspection,
        corrections=(Correction("AMC ML.A.302", f"ML.A.302(d)(1)(a), (b), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Maintenance Programme Review",
        "ML.A.302(c)(9)",
        Source.REGULATION,
        _programme_review,
        corrections=(Correction("ML.A.302", f"ML.A.302(c)(9), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Contract Ended for Non-Compliance",
        "Appendix I to Part-ML",
        Source.REGULATION,
        _contract_ended,
    ),
    TimeLimit(
        "Airworthiness Review Staff Records",
        "CAO.A.045(e)",
        Source.REGULATION,
        _review_staff_records,
    ),
    TimeLimit(
        "Personnel Records, Part-CAMO and Part-145",
        "CAMO.A.220, 145.A.55",
        Source.REGULATION,
        _personnel_records,
        corrections=(Correction("Not on the Board", f"CAMO.A.220, 145.A.55, {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Maintenance Records Retention",
        "ML.A.305(h)",
        Source.TO_BE_CONFIRMED,
        lands_with=NO_PHASE,
        corrections=(Correction("ML.A.305", f"ML.A.305(h), {REGULATION_FACTS}"),),
    ),
    TimeLimit(
        "Component Classes",
        "M.A.501(a), 145.A.42(a)",
        Source.REGULATION,
        _component_classes,
        corrections=(
            Correction(
                "M.A.501, ML.A.501, 145.A.42",
                "ML.A.501 Does Not List the Classes; It Sets the Conditions for Fitting, "
                f"{REGULATION_FACTS}",
            ),
        ),
    ),
    TimeLimit(
        "Unsalvageable Items",
        "ML.A.504(c) to (e), AMC1 CAO.A.030 Point (n)",
        Source.REGULATION,
        lambda _: (
            "Secure Area, Mutilated, or Responsibility Transferred for Training or Research, "
            "With a Named Person Responsible"
        ),
        corrections=(
            Correction(
                "ML.A.504, AMC1 CAO.A.030(n); Kept for Training or Research",
                "Point (n) of AMC1 CAO.A.030, Which Has No Page of Its Own; Under ML.A.504(e) "
                f"Responsibility for the Item Is Transferred, {REGULATION_FACTS}",
            ),
        ),
    ),
    TimeLimit(
        "Contracted Software for Records",
        "AMC1 CAO.A.100(f) Point (d)(2); Part-CAMO To Be Checked",
        Source.REGULATION,
        lambda _: (
            "Each Organisation Sees Only Its Own Data, Only Its Own Staff Enter Data, and the "
            "Data Can Be Retrieved at Any Time"
        ),
        corrections=(
            Correction(
                "AMC CAO.A.090, AMC CAMO.A.220",
                f"AMC1 CAO.A.100(f) Point (d)(2); the Part-CAMO Point Is To Be Checked, "
                f"{REGULATION_FACTS}",
            ),
        ),
    ),
    TimeLimit(
        "Occurrence Report",
        "ML.A.202, M.A.202; CAMO.A.160, 145.A.60",
        Source.REGULATION,
        lambda _: (
            f"Within {occurrences.REPORTING_HOURS} Hours of Identification; "
            f"Follow-Up Within {_days(occurrences.FOLLOW_UP_DAYS)} of Notification"
        ),
    ),
    TimeLimit(
        "Changes to the Organisation, Told to the Civil Aviation Authority",
        "CAO.A.105",
        Source.REGULATION,
        lambda _: (
            f"Part-CAO: Within {_days(changes.CAO_NOTIFICATION_DAYS)} of the Change; "
            "Other Approvals: By the Date Under the Approved Procedure"
        ),
    ),
    TimeLimit(
        "Level 2 Finding",
        "CAO.B.060, CAMO.B.350, 145.B.350",
        Source.REGULATION,
        lambda _: f"Initial Authority Deadline Within {_months(oversight.INITIAL_FINDING_MONTHS)}",
        corrections=(
            Correction(
                "CAO.B.050, CAMO.B.350",
                "CAO.B.050 Is the Issue of the Initial Certificate; Findings Are CAO.B.060, Read "
                "in the UK Text on 29 November 2026. Regulation Facts Gave CAO.B.050 as Well and "
                "Is Corrected in Decisions.md, Phase 9 Help",
            ),
        ),
    ),
    TimeLimit(
        "Authority Oversight Cycle",
        "CAO.B.055, CAMO.B.305, 145.B.305",
        Source.OURS,
        lambda _: "Planned Month Recorded for Each Authority Audit",
        corrections=(
            Correction(
                "CAMO.B.305, 145.B.305",
                "CAO.B.055 Added for Part-CAO, Read in the UK Text on 29 November 2026",
            ),
        ),
    ),
    TimeLimit(
        "Internal Audit",
        "CAO.A.100, CAMO.A.200(a)(6), 145.A.200(a)(6)",
        Source.REGULATION,
        lambda _: f"Audit Cycle of at Most {_months(monitoring.AUDIT_CYCLE_MONTHS)}",
    ),
    TimeLimit(
        "Human Factors Training",
        "145.A.30(e)",
        Source.TRAINING,
        lambda org: training.settings_of(org)[Subject.HUMAN_FACTORS].then_text,
    ),
    TimeLimit(
        "Fuel Tank Safety Training",
        "AMC 145.A.30(e)",
        Source.TRAINING,
        lambda org: training.settings_of(org)[Subject.FUEL_TANK_SAFETY].then_text,
    ),
    TimeLimit("Fleet Filter", "None", Source.OURS, _fleet_window),
    TimeLimit("Components and Life Limits Filter", "None", Source.OURS, _components_window),
    TimeLimit("Repeat Defects", "None", Source.OURS, _repeat),
    TimeLimit(
        "Parallel Run of the Records",
        "CAP 562 Leaflet C-90; the Count of Months Is Ours",
        Source.OURS,
        _parallel_run,
    ),
)


@dataclass(frozen=True)
class Score:
    """One mark of the competency assessment scale, as the Assessor Guide gives it."""

    where: str
    meaning: str
    then: str


COMPETENCY_SCALE: tuple[Score, ...] = (
    Score(
        "Lowest Score",
        "No Understanding of the Subject",
        "Development Action, Work Under Supervision",
    ),
    Score(
        "Minimum Score",
        "Minimum Level of Competence",
        "Below the Minimum Needs a Development Action",
    ),
    Score("Highest Score", "Highly Competent, Able to Train or Mentor Peers", "None"),
)


@dataclass(frozen=True)
class Stage:
    """One stage of a competency assessment, as the Assessor Guide gives it."""

    name: str
    checks: str


ASSESSMENT_STAGES: tuple[Stage, ...] = (
    Stage(
        "Pre-Interview Checks",
        "Job Description, Experience, Basic Training, Human Factors, Continuation Training, "
        "Recency, Occupational Health",
    ),
    Stage(
        "Knowledge and Understanding",
        "Regulations for the Scope of Approval, Technical Grasp of Daily Tasks, Organisation "
        "Procedures and Reporting",
    ),
    Stage(
        "Performance",
        "Real Work Observed by a Suitably Qualified Manager, Team Leader or Supervisor",
    ),
    Stage(
        "Ability",
        "Physical and Mental Ability for the Role; New Glasses or Medication Can Trigger a "
        "Reassessment",
    ),
    Stage("Behaviours and Attitudes", "Six Factors, 4.1 to 4.6"),
    Stage(
        "After the Assessment",
        "Analyse Every Answer, Give Support, Limit or Suspend Authorisations if Needed, Reassess",
    ),
)


@dataclass(frozen=True)
class Factor:
    """One of the six behaviours and attitudes looked for."""

    number: str
    name: str
    look_for: str


BEHAVIOURS: tuple[Factor, ...] = (
    Factor(
        "4.1",
        "Decision Taking and Judgement Making",
        "Uses Factual Evidence, Anticipates Problems, Keeps Preconceptions Out, Open to "
        "Changing Their Mind",
    ),
    Factor(
        "4.2",
        "Professionalism",
        "Knows Their Own Limits, Explains the Risks, Calm Under Pressure, Asks for Advice "
        "When Unsure",
    ),
    Factor(
        "4.3",
        "Integrity",
        "Resists Commercial Pressure, Never Cuts Corners, Keeps Standards Consistently High",
    ),
    Factor(
        "4.4",
        "Adaptability",
        "Accepts Change, Learns From Mistakes, Looks at a Problem From Different Angles",
    ),
    Factor(
        "4.5",
        "Leadership",
        "Helps Others Reach Their Objectives, Motivates Others, Works With Little "
        "Supervision, Owns Completion",
    ),
    Factor(
        "4.6",
        "Team Working",
        "Equal Courtesy at Every Level, Reduces Conflict, Coaches Less Experienced Colleagues",
    ),
)
