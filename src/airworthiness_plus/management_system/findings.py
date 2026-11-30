"""The shape of a finding, shared by internal and authority findings (REQ-530).

A finding of the organisation's own compliance monitoring and a finding of
the Civil Aviation Authority are answered the same way: the root cause
and contributing factors, a correction, a corrective action plan, the
plan accepted, the action done, and verification (CAO.A.115(c);
CAMO.A.150(a); 145.A.95(a); AMC1 CAO.A.100(a)). ``FindingRecord`` is that
shape as an abstract record, and ``status`` and ``check_verification`` are
its rules. A concrete finding adds what it was raised from: an internal
audit here (``models.Finding``), an audit of the authority under Oversight.
"""

from dataclasses import dataclass
from datetime import date

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person


class Level(models.TextChoices):
    """The two levels of a finding (CAO.A.115(a), (b); CAMO.B.350(b), (c); 145.B.350(b), (d))."""

    LEVEL_1 = "Level 1", "Level 1"
    LEVEL_2 = "Level 2", "Level 2"


# What each level means and the response to it, as the Compliance Monitoring
# board's Finding Levels table gives them, in the words of CAO.A.115 and
# CAO.B.060 for a Part-CAO.
LEVELS = (
    (
        Level.LEVEL_1,
        "Significant Non-Compliance That Lowers the Safety Standard and Seriously Hazards "
        "Flight Safety",
        "Immediate Action; the Civil Aviation Authority Limits, Suspends or Revokes the Approval",
        "CAO.A.115(a), CAO.B.060(a)(1)",
    ),
    (
        Level.LEVEL_2,
        "Non-Compliance That May Lower the Safety Standard and Possibly Hazard Flight Safety",
        "Corrective Action Within the Period Set, at Most 3 Months for the Civil Aviation "
        "Authority's Own, Extendable With a Plan",
        "CAO.A.115(b), CAO.B.060(a)(2)",
    ),
)

OPEN, AWAITING_VERIFICATION, CLOSED = "Open", "Awaiting Verification", "Closed"


class FindingRecord(Record):
    """A finding and its answer. Abstract: a concrete finding says what raised it."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Reference", max_length=20)
    title = models.CharField("Finding", max_length=300)
    level = models.CharField("Level", max_length=10, choices=Level.choices)
    raised_on = models.DateField("Raised")
    due_on = models.DateField("Corrective Action Due")
    owner = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="+", verbose_name="Owner"
    )
    root_cause = models.TextField("Root Cause", blank=True)
    correction = models.TextField("Correction", blank=True)
    corrective_action_plan = models.TextField("Corrective Action Plan", blank=True)
    plan_accepted_on = models.DateField("Plan Accepted", null=True, blank=True)
    submitted_on = models.DateField("Corrective Action Done", null=True, blank=True)
    verified_on = models.DateField("Verified", null=True, blank=True)
    verified_by = models.ForeignKey(
        Person,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
        verbose_name="Verified By",
    )

    class Meta:
        abstract = True
        ordering = ["-raised_on", "-reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"], name="%(class)s_reference_once"
            ),
            models.CheckConstraint(
                condition=Q(level__in=Level.values)
                & ~Q(reference="")
                & ~Q(title="")
                & Q(due_on__gt=F("raised_on")),
                name="%(class)s_level_reference_and_due_after_raised",
            ),
            # Verification is by someone other than the owner, on a day with a name.
            models.CheckConstraint(
                condition=Q(verified_on__isnull=True, verified_by__isnull=True)
                | (
                    Q(verified_on__isnull=False, verified_by__isnull=False)
                    & ~Q(verified_by=F("owner"))
                    & Q(verified_on__gte=F("raised_on"))
                ),
                name="%(class)s_verified_by_another_with_a_day",
            ),
            models.CheckConstraint(
                condition=Q(plan_accepted_on__isnull=True) | ~Q(corrective_action_plan=""),
                name="%(class)s_plan_accepted_has_a_plan",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


@dataclass(frozen=True)
class FindingStatus:
    """Where a finding stands: its word, and whether its due day has passed."""

    word: str
    overdue: bool
    days_left: int | None


def status(finding: FindingRecord, today: date) -> FindingStatus:
    """Return Open, Awaiting Verification or Closed, and whether it is Overdue (REQ-529)."""
    if finding.verified_on is not None:
        return FindingStatus(CLOSED, False, None)
    word = AWAITING_VERIFICATION if finding.submitted_on is not None else OPEN
    left = (finding.due_on - today).days
    return FindingStatus(word, left < 0, left)


class RefusedError(ValueError):
    """What was asked does not agree with the record. The message says why."""


def check_verification(finding: FindingRecord, *, by: Person, on: date) -> None:
    """Refuse a verification by the owner, before the finding was raised, or twice (REQ-529)."""
    if finding.verified_on is not None:
        raise RefusedError("This Finding Is Already Verified")
    if by.pk == finding.owner_id:
        raise RefusedError("A Finding Is Verified by Someone Other Than Its Owner")
    if on < finding.raised_on:
        raise RefusedError("A Finding Is Verified on or After the Day It Was Raised")
