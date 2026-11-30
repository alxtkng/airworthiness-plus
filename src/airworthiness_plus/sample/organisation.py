"""The sample of the Organisation section: Approval and Scope (REQ-680 to REQ-684).

From design-system/SampleData.md, Organisation and Second Organisation, and
the Approval and Scope board. Made through the same services as the pages.

Added once: an organisation that holds any line of a scope of work is
taken as done, since a line is never deleted, only marked removed. So a
test site seeded before this phase is given the sample at its next start,
and nothing is added again after that.
"""

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations import approvals, scope
from airworthiness_plus.organisations.models import ApprovalType, Organisation, ScopeLine

YES, NO, NOT_APPLICABLE = scope.YES, scope.NO, scope.NOT_APPLICABLE

# The board's Scope of Work: Class, Rating, Maintenance, Management, Review.
# SampleData.md, Organisation: Sailplanes and Powered Sailplanes are for
# management and review only.
FIRST_SCOPE = (
    ("Aircraft", "Aeroplanes, 2,730 Kilograms Maximum Take-Off Mass or Less", YES, YES, YES),
    ("Aircraft", "Sailplanes and Powered Sailplanes", NO, YES, YES),
    ("Engines", "Piston Engines, Lycoming and Continental", YES, NOT_APPLICABLE, NOT_APPLICABLE),
    ("Components", "C14 Landing Gear", YES, NOT_APPLICABLE, NOT_APPLICABLE),
    ("Components", "C16 Propellers", YES, NOT_APPLICABLE, NOT_APPLICABLE),
)

# SampleData.md, Second Organisation. Made up for the sample, to be confirmed
# by Alex King: neither approval holds the airworthiness review privilege.
SECOND_SCOPE = {
    ApprovalType.PART_CAMO: (
        (
            "Aircraft",
            "Aeroplanes, 2,730 Kilograms Maximum Take-Off Mass or Less",
            "",
            NOT_APPLICABLE,
            YES,
            NO,
        ),
    ),
    ApprovalType.PART_145: (
        (
            "Aircraft",
            "A2 Aeroplanes of 5,700 Kilograms Maximum Take-Off Mass and Below",
            "Piper PA-28 Series (Lycoming); Cessna/Reims-Cessna 172/F172 Series (Lycoming); Base",
            YES,
            NOT_APPLICABLE,
            NO,
        ),
    ),
}


def add(organisation: Organisation, actor: User) -> int:
    """Add the sample's scope of work once. Return how many lines were added."""
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
        if ScopeLine.objects.exists():
            return 0
        held = {one.approval: one for one in approvals.held(organisation)}
        rows: list[tuple[ApprovalType, tuple[str, str, str, str, str, str]]] = []
        if organisation.approval_type == ApprovalType.PART_CAO:
            rows = [
                (ApprovalType.PART_CAO, (kind, rating, "", m, g, r))
                for kind, rating, m, g, r in FIRST_SCOPE
            ]
        else:
            rows = [(kind, line) for kind, lines in SECOND_SCOPE.items() for line in lines]
        count = 0
        for kind, (scope_class, rating, limitation, m, g, r) in rows:
            approval = held.get(kind)
            if approval is None:
                continue
            scope.add_line(
                approval,
                scope_class=scope_class,
                rating=rating,
                limitation=limitation,
                maintenance=m,
                management=g,
                review=r,
            )
            count += 1
        return count
