"""The certificate, privileges and scope of work of each approval held (REQ-680 to REQ-684).

Views check the role first. Read in the Civil Aviation Authority's text of
UK Regulation (EU) No 1321/2014, fifth edition, amendment 2, September
2026, on 29 November 2026 (Decisions.md, Regulation Facts in Use):

- Part-CAO: the certificate is CAA Form 3-CAO (Appendix I; CAO.A.020(b),
  CAO.B.050), issued for an unlimited duration (CAO.A.110(a)), with the
  privileges of CAO.A.095(a) to (d).
- Part-CAMO: CAA Form 14 (CAMO.A.125(a), CAMO.B.310(e)(1)), unlimited
  duration (CAMO.B.310(g)), with the privileges of CAMO.A.125(d) to (f).
- Part-145: CAA Form 3-145 (Appendix III; 145.B.310(e)(1)), unlimited
  duration (145.B.310(g)), with the privileges of 145.A.75(a) to (f).

Within the classes and ratings the scope of work in the exposition defines
the exact limits of the approval (Appendix I to Part-CAO, point (a);
Appendix II to Part-145, point (c)).
"""

from dataclasses import dataclass
from datetime import date

from django.db import IntegrityError, transaction

from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import (
    Approval,
    ApprovalPrivilege,
    ApprovalType,
    Organisation,
    Privilege,
    ScopeClass,
    ScopeLine,
)
from airworthiness_rules.dates import uk_today, utc_now

YES, NO, NOT_APPLICABLE = "Yes", "No", "Not Applicable"


class RefusedError(ValueError):
    """What was asked for does not agree with the regulation or the records."""


@dataclass(frozen=True)
class PrivilegeOf:
    """A privilege an approval may carry, the point that gives it, and how it is held.

    ``recorded`` is the value held on the record when the privilege needs
    specific approval; with none, every holder of the approval has it.
    """

    name: str
    point: str
    recorded: str | None = None


# The privileges each approval may carry, in the order of its point. For a
# Part-CAO every privilege is recorded, on the organisation (CAO.A.095(e):
# one or more). CAMO.A.125(d)(2), for air carriers, is left out: aircraft here
# are Part-ML.
CATALOGUE: dict[str, tuple[PrivilegeOf, ...]] = {
    ApprovalType.PART_CAO: (
        PrivilegeOf("Maintenance", "CAO.A.095(a)", Privilege.MAINTENANCE),
        PrivilegeOf(
            "Continuing Airworthiness Management",
            "CAO.A.095(b)",
            Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT,
        ),
        PrivilegeOf("Airworthiness Review", "CAO.A.095(c)", Privilege.AIRWORTHINESS_REVIEW),
        PrivilegeOf("Permit to Fly", "CAO.A.095(d)", Privilege.PERMIT_TO_FLY),
    ),
    ApprovalType.PART_CAMO: (
        PrivilegeOf("Continuing Airworthiness Management", "CAMO.A.125(d)(1)"),
        PrivilegeOf(
            "Limited Continuing Airworthiness Tasks With Subcontracted Organisations",
            "CAMO.A.125(d)(3)",
            ApprovalPrivilege.LIMITED_TASKS,
        ),
        PrivilegeOf("Extend Airworthiness Review Certificates", "CAMO.A.125(d)(4)"),
        PrivilegeOf("Approve Maintenance Programmes", "CAMO.A.125(d)(5)"),
        PrivilegeOf(
            "Airworthiness Review", "CAMO.A.125(e)", ApprovalPrivilege.AIRWORTHINESS_REVIEW
        ),
        PrivilegeOf("Permit to Fly", "CAMO.A.125(f)", ApprovalPrivilege.PERMIT_TO_FLY),
    ),
    ApprovalType.PART_145: (
        PrivilegeOf("Maintenance at the Approved Locations", "145.A.75(a)"),
        PrivilegeOf("Maintenance at a Subcontracted Organisation", "145.A.75(b)"),
        PrivilegeOf("Maintenance Away From the Approved Locations", "145.A.75(c)"),
        PrivilegeOf("Line Maintenance Locations", "145.A.75(d)"),
        PrivilegeOf("Certificates of Release to Service", "145.A.75(e)"),
        PrivilegeOf(
            "Airworthiness Review of Part-ML Aircraft",
            "145.A.75(f)",
            ApprovalPrivilege.AIRWORTHINESS_REVIEW,
        ),
    ),
}

# The certificate of each approval and the point that says it has no end.
CERTIFICATE: dict[str, tuple[str, str]] = {
    ApprovalType.PART_CAO: ("CAA Form 3-CAO", "CAO.A.110(a)"),
    ApprovalType.PART_CAMO: ("CAA Form 14", "CAMO.B.310(g)"),
    ApprovalType.PART_145: ("CAA Form 3-145", "145.B.310(g)"),
}

# Where the exposition sets the exact limits of the scope of work.
EXACT_LIMITS: dict[str, str] = {
    ApprovalType.PART_CAO: (
        "Exact Limits in Exposition Chapter A.4, Appendix I to Part-CAO, AMC1 CAO.A.025"
    ),
    ApprovalType.PART_CAMO: "Exact Limits in the Exposition, CAMO.A.125(c)",
    ApprovalType.PART_145: "Exact Limits in the Exposition, Appendix II to Part-145",
}

# The classes of each approval's scope of work.
CLASSES: dict[str, tuple[str, ...]] = {
    ApprovalType.PART_CAO: tuple(ScopeClass.values),
    ApprovalType.PART_CAMO: (ScopeClass.AIRCRAFT,),
    ApprovalType.PART_145: tuple(ScopeClass.values),
}

# The privileges a column of the scope stands for, where the approval records them.
_COLUMN_PRIVILEGE: dict[str, dict[str, str]] = {
    ApprovalType.PART_CAO: {
        "maintenance": Privilege.MAINTENANCE,
        "management": Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT,
        "review": Privilege.AIRWORTHINESS_REVIEW,
    },
    ApprovalType.PART_CAMO: {"review": ApprovalPrivilege.AIRWORTHINESS_REVIEW},
    ApprovalType.PART_145: {"review": ApprovalPrivilege.AIRWORTHINESS_REVIEW},
}
COLUMNS = ("maintenance", "management", "review")
COLUMN_NAMES = {"maintenance": "Maintenance", "management": "Management", "review": "Review"}


def applies(approval_type: str, scope_class: str) -> dict[str, bool]:
    """Return which of maintenance, management and review apply to a line (REQ-683).

    A Part-CAMO manages and does not maintain; a Part-145 maintains and does
    not manage. Management and review are of aircraft alone.
    """
    aircraft = scope_class == ScopeClass.AIRCRAFT
    return {
        "maintenance": approval_type != ApprovalType.PART_CAMO,
        "management": aircraft and approval_type != ApprovalType.PART_145,
        "review": aircraft,
    }


def recorded_privileges(approval: Approval, organisation: Organisation) -> set[str]:
    """Return the recorded privileges of ``approval``: for a Part-CAO, the organisation's."""
    if approval.approval == ApprovalType.PART_CAO:
        return set(organisation.privileges)
    return set(approval.privileges)


@dataclass(frozen=True)
class PrivilegeLine:
    """One row of the privileges table: the privilege, its point and whether it is held."""

    name: str
    point: str
    held: bool
    recorded: bool


@dataclass(frozen=True)
class ScopeRow:
    """One row of the scope of work, as the board writes it."""

    line: ScopeLine

    def word(self, column: str) -> str:
        value = getattr(self.line, column)
        return NOT_APPLICABLE if value is None else (YES if value else NO)

    @property
    def maintenance(self) -> str:
        return self.word("maintenance")

    @property
    def management(self) -> str:
        return self.word("management")

    @property
    def review(self) -> str:
        return self.word("review")


@dataclass(frozen=True)
class Certificate:
    """The certificate of one approval held, its privileges and its scope of work."""

    approval: Approval
    form: str
    duration_point: str
    privileges: tuple[PrivilegeLine, ...]
    scope: tuple[ScopeRow, ...]
    removed: tuple[ScopeRow, ...]
    exact_limits: str

    @property
    def held_count(self) -> str:
        """Return the board's 4 of 4 Privileges Held."""
        held = sum(1 for line in self.privileges if line.held)
        return f"{held} of {len(self.privileges)}"

    @property
    def may_record_privileges(self) -> bool:
        """Return whether the approval has privileges the Administrator records (REQ-682)."""
        return self.approval.approval != ApprovalType.PART_CAO and any(
            line.recorded for line in self.privileges
        )


def certificates(organisation: Organisation) -> list[Certificate]:
    """Return the certificate of every approval held, the one set up with first (REQ-680)."""
    found = []
    for approval in approvals.held(organisation):
        held = recorded_privileges(approval, organisation)
        privileges = tuple(
            PrivilegeLine(
                one.name,
                one.point,
                one.recorded is None or one.recorded in held,
                one.recorded is not None,
            )
            for one in CATALOGUE[approval.approval]
        )
        # The board's order: by class, then by rating.
        lines = sorted(
            ScopeLine.objects.filter(approval=approval),
            key=lambda line: (ScopeClass.values.index(line.scope_class), line.rating),
        )
        form, point = CERTIFICATE[approval.approval]
        found.append(
            Certificate(
                approval,
                form,
                point,
                privileges,
                tuple(ScopeRow(line) for line in lines if line.removed_on is None),
                tuple(ScopeRow(line) for line in lines if line.removed_on is not None),
                EXACT_LIMITS[approval.approval],
            )
        )
    return found


def _today() -> date:
    return uk_today(utc_now())


@transaction.atomic
def set_privileges(approval: Approval, privileges: list[str]) -> Approval:
    """Record the privileges of a Part-CAMO or Part-145 that need specific approval (REQ-682).

    The privileges of a Part-CAO are set by Airworthiness Limited when the
    organisation is set up, as before. A privilege that a current line of
    the scope of work relies on is not taken away while the line stands.
    """
    approval = Approval.objects.select_for_update().get(pk=approval.pk)
    if approval.approval == ApprovalType.PART_CAO:
        raise RefusedError(
            "The Privileges of a Part-CAO Are Set by Airworthiness Limited, CAO.A.095"
        )
    if not approval.held:
        raise RefusedError("The Privileges of an Approval No Longer Held Are Not Changed")
    allowed = {one.recorded for one in CATALOGUE[approval.approval] if one.recorded}
    chosen: list[str] = [str(one) for one in dict.fromkeys(privileges)]
    if not set(chosen) <= allowed:
        raise RefusedError(f"A Privilege Not Given to a {approval.approval} Is Not Recorded")
    if (
        ApprovalPrivilege.PERMIT_TO_FLY in chosen
        and ApprovalPrivilege.AIRWORTHINESS_REVIEW not in chosen
    ):
        raise RefusedError(
            "Permit to Fly Is for an Approval Holding Airworthiness Review, CAMO.A.125(f)"
        )
    if ApprovalPrivilege.AIRWORTHINESS_REVIEW not in chosen and (
        ScopeLine.objects.filter(approval=approval, removed_on__isnull=True, review=True).exists()
    ):
        raise RefusedError(
            "Review Is Within a Line of the Scope of Work: Remove the Line From the Scope First"
        )
    order: list[str] = [one.recorded for one in CATALOGUE[approval.approval] if one.recorded]
    approval.privileges = sorted(chosen, key=lambda one: order.index(str(one)))
    approval.save(update_fields=["privileges"])
    return approval


def _value(word: str, column: str, applies_here: bool) -> bool | None:
    if not applies_here:
        if word != NOT_APPLICABLE:
            raise RefusedError(f"{COLUMN_NAMES[column]} Is Not Applicable to This Line")
        return None
    if word not in (YES, NO):
        raise RefusedError(f"Say Whether {COLUMN_NAMES[column]} Is Within This Line")
    return word == YES


@transaction.atomic
def add_line(
    approval: Approval,
    *,
    scope_class: str,
    rating: str,
    limitation: str = "",
    maintenance: str,
    management: str,
    review: str,
    in_scope_from: date | None = None,
) -> ScopeLine:
    """Add a line to the scope of work of an approval held (REQ-683)."""
    approval = Approval.objects.select_for_update().get(pk=approval.pk)
    organisation = Organisation.objects.get(pk=approval.organisation_id)
    rating, limitation = rating.strip(), limitation.strip()
    if not approval.held:
        raise RefusedError("A Line Is Added to the Scope of an Approval Held")
    if scope_class not in CLASSES[approval.approval]:
        raise RefusedError(f"{scope_class} Is Not a Class of a {approval.approval} Scope of Work")
    if not rating:
        raise RefusedError("A Line of the Scope of Work Names Its Rating")
    if in_scope_from is not None and in_scope_from > _today():
        raise RefusedError("In Scope From Is Not After Today")
    which = applies(approval.approval, scope_class)
    values = {
        column: _value(word, column, which[column])
        for column, word in (
            ("maintenance", maintenance),
            ("management", management),
            ("review", review),
        )
    }
    if approval.approval == ApprovalType.PART_CAMO and not values["management"]:
        raise RefusedError("A Part-CAMO Scope of Work Is of Aircraft It Manages")
    held = recorded_privileges(approval, organisation)
    for column, privilege in _COLUMN_PRIVILEGE[approval.approval].items():
        if values[column] and privilege not in held:
            raise RefusedError(
                f"{COLUMN_NAMES[column]} Is Within the Scope Only With the {privilege} Privilege"
            )
    try:
        with transaction.atomic():
            return ScopeLine.objects.create(
                organisation_id=approval.organisation_id,
                approval=approval,
                scope_class=scope_class,
                rating=rating,
                limitation=limitation,
                in_scope_from=in_scope_from,
                **values,
            )
    except IntegrityError as error:
        raise RefusedError("This Line Does Not Agree With the Approval") from error


@transaction.atomic
def remove_line(line: ScopeLine, *, on: date) -> ScopeLine:
    """Record that a line was taken out of the scope of work. The line stays (REQ-684)."""
    line = ScopeLine.objects.select_for_update().get(pk=line.pk)
    if line.removed_on is not None:
        raise RefusedError("This Line Has Already Been Removed From the Scope")
    if on > _today():
        raise RefusedError("Removed From Scope Is Not After Today")
    if line.in_scope_from is not None and on < line.in_scope_from:
        raise RefusedError("A Line Is Not Removed Before It Came Into the Scope")
    line.removed_on = on
    line.save(update_fields=["removed_on"])
    return line
