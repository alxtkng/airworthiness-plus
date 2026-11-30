"""Unserviceable and unsalvageable items, and the decision on each (REQ-460 to REQ-463).

An item in quarantine is recorded once, with its class and the reason of ML.A.504
it is in. Each decision is added, never changed; the latest stands until what it
decided has been done. What was done is recorded once and ends the item's time in
quarantine. The people who decide and who dispose of unsalvageable items are named
with the dates they hold the responsibility (AMC1 CAO.A.030(m), (n)).
"""

from django.db import models
from django.db.models import Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class QuarantineClass(models.TextChoices):
    """M.A.501(a)(2), (3), 145.A.42(a)(ii), (iii), ML.A.504(a), (c)."""

    UNSERVICEABLE = "Unserviceable", "Unserviceable"
    UNSALVAGEABLE = "Unsalvageable", "Unsalvageable"


class QuarantineReason(models.TextChoices):
    """The circumstances of ML.A.504(a)(1) to (5) and the two of ML.A.504(c)."""

    LIFE = "Service Life Limit Expired", "Service Life Limit Expired"
    DIRECTIVE = (
        "Not in Compliance with Directives or Mandated Requirements",
        "Not in Compliance with Directives or Mandated Requirements",
    )
    INFORMATION = (
        "No Information to Determine Status or Eligibility",
        "No Information to Determine Status or Eligibility",
    )
    DEFECT = "Defect or Malfunction", "Defect or Malfunction"
    INCIDENT = "Involved in an Incident or Accident", "Involved in an Incident or Accident"
    CERTIFIED_LIFE = "Certified Life Limit Reached", "Certified Life Limit Reached"
    NON_REPAIRABLE = "Non-Repairable Defect or Malfunction", "Non-Repairable Defect or Malfunction"


UNSALVAGEABLE_REASONS = (QuarantineReason.CERTIFIED_LIFE, QuarantineReason.NON_REPAIRABLE)

# The point of ML.A.504 each reason is.
REASON_POINTS = {
    QuarantineReason.LIFE: "ML.A.504(a)(1)",
    QuarantineReason.DIRECTIVE: "ML.A.504(a)(2)",
    QuarantineReason.INFORMATION: "ML.A.504(a)(3)",
    QuarantineReason.DEFECT: "ML.A.504(a)(4)",
    QuarantineReason.INCIDENT: "ML.A.504(a)(5)",
    QuarantineReason.CERTIFIED_LIFE: "ML.A.504(c)",
    QuarantineReason.NON_REPAIRABLE: "ML.A.504(c)",
}


class QuarantineDuty(models.TextChoices):
    """The responsibilities a person is named for."""

    DECIDE = (
        "Decision on Unserviceable Components",
        "Decision on Unserviceable Components",
    )
    DISPOSE = (
        "Unsalvageable Components and Final Disposal",
        "Unsalvageable Components and Final Disposal",
    )
    ACCESS = "Access to the Quarantine Store", "Access to the Quarantine Store"


DUTY_POINTS = {
    QuarantineDuty.DECIDE: "AMC1 CAO.A.030(m)(1)",
    QuarantineDuty.DISPOSE: "AMC1 CAO.A.030(n)",
    QuarantineDuty.ACCESS: "CAO.A.030(b)",
}


class QuarantineDecisionKind(models.TextChoices):
    """What may be decided of an item (ML.A.504(b), (d), (e); AMC1 CAO.A.030(m)(2))."""

    MAINTAIN = "Maintain", "Maintain"
    STORE = "Store", "Store"
    MUTILATE = "Mutilate", "Mutilate"
    OWNER = "Transfer Custody to the Owner", "Transfer Custody to the Owner"
    TRAINING = "Transfer for Training or Research", "Transfer for Training or Research"
    RETURN = "Return to Supplier", "Return to Supplier"


# Which decisions each class may take. Maintaining an unsalvageable item needs the
# extended life limit or approved repair it rests on (ML.A.504(c)).
ALLOWED = {
    QuarantineClass.UNSERVICEABLE: (
        QuarantineDecisionKind.MAINTAIN,
        QuarantineDecisionKind.STORE,
        QuarantineDecisionKind.MUTILATE,
        QuarantineDecisionKind.OWNER,
        QuarantineDecisionKind.RETURN,
    ),
    QuarantineClass.UNSALVAGEABLE: (
        QuarantineDecisionKind.MAINTAIN,
        QuarantineDecisionKind.STORE,
        QuarantineDecisionKind.MUTILATE,
        QuarantineDecisionKind.TRAINING,
    ),
}

DECISION_POINTS = {
    QuarantineDecisionKind.MAINTAIN: "ML.A.504(c), AMC1 CAO.A.030(m)(2)",
    QuarantineDecisionKind.STORE: "ML.A.504(b)(1), (d)(1)",
    QuarantineDecisionKind.MUTILATE: "ML.A.504(d)(2)",
    QuarantineDecisionKind.OWNER: "ML.A.504(b)(2)",
    QuarantineDecisionKind.TRAINING: "ML.A.504(e)",
    QuarantineDecisionKind.RETURN: "Ours",
}


class QuarantineItem(Record):
    """One item held unserviceable or unsalvageable in a secure quarantine location."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    item = models.CharField("Item", max_length=200)
    identity = models.CharField("Part Number, Serial or Batch", max_length=200)
    classification = models.CharField("Class", max_length=20, choices=QuarantineClass.choices)
    reason = models.CharField("Reason", max_length=80, choices=QuarantineReason.choices)
    detail = models.CharField("What Was Found", max_length=300)
    source = models.CharField("Where It Came From", max_length=200)
    quarantined_on = models.DateField("In Quarantine Since")
    location = models.ForeignKey(
        "logistics.StoreLocation", on_delete=models.PROTECT, related_name="+"
    )
    location_name = models.CharField("Location at Recording", max_length=120)
    tag = models.CharField("Tag or Label Evidence", max_length=200)
    receipt = models.ForeignKey(
        "logistics.Receipt", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    aircraft = models.ForeignKey(
        "aircraft.Aircraft", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-quarantined_on", "item", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(item="")
                & ~Q(identity="")
                & ~Q(detail="")
                & ~Q(source="")
                & ~Q(tag="")
                & (
                    Q(
                        classification=QuarantineClass.UNSALVAGEABLE,
                        reason__in=UNSALVAGEABLE_REASONS,
                    )
                    | (
                        Q(classification=QuarantineClass.UNSERVICEABLE)
                        & ~Q(reason__in=UNSALVAGEABLE_REASONS)
                        & Q(reason__in=QuarantineReason.values)
                    )
                ),
                name="quarantine_item_class_follows_its_reason",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.item}, {self.identity}"

    @property
    def point(self) -> str:
        return REASON_POINTS[QuarantineReason(self.reason)]


class QuarantineResponsibility(Record):
    """A person named for one quarantine responsibility from a day (AMC1 CAO.A.030(m), (n))."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    person_name = models.CharField("Name at Recording", max_length=200)
    duty = models.CharField("Responsibility", max_length=60, choices=QuarantineDuty.choices)
    starts_on = models.DateField("From")
    procedure = models.CharField("Procedure", max_length=160)
    evidence = models.CharField("Appointment Evidence", max_length=300)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["duty", "-starts_on", "-recorded_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(duty__in=QuarantineDuty.values)
                & ~Q(procedure="")
                & ~Q(evidence="")
                & ~Q(person_name=""),
                name="quarantine_responsibility_has_duty_procedure_and_evidence",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.person_name}, {self.duty}"


class QuarantineResponsibilityEnd(Record):
    """The last day a named person held a quarantine responsibility. Added once."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    responsibility = models.OneToOneField(
        QuarantineResponsibility, on_delete=models.PROTECT, related_name="end"
    )
    ends_on = models.DateField("Last Day")
    reason = models.CharField("Reason", max_length=300)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(reason=""), name="quarantine_responsibility_end_has_a_reason"
            ),
        ]


class QuarantineDecision(Record):
    """One decision on an item, by the named person, kept as it was made."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    item = models.ForeignKey(QuarantineItem, on_delete=models.PROTECT, related_name="decisions")
    decision = models.CharField("Decision", max_length=40, choices=QuarantineDecisionKind.choices)
    decided_on = models.DateField("Decided On")
    decided_by = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    decided_by_name = models.CharField("Decided By at Recording", max_length=200)
    decided_by_licence = models.CharField("Licence at Recording", max_length=100, blank=True)
    responsibility = models.ForeignKey(
        QuarantineResponsibility, on_delete=models.PROTECT, related_name="+"
    )
    basis = models.CharField("Reason for the Decision", max_length=300)
    reentry_basis = models.CharField(
        "Extended Life Limit or Approved Repair", max_length=300, blank=True
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-decided_on", "-recorded_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(decision__in=QuarantineDecisionKind.values)
                & ~Q(basis="")
                & ~Q(decided_by_name=""),
                name="quarantine_decision_has_a_decision_and_a_reason",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.decision}, {self.decided_on}"

    @property
    def decided_by_text(self) -> str:
        return ", ".join(part for part in (self.decided_by_name, self.decided_by_licence) if part)

    @property
    def point(self) -> str:
        return DECISION_POINTS[QuarantineDecisionKind(self.decision)]


class QuarantineCompletion(Record):
    """What was done to carry out the decision, which ends the item's time in quarantine."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    item = models.OneToOneField(QuarantineItem, on_delete=models.PROTECT, related_name="completion")
    decision = models.OneToOneField(
        QuarantineDecision, on_delete=models.PROTECT, related_name="completion"
    )
    completed_on = models.DateField("Done On")
    done = models.CharField("What Was Done", max_length=300)
    recipient = models.CharField("Sent or Transferred To", max_length=200, blank=True)
    record_reference = models.CharField(
        "Entry in the Aircraft Continuing Airworthiness Records", max_length=200, blank=True
    )
    evidence = models.CharField("Evidence", max_length=300)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(done="") & ~Q(evidence=""),
                name="quarantine_completion_has_what_was_done_and_evidence",
            ),
        ]


# Ordering of what an item is waiting for, worst first.
STATUS_ORDER = (
    "Awaiting Decision",
    "Awaiting Mutilation",
    "Awaiting Despatch",
    "Awaiting Transfer",
    "Awaiting Return",
    "Held in Secure Area",
)
