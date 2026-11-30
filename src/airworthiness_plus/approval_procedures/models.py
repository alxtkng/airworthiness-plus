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


class ProcedureRecord(Record):
    """An immutable procedure record with its historic approval and named operator."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    approval = models.ForeignKey(
        "organisations.Approval", on_delete=models.PROTECT, related_name="+"
    )
    approval_reference = models.CharField("Approval Reference", max_length=40)
    dated = models.DateField("Recorded On")
    by = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    by_name = models.CharField("Person at Recording", max_length=200)

    class Meta:
        abstract = True
        ordering = ["-dated", "pk"]


class EngagedBy(models.TextChoices):
    HOST = "Host Organisation", "Host Organisation"
    CONTINUING = (
        "Continuing Airworthiness Organisation or Person",
        "Continuing Airworthiness Organisation or Person",
    )
    OTHER = "Other Contracting Party", "Other Contracting Party"


class ReleaseBasis(models.TextChoices):
    TEAM = "External Team Approval", "External Team Approval"
    HOST = "Host Organisation Approval", "Host Organisation Approval"


class ExternalTeam(ProcedureRecord):
    """One agreement for an outside team's work at the organisation's facilities."""

    team = models.CharField("External Working Team", max_length=200)
    facility = models.CharField("Facility", max_length=200)
    scope = models.CharField("Work Order and Scope", max_length=400)
    engaged_by = models.CharField("Contracting Party", max_length=60, choices=EngagedBy.choices)
    release_basis = models.CharField(
        "Release Responsibility", max_length=40, choices=ReleaseBasis.choices
    )
    external_approval = models.CharField(
        "External Team Approval Reference", max_length=40, blank=True
    )
    hazards = models.TextField("Hazards of Concurrent Work")
    controls = models.TextField("Controls and Coordination")
    arrangements = models.TextField("Oversight and Release Arrangements")

    class Meta(ProcedureRecord.Meta):
        constraints = [
            models.CheckConstraint(
                condition=Q(engaged_by__in=EngagedBy.values)
                & (
                    (Q(release_basis=ReleaseBasis.TEAM) & ~Q(external_approval=""))
                    | Q(release_basis=ReleaseBasis.HOST, external_approval="")
                )
                & ~Q(team="")
                & ~Q(facility="")
                & ~Q(scope="")
                & ~Q(hazards="")
                & ~Q(controls="")
                & ~Q(arrangements=""),
                name="external_team_agreement_and_release_basis",
            ),
        ]


class Concession(ProcedureRecord):
    """A proposed deviation from a procedure in the approved exposition (CAP 2375 3.16)."""

    title = models.CharField("Object of Concession", max_length=200)
    procedure = models.CharField("Exposition Procedure and Revision", max_length=200)
    justification = models.TextField("Justification")
    conditions = models.TextField("Compensating Conditions")
    compliance = models.TextField("How Regulatory Requirements Remain Satisfied")
    valid_from = models.DateField("Valid From")
    valid_to = models.DateField("Valid Until")

    class Meta(ProcedureRecord.Meta):
        constraints = [
            models.CheckConstraint(
                condition=Q(valid_to__gte=models.F("valid_from"))
                & ~Q(title="")
                & ~Q(procedure="")
                & ~Q(justification="")
                & ~Q(conditions="")
                & ~Q(compliance=""),
                name="concession_bounded_to_procedure",
            ),
        ]


class ConcessionStage(models.TextChoices):
    VALIDATED = "Internally Validated", "Internally Validated"
    APPROVED = (
        "Approved by the Civil Aviation Authority",
        "Approved by the Civil Aviation Authority",
    )
    REFUSED = "Refused by the Civil Aviation Authority", "Refused by the Civil Aviation Authority"
    CLOSED = "Follow-Up Completed", "Follow-Up Completed"


class ConcessionStep(ProcedureRecord):
    """An internal validation, authority response or subsequent compliance follow-up."""

    case = models.ForeignKey(Concession, on_delete=models.PROTECT, related_name="steps")
    kind = models.CharField("Progress", max_length=60, choices=ConcessionStage.choices)
    evidence = models.TextField("Decision, Evidence and Reference")
    granted_from = models.DateField("Approved From", blank=True, null=True)
    granted_to = models.DateField("Approved Until", blank=True, null=True)
    granted_conditions = models.TextField("Conditions in the Authority Decision", blank=True)
    position = models.PositiveSmallIntegerField(editable=False, default=0)

    class Meta(ProcedureRecord.Meta):
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["case", "position"], name="concession_one_step_per_position"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=ConcessionStage.values) & ~Q(evidence=""),
                name="concession_step_has_evidence",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        kind=ConcessionStage.APPROVED,
                        granted_from__isnull=False,
                        granted_to__isnull=False,
                        granted_to__gte=models.F("granted_from"),
                    )
                    & ~Q(granted_conditions="")
                )
                | (
                    ~Q(kind=ConcessionStage.APPROVED)
                    & Q(granted_from__isnull=True, granted_to__isnull=True, granted_conditions="")
                ),
                name="concession_only_effective_on_authority_terms",
            ),
        ]


class DesignKind(models.TextChoices):
    MODIFICATION = "Modification", "Modification"
    REPAIR = "Repair", "Repair"


class EngineeringDesign(ProcedureRecord):
    """A revision of a proposed design submitted through the CAME 1.9 procedure."""

    title = models.CharField("Design", max_length=200)
    category = models.CharField("Kind of Design", max_length=20, choices=DesignKind.choices)
    revision = models.CharField("Design Reference and Revision", max_length=120)
    applicability = models.TextField("Applicable Types and Configurations")
    aircraft = models.ForeignKey(
        "aircraft.Aircraft", on_delete=models.PROTECT, related_name="+", blank=True, null=True
    )
    documents = models.TextField("Supporting Documents and Forms")

    class Meta(ProcedureRecord.Meta):
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=DesignKind.values)
                & ~Q(title="")
                & ~Q(revision="")
                & ~Q(applicability="")
                & ~Q(documents=""),
                name="engineering_design_has_revision_and_data",
            ),
        ]


class DesignStage(models.TextChoices):
    ACCEPTED = "Accepted for Submission", "Accepted for Submission"
    SUBMITTED = (
        "Submitted to the Civil Aviation Authority",
        "Submitted to the Civil Aviation Authority",
    )
    APPROVED = (
        "Approved by the Civil Aviation Authority",
        "Approved by the Civil Aviation Authority",
    )
    REFUSED = "Refused by the Civil Aviation Authority", "Refused by the Civil Aviation Authority"


class EngineeringDesignStep(ProcedureRecord):
    """The named acceptance, actual submission or subsequent authority decision."""

    case = models.ForeignKey(EngineeringDesign, on_delete=models.PROTECT, related_name="steps")
    kind = models.CharField("Progress", max_length=60, choices=DesignStage.choices)
    evidence = models.TextField("Decision, Evidence and Reference")
    position = models.PositiveSmallIntegerField(editable=False, default=0)

    class Meta(ProcedureRecord.Meta):
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["case", "position"], name="design_one_step_per_position"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=DesignStage.values) & ~Q(evidence=""),
                name="design_step_has_evidence",
            ),
        ]
