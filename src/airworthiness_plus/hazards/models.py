"""Hazard Log models (REQ-426 to REQ-430, REQ-437)."""

from django.db import models
from django.db.models import Q

from airworthiness_plus.compliance.models import Control
from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class HazardStatus(models.TextChoices):
    """Lifecycle status of an identified hazard."""

    AWAITING_SECOND_ASSESSMENT = "Awaiting Second Assessment", "Awaiting Second Assessment"
    MITIGATION_IN_PROGRESS = "Mitigation in Progress", "Mitigation in Progress"
    CLOSED = "Closed", "Closed"


class TreatmentStrategy(models.TextChoices):
    """ISO 31000:2018 4 Ts risk treatment options (REQ-437)."""

    TERMINATE = "Terminate", "Terminate"
    TREAT = "Treat", "Treat"
    TRANSFER = "Transfer", "Transfer"
    TOLERATE = "Tolerate", "Tolerate"


class Hazard(Record):
    """One safety or compliance hazard with CAP 795 / ISO 31000 assessment (REQ-426 to REQ-437)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Reference", max_length=40)
    title = models.CharField("Hazard", max_length=200)
    source = models.CharField("Source", max_length=200)
    scope_context = models.TextField("Scope and Context", blank=True)
    raised_on = models.DateField("Raised")
    existing_mitigation = models.TextField("Existing Mitigation", blank=True)
    inherent_severity = models.PositiveSmallIntegerField("Inherent Severity", null=True, blank=True)
    inherent_likelihood = models.PositiveSmallIntegerField(
        "Inherent Likelihood", null=True, blank=True
    )
    current_severity = models.PositiveSmallIntegerField("Current Severity")
    current_likelihood = models.PositiveSmallIntegerField("Current Likelihood")
    further_mitigation = models.TextField("Further Mitigation", blank=True)
    revised_severity = models.PositiveSmallIntegerField("Revised Severity", null=True, blank=True)
    revised_likelihood = models.PositiveSmallIntegerField(
        "Revised Likelihood", null=True, blank=True
    )
    residual_severity = models.PositiveSmallIntegerField("Residual Severity", null=True, blank=True)
    residual_likelihood = models.PositiveSmallIntegerField(
        "Residual Likelihood", null=True, blank=True
    )
    treatment_strategy = models.CharField(
        "Treatment Strategy",
        max_length=20,
        choices=TreatmentStrategy.choices,
        default=TreatmentStrategy.TREAT,
    )
    toleration_endorsed_by = models.CharField("Toleration Endorsed By", max_length=200, blank=True)
    toleration_endorsed_on = models.DateField("Toleration Endorsed", null=True, blank=True)
    bowtie_causes = models.TextField("Bowtie Causes", blank=True)
    bowtie_top_event = models.CharField("Bowtie Top Event", max_length=200, blank=True)
    bowtie_consequences = models.TextField("Bowtie Consequences", blank=True)
    owner = models.CharField("Owner", max_length=200)
    action_due_on = models.DateField("Action Due", null=True, blank=True)
    second_assessor = models.CharField("Second Assessor", max_length=200, blank=True)
    endorsed_by = models.CharField("Accountable Manager Endorsement", max_length=200, blank=True)
    endorsed_on = models.DateField("Endorsed", null=True, blank=True)
    last_reviewed_on = models.DateField("Last Reviewed", null=True, blank=True)
    next_review_on = models.DateField("Next Review", null=True, blank=True)
    status = models.CharField(
        "Status",
        max_length=40,
        choices=HazardStatus.choices,
        default=HazardStatus.AWAITING_SECOND_ASSESSMENT,
    )
    closed_on = models.DateField("Closed", null=True, blank=True)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["-raised_on", "reference", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(reference="") & ~Q(title="") & ~Q(source="") & ~Q(owner=""),
                name="hazard_has_reference_title_source_and_owner",
            ),
            models.CheckConstraint(
                condition=Q(current_severity__gte=1, current_severity__lte=5)
                & Q(current_likelihood__gte=1, current_likelihood__lte=5),
                name="hazard_current_risk_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(revised_severity__isnull=True, revised_likelihood__isnull=True)
                    | (
                        Q(revised_severity__gte=1, revised_severity__lte=5)
                        & Q(revised_likelihood__gte=1, revised_likelihood__lte=5)
                    )
                ),
                name="hazard_revised_risk_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(inherent_severity__isnull=True, inherent_likelihood__isnull=True)
                    | (
                        Q(inherent_severity__gte=1, inherent_severity__lte=5)
                        & Q(inherent_likelihood__gte=1, inherent_likelihood__lte=5)
                    )
                ),
                name="hazard_inherent_risk_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(residual_severity__isnull=True, residual_likelihood__isnull=True)
                    | (
                        Q(residual_severity__gte=1, residual_severity__lte=5)
                        & Q(residual_likelihood__gte=1, residual_likelihood__lte=5)
                    )
                ),
                name="hazard_residual_risk_in_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class HazardControlLink(Record):
    """Many-to-many link between a Hazard and a mitigating Control (REQ-437)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    hazard = models.ForeignKey(Hazard, on_delete=models.PROTECT, related_name="control_links")
    control = models.ForeignKey(Control, on_delete=models.PROTECT, related_name="hazard_links")
    barrier_role = models.CharField("Barrier Role", max_length=40, blank=True)

    class Meta:
        ordering = ["hazard_id", "control_id", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["hazard", "control"],
                name="hazard_control_link_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.hazard} -> {self.control}"
