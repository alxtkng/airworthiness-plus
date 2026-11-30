"""Recurrent training for each person (REQ-580 to REQ-589).

The person-level training record lives here so that every page that needs a
person's training, including the Aircraft Maintenance Licence pages, reads
it from one place (``training.services.person_training``). It replaces the
Phase 2 record ``people.RecurrentTraining``, which is kept unchanged and no
longer written (Decisions.md, Phase 7 Training).
"""

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person, StaffGroup
from airworthiness_rules import training as rules


class Subject(models.TextChoices):
    """The subjects of the Recurrent Training board."""

    HUMAN_FACTORS = rules.HUMAN_FACTORS.key, rules.HUMAN_FACTORS.title
    EWIS = rules.EWIS.key, rules.EWIS.title
    FUEL_TANK_SAFETY = rules.FUEL_TANK_SAFETY.key, rules.FUEL_TANK_SAFETY.title
    CONTINUATION = rules.CONTINUATION.key, rules.CONTINUATION.title


STAGES = sorted({name for cycle in rules.CYCLES for name in cycle.stage_names})


class TrainingCycle(Record):
    """The organisation's own cycle for one subject, where it differs from the default.

    With no row, the default of ``airworthiness_rules.training`` applies.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    subject = models.CharField("Training Subject", max_length=30, choices=Subject.choices)
    first_due_months = models.PositiveSmallIntegerField(
        "First Due, Months After Joining", null=True, blank=True
    )
    interval_months = models.PositiveSmallIntegerField(
        "Renewed Every, Months", null=True, blank=True
    )
    required_for = ArrayField(
        models.CharField(max_length=40, choices=StaffGroup.choices),
        verbose_name="Required For",
        default=list,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "subject"], name="training_cycle_once_per_subject"
            ),
            models.CheckConstraint(
                condition=Q(subject__in=Subject.values), name="training_cycle_subject_is_known"
            ),
            models.CheckConstraint(
                condition=(Q(first_due_months__isnull=True) | Q(first_due_months__lte=120))
                & (
                    Q(interval_months__isnull=True)
                    | Q(interval_months__gte=1, interval_months__lte=120)
                ),
                name="training_cycle_months_in_range",
            ),
        ]


class TrainingRecord(Record):
    """One completed training session of one person, as the organisation's evidence shows."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="training_records")
    subject = models.CharField("Training Subject", max_length=30, choices=Subject.choices)
    stage = models.CharField("Stage", max_length=40)
    completed_on = models.DateField("Completed On")
    evidence_reference = models.CharField("Evidence Reference", max_length=160)
    delivered_by = models.CharField("Delivered By", max_length=160, blank=True)
    due_on = models.DateField("Renewal Due On", null=True, blank=True)

    class Meta:
        ordering = ["-completed_on", "subject", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(subject__in=Subject.values)
                & Q(stage__in=STAGES)
                & ~Q(evidence_reference=""),
                name="training_record_has_known_subject_stage_and_evidence",
            ),
            models.CheckConstraint(
                condition=Q(due_on__isnull=True) | Q(due_on__gt=F("completed_on")),
                name="training_record_due_after_completion",
            ),
            models.UniqueConstraint(
                fields=["person", "subject", "stage", "completed_on"],
                name="training_record_completion_recorded_once",
            ),
        ]


class TrainingExemption(Record):
    """That a subject is not required for one person's role, with the reason."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="training_exemptions")
    subject = models.CharField("Training Subject", max_length=30, choices=Subject.choices)
    reason = models.CharField("Reason", max_length=300)
    recorded_on = models.DateField("Recorded On")
    ended_on = models.DateField("Required Again From", null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(subject__in=Subject.values) & ~Q(reason=""),
                name="training_exemption_has_subject_and_reason",
            ),
            models.CheckConstraint(
                condition=Q(ended_on__isnull=True) | Q(ended_on__gte=F("recorded_on")),
                name="training_exemption_ends_after_it_starts",
            ),
            models.UniqueConstraint(
                fields=["person", "subject"],
                condition=Q(ended_on__isnull=True),
                name="training_exemption_one_open_per_subject",
            ),
        ]


class TrainingBooking(Record):
    """A session booked for one person, in one or more subjects."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="training_bookings")
    subjects = ArrayField(
        models.CharField(max_length=30, choices=Subject.choices), verbose_name="Training"
    )
    booked_for = models.DateField("Date")
    delivered_by = models.CharField("Delivered By", max_length=160)
    cancelled_on = models.DateField("Cancelled On", null=True, blank=True)

    class Meta:
        ordering = ["booked_for", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(subjects__len__gte=1)
                & Q(subjects__contained_by=Subject.values)
                & ~Q(delivered_by=""),
                name="training_booking_has_subjects_and_provider",
            ),
        ]


class AssessmentStandard(Record):
    organisation = models.OneToOneField(Organisation, on_delete=models.PROTECT, related_name="+")
    minimum = models.PositiveSmallIntegerField(default=5)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(minimum__range=(1, 10)), name="assessment_standard_scale"
            )
        ]


class Assessment(Record):
    """One person's dated assessment. Signed answers are sealed by the service."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="competency_assessments"
    )
    assessor = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="assessments_to_conduct"
    )
    reason = models.CharField(max_length=80)
    scope = models.CharField(max_length=200)
    scheduled_on = models.DateField()
    minimum = models.PositiveSmallIntegerField(default=5)
    checks = models.JSONField(default=dict)
    answers = models.JSONField(default=dict)
    observed_on = models.DateField(null=True, blank=True)
    activity = models.TextField(blank=True)
    development = models.TextField(blank=True)
    result = models.CharField(max_length=40, blank=True)
    effect = models.CharField(max_length=50, blank=True)
    statement = models.TextField(blank=True)
    reassess_on = models.DateField(null=True, blank=True)
    signed_at = models.DateTimeField(null=True, blank=True)
    assessor_signed_on = models.DateField(null=True, blank=True)
    candidate_signed_on = models.DateField(null=True, blank=True)
    candidate_feedback = models.TextField(blank=True)
    evidence_reference = models.CharField(max_length=160, blank=True)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(person=F("assessor")) & Q(minimum__range=(1, 10)),
                name="assessment_distinct_people_and_scale",
            ),
            models.UniqueConstraint(
                fields=["person", "reason", "scheduled_on", "scope"], name="assessment_booked_once"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.person.full_name}, {self.reason}, {self.scheduled_on}"


class SupportMeasure(Record):
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="measures")
    kind = models.CharField(max_length=40)
    need = models.CharField(max_length=400)
    progress = models.CharField(max_length=400, blank=True)
    due_on = models.DateField()
    completed_on = models.DateField(null=True, blank=True)


class AbilityChange(Record):
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="+")
    reported_on = models.DateField()
    change = models.CharField(max_length=300)
    next_step = models.CharField(max_length=300)
    assessment = models.ForeignKey(
        Assessment, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
