"""The records of the Management System (REQ-511 to REQ-532).

Hazards and their risk (CAP 795), actions from hazards and from findings,
and the compliance monitoring programme: audit cycles, audits and the
findings raised from them. Every one is a record under ADR-0002.
"""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.management_system.findings import FindingRecord
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person

_SCALE = Q(severity_now__gte=1, severity_now__lte=5, likelihood_now__gte=1, likelihood_now__lte=5)
_SCALE_AFTER = Q(
    severity_after__gte=1, severity_after__lte=5, likelihood_after__gte=1, likelihood_after__lte=5
)


class AuditCycle(Record):
    """One cycle of the audit programme, of at most 12 months (REQ-524)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    starts_on = models.DateField("First Day")
    ends_on = models.DateField("Last Day")

    class Meta:
        ordering = ["-starts_on"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_on__gt=F("starts_on")), name="audit_cycle_ends_after_it_starts"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.starts_on} to {self.ends_on}"


class AuditKind(models.TextChoices):
    """How an audit is carried out (AMC1 CAO.A.100(b); AMC2 145.A.200(a)(6)(c))."""

    PLANNED = "Planned", "Planned"
    UNANNOUNCED = "Unannounced", "Unannounced"


class Audit(Record):
    """One audit of the programme: its area, plan, auditor and completion (REQ-524 to REQ-526)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    cycle = models.ForeignKey(AuditCycle, on_delete=models.PROTECT, related_name="audits")
    area = models.CharField("Area", max_length=200)
    planned_on = models.DateField("Planned")
    kind = models.CharField("Audit Type", max_length=20, choices=AuditKind.choices)
    auditor = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="+", verbose_name="Auditor"
    )
    responsible = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="+", verbose_name="Responsible for the Area"
    )
    completed_on = models.DateField("Completed", null=True, blank=True)
    report = models.TextField("What Was Checked", blank=True)

    class Meta:
        ordering = ["planned_on", "area"]
        constraints = [
            # GM1 CAO.A.100(a)(b): audits are carried out by personnel not
            # responsible for what is audited (REQ-525).
            models.CheckConstraint(
                condition=~Q(auditor=F("responsible")) & ~Q(area="") & Q(kind__in=AuditKind.values),
                name="audit_auditor_is_independent_of_the_area",
            ),
        ]

    def __str__(self) -> str:
        return self.area


class Finding(FindingRecord):
    """A finding of the organisation's own compliance monitoring, raised from an audit."""

    audit = models.ForeignKey(Audit, on_delete=models.PROTECT, related_name="findings")

    class Meta(FindingRecord.Meta):
        constraints = [
            *FindingRecord.Meta.constraints,
            models.CheckConstraint(
                condition=Q(due_on__gt=F("raised_on")), name="internal_finding_due_after_raised"
            ),
        ]


class Hazard(Record):
    """A hazard, its risk before and after mitigation, and who verified it (REQ-511 to REQ-515)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Reference", max_length=20)
    title = models.CharField("Hazard", max_length=300)
    source = models.CharField("Source", max_length=200)
    raised_on = models.DateField("Raised")
    existing_controls = models.TextField("Controls in Place")
    severity_now = models.PositiveSmallIntegerField("Severity Now")
    likelihood_now = models.PositiveSmallIntegerField("Likelihood Now")
    further_mitigation = models.TextField("Further Mitigation")
    severity_after = models.PositiveSmallIntegerField("Severity After Mitigation")
    likelihood_after = models.PositiveSmallIntegerField("Likelihood After Mitigation")
    owner = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="+", verbose_name="Owner"
    )
    due_on = models.DateField("Mitigation Due")
    assessed_by = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="+", verbose_name="Assessed By"
    )
    second_assessor = models.ForeignKey(
        Person,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
        verbose_name="Second Assessment",
    )
    second_assessed_on = models.DateField("Second Assessment Made", null=True, blank=True)
    endorsed_by = models.ForeignKey(
        Person,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
        verbose_name="Endorsed By",
    )
    endorsed_on = models.DateField("Endorsed", null=True, blank=True)
    last_review_on = models.DateField("Last Review")
    next_review_on = models.DateField("Next Review")
    mitigated_on = models.DateField("Mitigation in Place", null=True, blank=True)

    class Meta:
        ordering = ["-raised_on", "-reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"], name="hazard_reference_once"
            ),
            models.CheckConstraint(
                condition=_SCALE & _SCALE_AFTER & ~Q(reference="") & ~Q(title=""),
                name="hazard_risk_is_on_the_scales_of_cap_795",
            ),
            # CAP 795, Risk Assessment: verified by at least one other person (REQ-513).
            models.CheckConstraint(
                condition=Q(second_assessor__isnull=True, second_assessed_on__isnull=True)
                | (
                    Q(second_assessor__isnull=False, second_assessed_on__isnull=False)
                    & ~Q(second_assessor=F("assessed_by"))
                ),
                name="hazard_second_assessment_is_by_another",
            ),
            models.CheckConstraint(
                condition=Q(endorsed_by__isnull=True, endorsed_on__isnull=True)
                | Q(endorsed_by__isnull=False, endorsed_on__isnull=False),
                name="hazard_endorsement_has_its_day",
            ),
            models.CheckConstraint(
                condition=Q(next_review_on__gt=F("last_review_on"))
                & Q(last_review_on__gte=F("raised_on")),
                name="hazard_reviews_follow_one_another",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class Action(Record):
    """An action from a hazard, a finding, or both (REQ-520 to REQ-522)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    text = models.CharField("Action", max_length=300)
    hazard = models.ForeignKey(
        Hazard, on_delete=models.PROTECT, related_name="actions", null=True, blank=True
    )
    finding = models.ForeignKey(
        Finding, on_delete=models.PROTECT, related_name="actions", null=True, blank=True
    )
    owner = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="+", verbose_name="Owner"
    )
    due_on = models.DateField("Due")
    done_on = models.DateField("Done", null=True, blank=True)
    done_note = models.TextField("What Was Done", blank=True)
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
        ordering = ["due_on", "text"]
        constraints = [
            models.CheckConstraint(
                condition=(Q(hazard__isnull=False) | Q(finding__isnull=False)) & ~Q(text=""),
                name="action_comes_from_a_hazard_or_a_finding",
            ),
            models.CheckConstraint(
                condition=Q(done_on__isnull=False) | Q(done_note=""),
                name="action_note_is_of_a_done_action",
            ),
            models.CheckConstraint(
                condition=Q(verified_on__isnull=True, verified_by__isnull=True)
                | (
                    Q(verified_on__isnull=False, verified_by__isnull=False, done_on__isnull=False)
                    & ~Q(verified_by=F("owner"))
                    & Q(verified_on__gte=F("done_on"))
                ),
                name="action_verified_after_done_by_another",
            ),
        ]

    def __str__(self) -> str:
        return self.text


class Occurrence(Record):
    """External occurrence and recorded follow-up (REQ-501 to REQ-505)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Reference", max_length=24)
    aircraft = models.ForeignKey(
        "aircraft.Aircraft", on_delete=models.PROTECT, null=True, blank=True
    )
    description = models.TextField("What Was Found")
    identified_at = models.DateTimeField("Identified")
    reporter_notified_at = models.DateTimeField("Reporter Notification", null=True, blank=True)
    identified_by = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="+")
    exceptional_circumstances = models.TextField("Exceptional Circumstances", blank=True)
    followed_on = models.DateField("Follow-Up Sent", null=True, blank=True)
    preventive_action = models.TextField("Preventive Action", blank=True)
    no_follow_up_reason = models.TextField("Why No Follow-Up Is Needed", blank=True)

    class Meta:
        ordering = ["-identified_at", "reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"], name="occurrence_reference_once"
            ),
            models.CheckConstraint(
                condition=~Q(description="") & ~Q(reference=""), name="occurrence_has_description"
            ),
            models.CheckConstraint(
                condition=(
                    Q(followed_on__isnull=True, preventive_action="")
                    | (
                        Q(followed_on__isnull=False, no_follow_up_reason="")
                        & ~Q(preventive_action="")
                    )
                ),
                name="occurrence_follow_up_has_outcome",
            ),
        ]


class Recipient(models.TextChoices):
    AUTHORITY = "Civil Aviation Authority", "Civil Aviation Authority"
    DESIGN = "Design Approval Holder", "Design Approval Holder"
    OWNER = "Owner", "Owner"
    CAMO = (
        "Continuing Airworthiness Management Organisation",
        "Continuing Airworthiness Management Organisation",
    )
    CAO = "Combined Airworthiness Organisation", "Combined Airworthiness Organisation"
    OPERATOR = "Operator", "Operator"


class OccurrenceSending(Record):
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    occurrence = models.ForeignKey(Occurrence, on_delete=models.PROTECT, related_name="sendings")
    recipient = models.CharField(max_length=60, choices=Recipient.choices)
    sent_at = models.DateTimeField("Sent")
    reference = models.CharField("Sending Reference", max_length=100)

    class Meta:
        ordering = ["sent_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(recipient__in=Recipient.values) & ~Q(reference=""),
                name="occurrence_sending_known_recipient",
            ),
            models.UniqueConstraint(
                fields=["occurrence", "recipient", "sent_at", "reference"],
                name="occurrence_sending_once",
            ),
        ]


class SafetyKind(models.TextChoices):
    ERROR = "Error", "Error"
    NEAR_MISS = "Near Miss", "Near Miss"
    HAZARD = "Hazard", "Hazard"
    CONCERN = "Concern", "Concern"


class SafetyReport(Record):
    """Public receipt and de-identified assessment; original words are kept separately."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField(max_length=24)
    received_at = models.DateTimeField()
    kind = models.CharField(max_length=20, choices=SafetyKind.choices)
    title = models.CharField(max_length=300, blank=True)
    summary = models.TextField(blank=True)
    assessment = models.TextField(blank=True)
    assessed_on = models.DateField(null=True, blank=True)
    hazard = models.ForeignKey(
        Hazard, on_delete=models.PROTECT, null=True, blank=True, related_name="safety_reports"
    )
    feedback_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at", "reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"], name="safety_ref_once_per_org"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=SafetyKind.values), name="safety_report_known_kind"
            ),
            models.CheckConstraint(
                condition=Q(
                    assessed_on__isnull=True,
                    title="",
                    summary="",
                    assessment="",
                    hazard__isnull=True,
                    feedback_on__isnull=True,
                )
                | (
                    Q(assessed_on__isnull=False) & ~Q(title="") & ~Q(summary="") & ~Q(assessment="")
                ),
                name="safety_assessment_complete",
            ),
            models.CheckConstraint(
                condition=Q(feedback_on__isnull=True) | Q(feedback_on__gte=F("assessed_on")),
                name="safety_feedback_after_assessment",
            ),
        ]

    @property
    def status(self) -> str:
        if self.assessed_on is None:
            return "To Assess"
        return "In Hazard Log" if self.hazard_id else "Closed"


class SafetySubmission(Record):
    """The reporter's confidential submission and their private feedback."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    report = models.OneToOneField(SafetyReport, on_delete=models.PROTECT, related_name="submission")
    reporter = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="+", null=True
    )
    reporter_name = models.CharField(max_length=200)
    section = models.CharField(max_length=200)
    aircraft = models.ForeignKey(
        "aircraft.Aircraft", on_delete=models.PROTECT, null=True, blank=True
    )
    event_at = models.DateTimeField()
    location = models.CharField(max_length=300)
    description = models.TextField()
    prevention = models.TextField(blank=True)
    likelihood = models.CharField(max_length=20)
    outcome = models.CharField(max_length=30)
    feedback = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(description="")
                & ~Q(reporter_name="")
                & Q(likelihood__in=["Unlikely", "Probable", "Likely"])
                & Q(outcome__in=["Negligible", "Serious Incident", "Fatal Accident"]),
                name="safety_original_has_valid_details",
            ),
        ]
