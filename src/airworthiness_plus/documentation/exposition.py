"""The chapters of the Combined Airworthiness Exposition, and what does each (REQ-560, REQ-561).

AMC1 CAO.A.025, CAA ORS9 Decision No. 1, "an outline of the layout of an
acceptable CAE", read in the UK text of Regulation (EU) No 1321/2014 (Civil
Aviation Authority edition of September 2026, amendment 2, page 1306) on
29 November 2026. Its 59 chapters are below in its order, each with the
implementing rule references the UK text gives, written as it writes them
(C.1 and D.1 give "CAO.A.025(10)", as printed). Descriptions are in Title
Case with nothing abbreviated (Writing.md); Part E gives no references.

What does each chapter is kept here and nowhere else. ``done_by`` names the
sidebar items or tabs of ``interface.navigation.BOARD`` that do the
procedure, as the Exposition board gives them. ``EXPOSITION_TEXT`` is a
procedure written in the exposition alone. ``NOT_YET`` is a procedure
Airworthiness+ does not yet do. When a module for one is built, its line
changes to name it, and the page follows: for example B.11 becomes
``("Permits to Fly",)``. A test fails if a name here is not on the board.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from django.urls import get_resolver, reverse

from airworthiness_plus.interface import navigation

EXPOSITION_TEXT: tuple[str, ...] = ("Exposition Text",)
NOT_YET: tuple[str, ...] = ()

PARTS = {
    "A": "Part A, General Description",
    "B": "Part B, General Procedures",
    "C": "Part C, Maintenance Procedures",
    "D": "Part D, Continuing Airworthiness Management Procedures",
    "E": "Part E, Supporting Documents",
}


@dataclass(frozen=True)
class Chapter:
    """One chapter of AMC1 CAO.A.025 and what does it."""

    code: str
    title: str
    rules: str
    done_by: tuple[str, ...]
    # A Phase 4.5 procedure becomes available when its workflow has been installed.
    procedure: tuple[str, str] | None = None

    @property
    def procedure_installed(self) -> bool:
        return self.procedure is not None and self.procedure[1] in get_resolver().reverse_dict

    @property
    def part(self) -> str:
        """Return the letter of the part, A to E."""
        return self.code.split(".", 1)[0]

    @property
    def in_airworthiness_plus(self) -> str:
        """Return Exposition Text, Not Yet in Airworthiness+, or the modules that do it."""
        if self.procedure and self.procedure_installed:
            return self.procedure[0]
        if self.done_by == EXPOSITION_TEXT:
            return "Exposition Text"
        if self.done_by == NOT_YET:
            return "Not Yet in Airworthiness+"
        return ", ".join(self.done_by)

    @property
    def by_module(self) -> bool:
        """Return whether a module of Airworthiness+ does the procedure."""
        return self.procedure_installed or self.done_by not in (EXPOSITION_TEXT, NOT_YET)


# fmt: off
CHAPTERS: tuple[Chapter, ...] = (
    Chapter("A.1", "Statement by the Accountable Manager",
            "CAO.A.025(a)(1); CAO.A.035(a)", EXPOSITION_TEXT),
    Chapter("A.2", "General Presentation of the Organisation",
            "CAO.A.035(a); CAO.A.100(e)", ("Approval and Scope",)),
    Chapter("A.3", "Description and Location of the Facilities",
            "CAO.A.025(a)(9); CAO.A.030", ("Approval and Scope",)),
    Chapter("A.4", "Scope of Work",
            "CAO.A.020(a); CAO.A.025(a)(2); CAO.A.095(e); Appendix I point (a)",
            ("Approval and Scope",)),
    Chapter("A.5", "Exposition Amendments and Changes to the Organisation",
            "CAO.A.025(a)(11)/(c); CAO.A.105", ("Revisions", "Changes")),
    Chapter("A.6", "Procedure for Alternative Means of Compliance",
            "CAO.A.017", ("Changes",)),
    Chapter("A.7", "Management Personnel",
            "CAO.A.025(a)(3); CAO.A.035(b); CAO.A.100(a)", ("Organisation Chart",)),
    Chapter("A.8", "Organisation Chart", "CAO.A.025(a)(4)", ("Organisation Chart",)),
    Chapter("A.9", "Manpower Resources", "CAO.A.035(d)", ("Staffing Plan",)),
    Chapter("A.10", "List of Certifying Staff", "CAO.A.025(a)(5)", ("Authorisations",)),
    Chapter("A.11",
            "List of Staff Responsible for the Development and Approval of the Aircraft "
            "Maintenance Programme",
            "CAO.A.025(a)(6)", ("Authorisations",)),
    Chapter("A.12", "List of Airworthiness Review Staff",
            "CAO.A.025(a)(7); CAO.A.045(d)", ("Authorisations",)),
    Chapter("A.13", "List of Staff Responsible for the Issuance of Permits to Fly",
            "CAO.A.025(a)(8)", ("Authorisations",)),
    Chapter("B.1", "Quality or Organisational Review System",
            "CAO.A.100(a)/(b)/(d)/(e)/(f)", ("Compliance Monitoring",)),
    Chapter("B.2", "Audit Plan, or Frequency and Content of Organisational Review",
            "CAO.A.100(b)/(f)", ("Compliance Monitoring",)),
    Chapter("B.3", "Monitoring of Maintenance Contracts", "CAO.A.100(b)(2)", ("Contracts",)),
    Chapter("B.4", "Qualification, Assessment and Training of Staff",
            "CAO.A.035(c)/(d)/(e)/(f); CAO.A.040(a); CAO.A.045(a)/(b)/(c); CAO.A.060(a)",
            ("Recurrent Training", "Competency Assessments")),
    Chapter("B.5", "One-Off Certification Authorisation", "CAO.A.040(b)", ("Authorisations",)),
    Chapter("B.6", "Limited Certification Authorisation", "CAO.A.040(c)", ("Authorisations",)),
    Chapter("B.7", "Subcontracting", "CAO.A.095(a)(2)/(b)(3); CAO.A.100(f)", ("Suppliers",)),
    Chapter("B.8", "Maintenance Data and Continuing Airworthiness Management Data",
            "CAO.A.055(a); CAO.A.080", ("Maintenance Data",)),
    Chapter("B.9", "Records Management and Retention",
            "CAO.A.035(e); CAO.A.040(d); CAO.A.045(e); CAO.A.050(b); CAO.A.060(j); "
            "CAO.A.075(a)/(b)(9); CAO.A.090; CAO.A.100(c); CAO.A.085", ("Aircraft",)),
    Chapter("B.10", "Carrying Out the Airworthiness Review",
            "CAO.A.085; CAO.A.095(c)", ("Airworthiness Reviews",)),
    Chapter("B.11", "Conformity with Approved Flight Conditions", "CAO.A.095(d)", NOT_YET,
            ("Permits to Fly", "permits")),
    Chapter("B.12", "Issue of the Permit to Fly", "CAO.A.095(d); CAO.A.045(a)", NOT_YET,
            ("Permits to Fly", "permits")),
    Chapter("C.1", "Maintenance, General", "CAO.A.025(10)", ("Work Packages",)),
    Chapter("C.2", "Work Order Acceptance", "CAO.A.055(b)", ("Enquiries and Quotes",)),
    Chapter("C.3",
            "Components, Equipment, Tools and Material: Supply, Acceptance, Segregation, "
            "Storage and Calibration",
            "CAO.A.050; CAO.A.060(d); CAO.A.030(b)",
            ("Goods In", "Stores", "Tools and Equipment")),
    Chapter("C.4",
            "Maintenance Facility: Selection, Organisation, Cleanliness and Environmental "
            "Limitations",
            "CAO.A.060(b)/(e)/(f)", ("Approval and Scope",)),
    Chapter("C.5", "Maintenance Accomplishment and Maintenance Standards",
            "CAO.A.095(a)(1); CAO.A.060(c); Appendix I points (b)/(c)/(d)", ("Work Packages",)),
    Chapter("C.6", "Prevention of Maintenance Error", "CAO.A.060(g)/(i)", EXPOSITION_TEXT),
    Chapter("C.7", "Critical Maintenance Tasks and Error-Capturing Method",
            "CAO.A.060(h)", ("Work Packages",)),
    Chapter("C.8", "Fabrication", "CAO.A.020(c)", NOT_YET,
            ("Fabricated Parts", "fabricated_parts")),
    Chapter("C.9", "Certifying Staff Responsibilities and Maintenance Release",
            "CAO.A.040(a); CAO.A.065; CAO.A.070; CAO.A.095(a)(4)", ("Release to Service",)),
    Chapter("C.10", "Defects Arising During Maintenance", "CAO.A.075(b)(6)", ("Defects",)),
    Chapter("C.11", "Maintenance Away From the Approved Location",
            "CAO.A.095(a)(3)", ("Work Packages",)),
    Chapter("C.12", "Procedure for Component Maintenance Under Aircraft or Engine Rating",
            "Appendix I point (b)/(c)", ("Work Packages",)),
    Chapter("C.13",
            "Procedure for Maintenance on an Installed Engine or Component Under an Engine or "
            "Component Rating",
            "Appendix I point (c)/(d)", ("Work Packages",)),
    Chapter("C.14",
            "Special Procedures: Specialised Tasks, Non-Destructive Testing and Engine Running",
            "CAO.A.030(a); Appendix I point (e)", EXPOSITION_TEXT),
    Chapter("C.15",
            "Issue of the Airworthiness Review Certificate Under Maintenance Privilege",
            "CAO.A.095(c)(2)", ("Airworthiness Reviews",)),
    Chapter("D.1", "Continuing Airworthiness Management, General",
            "CAO.A.025(10); CAO.A.095(b)(1); CAO.A.075(a)/(b)(7)/(b)(9)", ("Aircraft",)),
    Chapter("D.2",
            "Minimum Equipment List and Configuration Deviation List Application",
            "CAO.A.075(a)", NOT_YET, ("Minimum Equipment Lists", "equipment_lists")),
    Chapter("D.3",
            "Aircraft Maintenance Programme Development, Control and Periodic Review",
            "CAO.A.075(a)/(b)(1)/(b)(2); CAO.A.095(b)(2)", ("Maintenance Programmes",)),
    Chapter("D.4", "Airworthiness Directives and Other Mandatory Airworthiness Requirements",
            "CAO.A.075(a)/(b)(5)/(b)(8)", ("Aircraft Configuration",)),
    Chapter("D.5", "Modifications and Repairs", "CAO.A.075(b)(3)", ("Aircraft Configuration",)),
    Chapter("D.6", "Pre-Flight Inspection", "CAO.A.075(a)", EXPOSITION_TEXT),
    Chapter("D.7", "Defects", "CAO.A.075(b)(6)", ("Defects",)),
    Chapter("D.8", "Establishment of Contracts and Work Orders for the Maintenance",
            "CAO.A.075(a)/(b)(4)/(b)(7)", ("Contracts",)),
    Chapter("D.9", "Coordination of Maintenance Activities",
            "CAO.A.075(b)(8)", ("Work Packages",)),
    Chapter("D.10", "Mass and Balance Statement",
            "CAO.A.075(a)/(b)(10)", ("Aircraft Configuration",)),
    Chapter("D.11",
            "Issue of the Airworthiness Review Certificate or Airworthiness Review Certificate "
            "Recommendation",
            "CAO.A.095(c)(1)(i)", ("Airworthiness Reviews",)),
    Chapter("D.12", "Airworthiness Review Certificate Extension",
            "CAO.A.095(b)(4)/(c)(1)(ii)", ("Airworthiness Reviews",)),
    Chapter("D.13", "Maintenance Check Flights", "CAO.A.075(a)", NOT_YET,
            ("Maintenance Check Flights", "check_flights")),
    Chapter("E.1", "Sample Documents", "", ("Manuals and Procedures",)),
    Chapter("E.2", "List of Subcontracted Organisations", "", ("Suppliers",)),
    Chapter("E.3", "List of Organisations Contracted by the Organisation", "", ("Suppliers",)),
    Chapter("E.4", "Aircraft Technical Log System, If Applicable", "", NOT_YET,
            ("Aircraft Technical Log", "record_technical_log_system")),
    Chapter("E.5", "List of the Currently Approved Alternative Means of Compliance",
            "", ("Changes",)),
    Chapter("E.6", "Copy of Contracts for Subcontracted Continuing Airworthiness Tasks",
            "", ("Contracts",)),
)
# fmt: on

BY_CODE = {chapter.code: chapter for chapter in CHAPTERS}


def chapter_choices() -> list[tuple[str, str]]:
    """Return each chapter as a choice: its code, and its code and description."""
    return [(chapter.code, f"{chapter.code} {chapter.title}") for chapter in CHAPTERS]


def describe(codes: list[str]) -> str:
    """Return chapters as the Revisions board writes them: A.10 List of Certifying Staff, ..."""
    ordered = [chapter for chapter in CHAPTERS if chapter.code in codes]
    return ", ".join(f"{chapter.code} {chapter.title}" for chapter in ordered)


def parts_of(codes: list[str]) -> list[str]:
    """Return the letters of the parts the chapters fall in, A to E, each once."""
    return [part for part in PARTS if any(BY_CODE[code].part == part for code in codes)]


@dataclass(frozen=True)
class Module:
    """A module named for a chapter, with the address of its page once built."""

    label: str
    url: str | None


def _addresses() -> Iterator[tuple[str, str | None]]:
    for group in navigation.BOARD:
        for item in group.items:
            yield item.label, item.address
            for tab in item.tabs:
                yield tab.label, tab.address


def known_labels() -> set[str]:
    """Return every label of an item or a tab on the board."""
    return {label for label, _ in _addresses()}


def modules(chapter: Chapter) -> list[Module]:
    """Return the modules that do a chapter, each linked once its page is built."""
    if chapter.procedure and chapter.procedure_installed:
        label, route = chapter.procedure
        if route == "record_technical_log_system":
            # The technical log belongs to one aircraft. The exposition is organisation-wide.
            return [Module(f"{label}, Select an Aircraft", reverse("home"))]
        return [Module(label, reverse(route))]
    if not chapter.by_module:
        return []
    found: dict[str, str | None] = {}
    for label, address in _addresses():
        if label in chapter.done_by and found.get(label) is None:
            found[label] = address
    linked = []
    for label in chapter.done_by:
        address = found.get(label)
        linked.append(Module(label, reverse(address) if address else None))
    return linked


@dataclass(frozen=True)
class Totals:
    """How the chapters are done: by a module, in the exposition text, or not yet."""

    chapters: int
    by_module: int
    exposition_text: int
    not_yet: int


def totals() -> Totals:
    """Return the counts of the Exposition board: 59 procedures, 49, 4 and 6 (REQ-562)."""
    return Totals(
        chapters=len(CHAPTERS),
        by_module=sum(chapter.by_module for chapter in CHAPTERS),
        exposition_text=sum(chapter.done_by == EXPOSITION_TEXT for chapter in CHAPTERS),
        not_yet=sum(
            chapter.done_by == NOT_YET and not chapter.procedure_installed for chapter in CHAPTERS
        ),
    )
