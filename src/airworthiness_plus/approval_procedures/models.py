"""Procedures of the exposition that only a Part-CAMO or a Part-145 holds (REQ-740 to REQ-779).

Each record is added and never changed: what follows it is a record of its own. The
database writes the names and approval references a record keeps, at the time it is
made, and refuses every update (Decisions.md, Phase 10).

Data inaccuracy reports, Part-145 exposition 2.27. 145.A.45(c): inaccurate, incomplete
or ambiguous maintenance data found by maintenance personnel is recorded as part of the
internal safety reporting scheme of 145.A.202 and notified to the author of the data.
AMC1 145.A.45(c) point 1: a record of the communication with the author is kept until the
author has clarified the issue, for example by amending the data.
"""

from django.db import models
from django.db.models import Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class Problem(models.TextChoices):
    """What is wrong with the data, in the words of 145.A.45(c)."""

    INACCURATE = "Inaccurate", "Inaccurate"
    INCOMPLETE = "Incomplete", "Incomplete"
    AMBIGUOUS = "Ambiguous", "Ambiguous"


class DataInaccuracy(Record):
    """One report of inaccurate, incomplete or ambiguous maintenance data (REQ-741)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    approval = models.ForeignKey(
        "organisations.Approval", on_delete=models.PROTECT, related_name="+"
    )
    approval_reference = models.CharField("Approval Reference", max_length=40)
    reference = models.CharField("Reference", max_length=20)
    data_set = models.ForeignKey(
        "maintenance_data.DataSet", on_delete=models.PROTECT, related_name="+"
    )
    revision = models.CharField("Revision Used", max_length=60)
    location = models.CharField("Task, Page or Paragraph", max_length=200)
    problem = models.CharField("Problem", max_length=20, choices=Problem.choices)
    description = models.CharField("What Was Found", max_length=400)
    effect = models.CharField("Effect on the Work in Progress", max_length=400)
    package = models.ForeignKey(
        "planning.WorkPackage", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    found_on = models.DateField("Found On")
    found_by = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    found_by_name = models.CharField("Found By at Recording", max_length=200)
    safety_report = models.CharField("Internal Safety Report", max_length=60)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-found_on", "-reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"], name="data_inaccuracy_reference_once"
            ),
            models.CheckConstraint(
                condition=Q(problem__in=Problem.values)
                & Q(reference__startswith="DI-")
                & ~Q(revision="")
                & ~Q(location="")
                & ~Q(description="")
                & ~Q(effect="")
                & ~Q(safety_report=""),
                name="data_inaccuracy_says_what_where_and_its_safety_report",
            ),
        ]

    def __str__(self) -> str:
        return self.reference


class FollowUp(models.TextChoices):
    """What follows a report, in order: the author is told, then the author clarifies."""

    NOTIFIED = "Notified to the Author", "Notified to the Author"
    CLARIFIED = "Clarified by the Author", "Clarified by the Author"


class DataInaccuracyFollowUp(Record):
    """The notification to the author, or the author's clarification, of a report (REQ-742)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    report = models.ForeignKey(DataInaccuracy, on_delete=models.PROTECT, related_name="follow_ups")
    kind = models.CharField("Follow-Up", max_length=40, choices=FollowUp.choices)
    dated = models.DateField("On")
    by = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    by_name = models.CharField("By at Recording", max_length=200)
    detail = models.CharField("Detail", max_length=400)
    staff_told = models.CharField("How Staff Were Told", max_length=400, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["dated", "recorded_at"]
        constraints = [
            models.UniqueConstraint(fields=["report", "kind"], name="data_inaccuracy_step_once"),
            models.CheckConstraint(
                condition=Q(kind__in=FollowUp.values)
                & ~Q(detail="")
                & (
                    Q(kind=FollowUp.NOTIFIED, staff_told="")
                    | (Q(kind=FollowUp.CLARIFIED) & ~Q(staff_told=""))
                ),
                name="data_inaccuracy_follow_up_says_what_was_done",
            ),
        ]
