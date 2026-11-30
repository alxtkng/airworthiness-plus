"""Competency Assessment board questions and scoring (REQ-593, REQ-594)."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

SECTIONS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "Regulatory": (
        (
            "reg-A",
            "Civil Aviation Authority",
            "What is the role of the UK Civil Aviation Authority?",
        ),
        ("reg-B", "Part 145", "How do Part 145 and Part-CAMO organisations work together?"),
        ("reg-C", "Part-147", "How does Part-147 relate to Part-66?"),
        (
            "reg-D",
            "Part-CAO and Part-CAMO",
            "How does the organisation manage continuing airworthiness under Part-ML and Part-M?",
        ),
        ("reg-E", "Part-66", "What are the responsibilities of a licensed engineer?"),
        (
            "reg-F",
            "National Regulations",
            "Where do you find national regulations and Civil Aviation Authority publications?",
        ),
        ("reg-G", "Management System", "What are hazards, risks and risk mitigation?"),
        (
            "reg-H",
            "Human Factors",
            "What limits human performance, such as fatigue and distraction?",
        ),
    ),
    "Manuals and Procedures": (
        ("man-A1", "Organisation Manuals", "Which manuals does the organisation hold?"),
        (
            "man-A2",
            "Exposition and Procedures",
            "Where do you find the exposition and its procedures?",
        ),
        (
            "man-A3",
            "Reporting Problems",
            "How, and to whom, do you report a problem with a manual or procedure?",
        ),
    ),
    "Continuing Airworthiness": (
        (
            "caw-A",
            "Maintenance Data",
            "What is approved data, how do you reach it and how do you know it is at the "
            "current revision?",
        ),
        (
            "caw-B",
            "Mandatory Requirements",
            "How do you check that airworthiness directives and airworthiness limitations "
            "are complied with and recorded, and how are they forecast?",
        ),
        (
            "caw-C",
            "Inspections and Life Limits",
            "Where do you find inspection types and life-limited parts in the data?",
        ),
        (
            "caw-D",
            "Task Cards",
            "What goes into a task card, such as critical tasks, staging long tasks and "
            "updating component records?",
        ),
        (
            "caw-E",
            "Repairs",
            "What data supports a release for a repair outside the structural repair manual?",
        ),
        (
            "caw-F",
            "Maintenance Programmes",
            "How is the maintenance programme kept current and reviewed each year?",
        ),
        (
            "caw-G",
            "Critical Tasks",
            "What are critical maintenance tasks and independent inspections, and when do "
            "they apply?",
        ),
        (
            "caw-H",
            "Penalty Factors",
            "Which penalty factors apply to component lives because of how the aircraft "
            "is operated?",
        ),
        ("caw-I", "Work Packages", "How does the organisation build and control work packages?"),
        (
            "caw-J",
            "Records System",
            "How is Airworthiness+ used to manage continuing airworthiness?",
        ),
        (
            "caw-K",
            "Operational Approvals",
            "Which continuing airworthiness requirements come from operational approvals?",
        ),
    ),
    "Technical": (
        (
            "tech-A",
            "Calibrated Tools",
            "What are the user's responsibilities for calibrated equipment and special tools?",
        ),
        (
            "tech-B",
            "Critical Parts",
            "How are critical parts handled, stored, transported and fitted?",
        ),
        ("tech-C", "Shelf Life", "What has a shelf life, beyond oils, greases and sealants?"),
        ("tech-D", "Handover", "What makes a good shift or task handover?"),
        (
            "tech-E",
            "Control of Work",
            "How do you manage breaks in a task, fatigue and distraction?",
        ),
        ("tech-F", "Occurrence Reporting", "What must be reported, by when and how?"),
        ("tech-G", "Maintenance Planning", "Why does good maintenance planning matter?"),
        ("tech-H", "Deferred Defects", "How are deferred defects raised, limited and controlled?"),
        (
            "tech-I",
            "Error Capture",
            "How are maintenance errors caught, and how is an independent inspection done?",
        ),
        (
            "tech-J",
            "Fuel Sampling",
            "What do you look for in a fuel sample, and how do you report it?",
        ),
        (
            "tech-K",
            "Monitoring Systems",
            "Which requirements come from vibration or usage monitoring?",
        ),
        (
            "tech-L",
            "Minimum Equipment Lists",
            "What is a minimum equipment list and how is it used?",
        ),
        (
            "tech-M",
            "Parts From Stores",
            "What do you check before fitting a part, and which release certificates are "
            "acceptable?",
        ),
        (
            "tech-N",
            "Tool Control",
            "What do you do if a tool is lost, and what do you check before closing a panel?",
        ),
        ("tech-O", "Logbooks", "How do you know when maintenance is due?"),
    ),
    "Attitudes and Behaviours": (
        (
            "att-A",
            "Learning Culture",
            "How do we learn from safety events, and what is your part in it?",
        ),
        ("att-B", "Judgement", "Anticipating problems and not jumping to conclusions"),
        ("att-C", "Integrity", "Never cutting corners, including under pressure"),
        ("att-D", "Communication", "Listening, and keeping records someone else would understand"),
        ("att-E", "Professionalism", "Owning mistakes and following procedures under pressure"),
        ("att-F", "Internal Reporting", "Knowing when and how to report"),
        ("att-G", "Adaptability", "Learning from your own and others' mistakes"),
        (
            "att-H",
            "Compliance Monitoring",
            "Why compliance monitoring matters and what the Compliance Monitoring Manager does",
        ),
        ("att-I", "Team Working", "Offering support and recognising negative behaviour"),
        ("att-J", "Leadership", "Setting an example and asking for help when needed"),
        ("att-K", "Flexibility", "Changing approach for new situations"),
    ),
}

QUESTIONS = {key: (title, prompt) for items in SECTIONS.values() for key, title, prompt in items}
CHECKS = {
    "job": "Job Description",
    "experience": "Relevant Experience",
    "licence": "Valid Licence",
    "type": "Type Training",
    "continuation": "Continuation Training",
    "hf": "Human Factors Training",
    "recency": "Recent Maintenance Experience",
    "health": "Occupational Health",
}
TRIGGERS = {
    "Initial Assessment": "Intended Position",
    "Periodic": "Position Held",
    "Reassessment After Support": "Position Held",
    "Change in Ability": "Position Held",
    "Extension of Authorisation": "Intended Scope",
    "Lapse in Recent Experience": "Position Held",
}
OUTSIDE = "Outside Scope"


@dataclass(frozen=True)
class Summary:
    applicable: int
    scored: int
    average: Decimal | None
    lowest: int | None
    below: int


def summarise(ratings: Iterable[int | str | None], minimum: int) -> Summary:
    """Exclude out-of-scope topics and count unanswered applicable topics separately."""
    applicable = [rating for rating in ratings if rating != OUTSIDE]
    scores = [rating for rating in applicable if isinstance(rating, int)]
    average = (
        (Decimal(sum(scores)) / len(scores)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        if scores
        else None
    )
    return Summary(
        len(applicable),
        len(scores),
        average,
        min(scores, default=None),
        sum(score < minimum for score in scores),
    )
