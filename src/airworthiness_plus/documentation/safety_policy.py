"""The layout of a Safety Policy and Objectives document (REQ-546).

The question left open from the private beta brief (Part 9), settled as
ours on 29 November 2026 from the regulation. The safety policy is a point
of the management system of a Part-145 and of a Part-CAMO: 145.A.200(a)(2)
and CAMO.A.200(a)(2), "a description of the overall philosophies and
principles of the organisation with regard to safety ('the safety policy'),
and the related safety objectives". Its content is AMC1 145.A.200(a)(2) and
AMC1 CAMO.A.200(a)(2), which say the same, point for point, apart from
fatigue, which the Part-145 text adds to human factors. GM1 145.A.200(a)(2)
(c) points to Article 16(11) of UK Regulation (EU) No 376/2014 for the just
culture principles. All read in the UK text of Regulation (EU) No 1321/2014,
Civil Aviation Authority edition of September 2026, amendment 2, pages 533,
539 and 540 and 1183, 1189 and 1190, on 29 November 2026.

Part-CAO has a quality system (CAO.A.100) and no management system point,
so the regulation asks no safety policy of it; the exposition's layout
(AMC1 CAO.A.025) has no chapter for one. A Part-CAO that keeps one, as the
sample organisation does, keeps it as its own document, laid out the same
way. In a Maintenance Organisation Exposition it is chapter 1.2 (CAP 2375,
Issue 04); in a Continuing Airworthiness Management Exposition, chapter 0.1
(CAP 2153).

The layout follows the AMC in its order: what the policy states, what it
commits to, the safety objectives, and how it is endorsed, communicated and
reviewed. The signature block is that of the example in CAP 2375, 1.2.
"""

from dataclasses import dataclass

AMC = "AMC1 145.A.200(a)(2), AMC1 CAMO.A.200(a)(2)"


@dataclass(frozen=True)
class Point:
    """One thing the section holds, with the point of the AMC behind it."""

    text: str
    reference: str


@dataclass(frozen=True)
class Section:
    """One section of the document, in order."""

    heading: str
    points: tuple[Point, ...]


LAYOUT: tuple[Section, ...] = (
    Section(
        "1. Safety Policy Statement",
        (
            Point(
                "The organisation's commitments regarding safety and its proactive and "
                "systematic management, including the promotion of a positive safety culture",
                "Point (a)(1)",
            ),
            Point(
                "Internal reporting principles, encouraging personnel to report errors, "
                "incidents and hazards",
                "Point (a)(2)",
            ),
            Point(
                "That all personnel cooperate with compliance monitoring and internal "
                "investigations",
                "Point (a)(3)",
            ),
        ),
    ),
    Section(
        "2. Commitments",
        (
            Point(
                "To comply with all applicable legislation, meet all applicable requirements "
                "and adopt practices to improve safety standards",
                "Point (b)(1)",
            ),
            Point("To provide the resources needed to implement the safety policy", "Point (b)(2)"),
            Point(
                "To apply human factors principles, giving due consideration to fatigue "
                "(the Part-145 text adds fatigue)",
                "Point (b)(3)",
            ),
            Point("To enforce safety as a primary responsibility of all managers", "Point (b)(4)"),
            Point(
                "To apply just culture principles to internal safety reporting and the "
                "investigation of occurrences, not using what is reported to blame front-line "
                "personnel for actions commensurate with their experience and training, nor "
                "for any purpose other than maintaining or improving aviation safety",
                "Point (b)(5); GM1 145.A.200(a)(2)(c), Article 16(11) of UK Regulation (EU) "
                "No 376/2014",
            ),
        ),
    ),
    Section(
        "3. Safety Objectives",
        (
            Point(
                "Objectives defined taking due account of the safety policy, forming the basis "
                "for safety performance monitoring and measurement",
                "Point (d)(1)",
            ),
            Point(
                "The commitment to maintain or continuously improve the overall effectiveness "
                "of the management system",
                "Point (d)(2)",
            ),
        ),
    ),
    Section(
        "4. Endorsement, Communication and Review",
        (
            Point("Endorsed by the Accountable Manager", "Point (a)(4)"),
            Point(
                "Communicated, with visible endorsement, throughout the organisation; the "
                "safety objectives communicated throughout the organisation",
                "Points (a)(5), (d)(3)",
            ),
            Point(
                "Senior management continually promote the policy, demonstrate their "
                "commitment to it, and provide the human and financial resources for it",
                "Point (c)",
            ),
            Point(
                "The policy and the objectives periodically reviewed to ensure they remain "
                "relevant and appropriate for the organisation",
                "Points (a)(6), (d)(4)",
            ),
        ),
    ),
    Section(
        "5. Signature",
        (
            Point(
                "Signed and dated by the Accountable Manager, with their position, for and on "
                "behalf of the organisation",
                "CAP 2375, Issue 04, 1.2, Example Safety Policy",
            ),
        ),
    ),
)
