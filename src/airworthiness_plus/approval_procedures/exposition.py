"""Where Airworthiness+ does each Part-CAMO and Part-145 chapter of Phase 10 (REQ-740).

The chapter-to-module mapping of the exposition, as data, for the chapters that
``design-system/Procedures.md``, Not Yet in Airworthiness+, named beyond Part-CAO. It is
kept apart from the Part-CAO mapping of Phase 6, so that the two are joined as lines. The
chapters and titles are those of the layouts in AMC1 CAMO.A.300 and AMC1 145.A.70(a).

Each chapter is done by a module, at the address named, or is Exposition Text, or is Not
Yet in Airworthiness+, with the reason.
"""

from dataclasses import dataclass

from airworthiness_plus.organisations.models import ApprovalType

MODULE = "Module"
TEXT = "Exposition Text"
NOT_YET = "Not Yet in Airworthiness+"


@dataclass(frozen=True)
class Chapter:
    """One chapter of an exposition and where Airworthiness+ does it."""

    approval: ApprovalType
    number: str
    title: str
    done_by: str
    module: str = ""
    address: str = ""
    note: str = ""


CHAPTERS: tuple[Chapter, ...] = (
    Chapter(
        ApprovalType.PART_CAMO,
        "1.9",
        "Engineering Activity",
        MODULE,
        "airworthiness_plus.approval_procedures",
        "designs",
        "CAMO.A.315(b)(3); ML.A.304; CAP 2153 1.9 (REQ-748)",
    ),
    Chapter(
        ApprovalType.PART_145,
        "3.15",
        "Deviation from Aircraft or Component Maintenance Tasks",
        TEXT,
        note="The operator and its continuing airworthiness organisation manage deviations. "
        "Describe contracted maintenance support and customer procedures (CAP 2375 3.15).",
    ),
    Chapter(
        ApprovalType.PART_145,
        "3.16",
        "Concession Control for Deviation from the Organisation's Procedures",
        MODULE,
        "airworthiness_plus.approval_procedures",
        "concessions",
        "CAP 2375 3.16; AMC1 145.A.70(a) (REQ-747)",
    ),
    Chapter(
        ApprovalType.PART_145,
        "3.18",
        "Management of External Working Teams",
        MODULE,
        "airworthiness_plus.approval_procedures",
        "external_teams",
        "145.A.47(d); GM1 145.A.47(d); GM2 145.A.205; CAP 2375 3.18 (REQ-746)",
    ),
    Chapter(
        ApprovalType.PART_145,
        "2.26",
        "Shift/Task Handover Procedures",
        MODULE,
        "airworthiness_plus.staffing",
        "staff_roster",
        "Record Handover and Acknowledge Handover, 145.A.47(c) (REQ-329)",
    ),
    Chapter(
        ApprovalType.PART_145,
        "2.27",
        "Procedures for Notification of Maintenance Data Inaccuracies and Ambiguities",
        MODULE,
        "airworthiness_plus.approval_procedures",
        "data_inaccuracies",
        "145.A.45(c), AMC1 145.A.45(c) (REQ-741 to REQ-744)",
    ),
    Chapter(
        ApprovalType.PART_145,
        "4.1",
        "List of the Commercial Operators to Which the Organisation Provides Regular "
        "Aircraft Maintenance Services",
        TEXT,
        note="Maintain the list of regular commercial operators in the exposition, with "
        "aircraft or engine types, scope of services and limitations. Customers supplies "
        "operator details and Contracts supplies work orders (145.A.70(a)(13); CAP 2375 4.1).",
    ),
    Chapter(
        ApprovalType.PART_145,
        "4.2",
        "Customer Interface Procedures and Paperwork",
        TEXT,
        note="A description for each contracting operator (CAP 2375 4.2); the work order "
        "agreed before maintenance is on Contracts, 145.A.65(b)(1)",
    ),
    Chapter(
        ApprovalType.PART_CAMO,
        "1.10",
        "Reliability Programmes",
        NOT_YET,
        note="Required under M.A.302(g) for complex motor-powered aircraft with a programme "
        "based on maintenance steering group logic or condition monitoring. The fleet here "
        "is Part-ML; ML.A.302 does not require a reliability programme.",
    ),
)


def chapters_for(approval: ApprovalType) -> list[Chapter]:
    """Return the chapters of Phase 10 for one approval, in their order in the exposition."""

    def key(chapter: Chapter) -> tuple[int, ...]:
        return tuple(int(part) for part in chapter.number.split("."))

    return sorted((one for one in CHAPTERS if one.approval == approval), key=key)
