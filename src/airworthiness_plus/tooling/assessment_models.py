"""Alternative tooling and tooling need evaluations (REQ-464 to REQ-467).

An alternative tool is one used in place of the tool the maintenance data names. Under
Part-CAO the organisation holds the named tools or verified equivalents listed in its
exposition (CAO.A.050(a)(1)); under Part-145 the named tool is used unless an
alternative is agreed by the Civil Aviation Authority through an exposition procedure
(145.A.40(a)). Each step of the assessment is added once, with its evidence.

A tooling need evaluation lists, for one type rating, the tool each task needs, its
control and how it is met: held, by a released alternative, through the procedure for
tools used only occasionally (CAO.A.050(a)(2)), or not yet available.
"""

from django.db import models
from django.db.models import Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class AlternativeStep(models.TextChoices):
    """The steps of the Alternative Tooling board, in its order."""

    SPECIFICATION = "Technical Specification", "Technical Specification"
    ACQUISITION = "Acquisition", "Acquisition"
    ACCEPTANCE = "Acceptance", "Acceptance"
    VALIDATION = "Validation", "Validation"
    EQUIVALENCE = "Equivalence Statement", "Equivalence Statement"
    EXPOSITION = "Exposition", "Exposition"
    TASK_CARD = "Task Card Updated", "Task Card Updated"


STEPS = tuple(AlternativeStep)


class AlternativeOutcome(models.TextChoices):
    RELEASED = "Released", "Released"
    REJECTED = "Rejected", "Rejected"


class AlternativeToolAssessment(Record):
    """The assessment of one tool used in place of one the maintenance data names."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Reference", max_length=20)
    approval = models.ForeignKey(
        "organisations.Approval", on_delete=models.PROTECT, related_name="+"
    )
    approval_reference = models.CharField("Approval Reference", max_length=40)
    named_tool = models.CharField("Tool in the Maintenance Data", max_length=200)
    data_reference = models.CharField("Maintenance Data and Revision", max_length=200)
    alternative = models.CharField("Alternative Tool", max_length=200)
    assessor = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    assessor_name = models.CharField("Assessed By at Recording", max_length=200)
    assessor_licence = models.CharField("Licence at Recording", max_length=100, blank=True)
    started_on = models.DateField("Started On")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_on", "-reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"], name="alternative_tool_reference_once"
            ),
            models.CheckConstraint(
                condition=Q(reference__regex=r"^[0-9]{4}-A[0-9]{2,}$")
                & ~Q(named_tool="")
                & ~Q(data_reference="")
                & ~Q(alternative="")
                & ~Q(assessor_name=""),
                name="alternative_tool_assessment_is_identified",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.alternative}"

    @property
    def assessor_text(self) -> str:
        return ", ".join(part for part in (self.assessor_name, self.assessor_licence) if part)


class AlternativeToolStep(Record):
    """One step of an assessment, recorded once with its evidence."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    assessment = models.ForeignKey(
        AlternativeToolAssessment, on_delete=models.PROTECT, related_name="steps"
    )
    step = models.CharField("Step", max_length=30, choices=AlternativeStep.choices)
    done_on = models.DateField("Done On")
    satisfactory = models.BooleanField("Satisfactory")
    evidence = models.CharField("Evidence", max_length=400)
    tool = models.ForeignKey(
        "tooling.Tool", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["done_on", "recorded_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "step"], name="alternative_tool_step_once"
            ),
            models.CheckConstraint(
                condition=Q(step__in=AlternativeStep.values)
                & ~Q(evidence="")
                & (~Q(step=AlternativeStep.ACCEPTANCE) | Q(tool__isnull=False)),
                name="alternative_tool_step_has_evidence_and_accepted_tool",
            ),
        ]


class AlternativeToolDecision(Record):
    """Whether the alternative was released for use or rejected. Recorded once."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    assessment = models.OneToOneField(
        AlternativeToolAssessment, on_delete=models.PROTECT, related_name="decision"
    )
    outcome = models.CharField("Outcome", max_length=20, choices=AlternativeOutcome.choices)
    decided_on = models.DateField("Decided On")
    reason = models.CharField("Reason", max_length=400)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(outcome__in=AlternativeOutcome.values) & ~Q(reason=""),
                name="alternative_tool_decision_has_outcome_and_reason",
            ),
        ]


class NeedControl(models.TextChoices):
    """The control the named tool needs, as the Tools and Equipment board gives them."""

    CALIBRATION = "Calibration", "Calibration"
    SERVICING = "Servicing", "Servicing"
    BEFORE_USE = "Inspection Before Use", "Inspection Before Use"
    NONE = "No Control", "No Control"


class Availability(models.TextChoices):
    HELD = "Held", "Held"
    ALTERNATIVE = "Alternative Tool", "Alternative Tool"
    ACCESS = "Access Procedure", "Access Procedure"
    NOT_YET = "Not Yet Available", "Not Yet Available"


class ToolingEvaluation(Record):
    """One evaluation of the tools needed for one type rating."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    type_rating = models.CharField("Type Rating", max_length=200)
    approval = models.ForeignKey(
        "organisations.Approval", on_delete=models.PROTECT, related_name="+"
    )
    approval_reference = models.CharField("Approval Reference", max_length=40)
    evaluated_on = models.DateField("Evaluated On")
    evaluator = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    evaluator_name = models.CharField("Evaluated By at Recording", max_length=200)
    basis = models.CharField("Scope of the Evaluation", max_length=300)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["type_rating", "-evaluated_on", "-recorded_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(type_rating="") & ~Q(basis="") & ~Q(evaluator_name=""),
                name="tooling_evaluation_has_type_scope_and_evaluator",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.type_rating}, {self.evaluated_on}"


class ToolingNeed(Record):
    """One task of an evaluation: the tool the data names, its control and how it is met."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    evaluation = models.ForeignKey(
        ToolingEvaluation, on_delete=models.PROTECT, related_name="needs"
    )
    task = models.CharField("Task", max_length=200)
    data_reference = models.CharField("Maintenance Data Reference", max_length=200)
    named_tool = models.CharField("Tool in the Maintenance Data", max_length=200)
    control = models.CharField("Control", max_length=30, choices=NeedControl.choices)
    occasional = models.BooleanField("Used Only Occasionally")
    availability = models.CharField("Available As", max_length=30, choices=Availability.choices)
    tool = models.ForeignKey(
        "tooling.Tool", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    assessment = models.ForeignKey(
        AlternativeToolAssessment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    arrangement = models.CharField("Arrangement", max_length=300, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["task", "recorded_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(task="")
                & ~Q(data_reference="")
                & ~Q(named_tool="")
                & Q(control__in=NeedControl.values)
                & (
                    Q(availability=Availability.HELD, tool__isnull=False, assessment__isnull=True)
                    | Q(availability=Availability.ALTERNATIVE, assessment__isnull=False)
                    | (
                        Q(
                            availability=Availability.ACCESS,
                            occasional=True,
                            tool__isnull=True,
                            assessment__isnull=True,
                        )
                        & ~Q(arrangement="")
                    )
                    | Q(
                        availability=Availability.NOT_YET,
                        tool__isnull=True,
                        assessment__isnull=True,
                    )
                ),
                name="tooling_need_is_met_as_it_says",
            ),
        ]
