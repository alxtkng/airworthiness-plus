"""Append-only evidence for the investigation of work affected by a tool."""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.tooling.calibration_models import SignedCalibrationRecord
from airworthiness_plus.tooling.models import SubmittedToolRecord, unique_submission


class ImpactSearch(SignedCalibrationRecord):
    case = models.ForeignKey(
        "tooling.ToolImpactCase", on_delete=models.PROTECT, related_name="searches"
    )
    starts_on = models.DateField()
    ends_on = models.DateField()
    known_good = models.TextField(max_length=2000)
    removed = models.TextField(max_length=2000)
    sources = models.TextField(max_length=2000)
    rationale = models.TextField(max_length=2000)

    class Meta:
        ordering = ["-entered_at", "-id"]
        constraints = [
            unique_submission(),
            models.CheckConstraint(
                condition=Q(ends_on__gte=F("starts_on"), ends_on__lte=F("signed_on"))
                & ~Q(known_good="")
                & ~Q(removed="")
                & ~Q(sources="")
                & ~Q(rationale=""),
                name="impact_search_has_ordered_dates_and_sources",
            ),
        ]


class CandidateKind(models.TextChoices):
    USE = "Actual use", "Actual use"
    ISSUE = "Issue only", "Issue only"
    CLAIM = "Historical claim", "Historical claim"
    GAP = "Coverage gap", "Coverage gap"
    EXTERNAL = "External record", "External record"


class ImpactCandidate(SubmittedToolRecord):
    case = models.ForeignKey(
        "tooling.ToolImpactCase", on_delete=models.PROTECT, related_name="candidates"
    )
    search = models.ForeignKey(ImpactSearch, on_delete=models.PROTECT, related_name="candidates")
    kind = models.CharField(max_length=24, choices=CandidateKind.choices)
    use = models.ForeignKey(
        "tooling.ToolUse", null=True, on_delete=models.PROTECT, related_name="impact_candidates"
    )
    issue = models.ForeignKey(
        "tooling.ToolIssue", null=True, on_delete=models.PROTECT, related_name="impact_candidates"
    )
    claim = models.ForeignKey(
        "tooling.HistoricalToolClaim",
        null=True,
        on_delete=models.PROTECT,
        related_name="impact_candidates",
    )
    work = models.ForeignKey(
        "programme.WorkDone",
        null=True,
        on_delete=models.PROTECT,
        related_name="tool_impact_candidates",
    )
    occurred_on = models.DateField()
    period_end = models.DateField(null=True)
    subject = models.CharField(max_length=200)
    source = models.TextField(max_length=2000)
    evidence = models.TextField(max_length=2000)

    class Meta:
        ordering = ["occurred_on", "entered_at", "id"]
        constraints = [
            unique_submission(),
            models.UniqueConstraint(fields=["case", "use"], name="impact_candidate_one_per_use"),
            models.UniqueConstraint(
                fields=["case", "issue"], name="impact_candidate_one_per_issue"
            ),
            models.UniqueConstraint(
                fields=["case", "claim"], name="impact_candidate_one_per_claim"
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        kind=CandidateKind.USE,
                        use__isnull=False,
                        issue__isnull=True,
                        claim__isnull=True,
                    )
                    | Q(
                        kind=CandidateKind.ISSUE,
                        use__isnull=True,
                        issue__isnull=False,
                        claim__isnull=True,
                    )
                    | Q(
                        kind=CandidateKind.CLAIM,
                        use__isnull=True,
                        issue__isnull=True,
                        claim__isnull=False,
                    )
                    | Q(
                        kind=CandidateKind.EXTERNAL,
                        use__isnull=True,
                        issue__isnull=True,
                        claim__isnull=True,
                    )
                    | Q(
                        kind=CandidateKind.GAP,
                        use__isnull=True,
                        issue__isnull=True,
                        claim__isnull=True,
                        work__isnull=True,
                        period_end__isnull=False,
                    )
                )
                & (Q(period_end__isnull=True) | Q(period_end__gte=F("occurred_on")))
                & ~Q(subject="")
                & ~Q(source="")
                & ~Q(evidence=""),
                name="impact_candidate_has_one_valid_source",
            ),
        ]

    def __str__(self) -> str:
        return self.subject


class DispositionOutcome(models.TextChoices):
    UNRESOLVED = "Unresolved", "Unresolved"
    EXCLUDED = "Excluded", "Excluded"
    GAP_RESOLVED = "Gap resolved", "Gap resolved"
    NO_EFFECT = "No effect", "No effect"
    RECHECK = "Recheck satisfactory", "Recheck satisfactory"
    REMEDIAL_REQUIRED = "Remedial work required", "Remedial work required"
    REMEDIAL_COMPLETE = "Remedial work verified", "Remedial work verified"


class ImpactDisposition(SignedCalibrationRecord):
    candidate = models.ForeignKey(
        ImpactCandidate, on_delete=models.PROTECT, related_name="dispositions"
    )
    outcome = models.CharField(max_length=32, choices=DispositionOutcome.choices)
    evidence = models.TextField(max_length=2000)
    instruction = models.CharField(max_length=240, blank=True)
    method = models.CharField(max_length=240, blank=True)
    configuration = models.CharField(max_length=150, blank=True)
    setting = models.DecimalField(null=True, max_digits=16, decimal_places=6)
    rule = models.CharField(max_length=240, blank=True)
    measured_on = models.DateField(null=True)
    reference_tool = models.ForeignKey(
        "tooling.CalibrationReinstatement", null=True, on_delete=models.PROTECT, related_name="+"
    )
    minimum = models.DecimalField(null=True, max_digits=16, decimal_places=6)
    maximum = models.DecimalField(null=True, max_digits=16, decimal_places=6)
    measured = models.DecimalField(null=True, max_digits=16, decimal_places=6)
    uncertainty = models.DecimalField(null=True, max_digits=16, decimal_places=6)
    unit = models.CharField(max_length=24, blank=True)
    corrective_work = models.ForeignKey(
        "programme.WorkDone",
        null=True,
        on_delete=models.PROTECT,
        related_name="tool_impact_corrections",
    )

    class Meta:
        ordering = ["-entered_at", "-id"]
        constraints = [
            unique_submission(),
            models.CheckConstraint(
                condition=Q(outcome__in=DispositionOutcome.values) & ~Q(evidence=""),
                name="impact_disposition_has_outcome_and_evidence",
            ),
        ]


class FollowUpKind(models.TextChoices):
    REWORK = "Remedial work", "Remedial work"
    VERIFY = "Independent check", "Independent check"
    LOGBOOK = "Logbook evidence", "Logbook evidence"
    SOURCE = "Source reconciliation", "Source reconciliation"
    COMMUNICATE = "Communication", "Communication"
    REPORT = "Safety reporting decision", "Safety reporting decision"
    RELEASE = "Subsequent release", "Subsequent release"


class ImpactFollowUp(SignedCalibrationRecord):
    candidate = models.ForeignKey(
        ImpactCandidate, on_delete=models.PROTECT, related_name="follow_ups"
    )
    kind = models.CharField(max_length=28, choices=FollowUpKind.choices)
    requirement = models.TextField(max_length=2000)

    class Meta:
        ordering = ["entered_at", "id"]
        constraints = [
            unique_submission(),
            models.CheckConstraint(
                condition=Q(kind__in=FollowUpKind.values) & ~Q(requirement=""),
                name="impact_follow_up_has_requirement",
            ),
        ]


class ImpactFollowUpEvidence(SignedCalibrationRecord):
    follow_up = models.OneToOneField(
        ImpactFollowUp, on_delete=models.PROTECT, related_name="verification"
    )
    evidence = models.TextField(max_length=2000)
    work = models.ForeignKey(
        "programme.WorkDone", null=True, on_delete=models.PROTECT, related_name="+"
    )
    release = models.ForeignKey(
        "releases.Release",
        null=True,
        on_delete=models.PROTECT,
        related_name="tool_impact_follow_ups",
    )

    class Meta:
        constraints = [
            unique_submission(),
            models.CheckConstraint(
                condition=~Q(evidence=""), name="impact_follow_up_has_verification"
            ),
        ]


class TransitionKind(models.TextChoices):
    CLOSED = "Closed", "Closed"
    REOPENED = "Reopened", "Reopened"


class ImpactTransition(SignedCalibrationRecord):
    case = models.ForeignKey(
        "tooling.ToolImpactCase", on_delete=models.PROTECT, related_name="transitions"
    )
    search = models.ForeignKey(ImpactSearch, on_delete=models.PROTECT, related_name="transitions")
    kind = models.CharField(max_length=12, choices=TransitionKind.choices)
    evidence = models.TextField(max_length=2000)

    class Meta:
        ordering = ["-entered_at", "-id"]
        constraints = [
            unique_submission(),
            models.CheckConstraint(
                condition=Q(kind__in=TransitionKind.values) & ~Q(evidence=""),
                name="impact_transition_has_signed_evidence",
            ),
        ]
