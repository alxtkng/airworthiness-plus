"""The organisation record and the approvals it holds (REQ-001, REQ-200)."""

from datetime import date
from decimal import Decimal

from django.contrib.postgres.fields import ArrayField
from django.db import connections, models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record


class ApprovalType(models.TextChoices):
    """An approval an organisation may hold (Decisions.md, Canvas Build, decision 1)."""

    PART_CAO = "Part-CAO", "Part-CAO"
    PART_CAMO = "Part-CAMO", "Part-CAMO"
    PART_145 = "Part-145", "Part-145"


class Privilege(models.TextChoices):
    """The privileges of a Part-CAO, CAO.A.095(a) to (d)."""

    MAINTENANCE = "Maintenance", "Maintenance"
    CONTINUING_AIRWORTHINESS_MANAGEMENT = (
        "Continuing Airworthiness Management",
        "Continuing Airworthiness Management",
    )
    AIRWORTHINESS_REVIEW = "Airworthiness Review", "Airworthiness Review"
    PERMIT_TO_FLY = "Permit to Fly", "Permit to Fly"


class Organisation(Record):
    """One approved organisation. Every other record belongs to exactly one (REQ-002).

    ``approval_type`` and ``approval_reference`` are the approval the
    organisation was set up with. Its certificates carry that reference
    (REQ-110). Every approval it holds, that one among them, is an
    ``Approval`` record (REQ-200).
    """

    name = models.CharField(max_length=200)
    approval_type = models.CharField(
        max_length=20, choices=ApprovalType.choices, default=ApprovalType.PART_CAO
    )
    approval_reference = models.CharField(max_length=40)
    # CAA Form 15c carries the organisation's name, address and approval reference.
    address = models.CharField(max_length=300, blank=True)
    privileges = ArrayField(models.CharField(max_length=40, choices=Privilege.choices))
    scope_of_work = models.TextField()
    # How close a limit must be to count as Due Soon (REQ-055). Ours, not the
    # regulation's, and each organisation may set its own.
    due_soon_days = models.PositiveSmallIntegerField(default=30)
    due_soon_hours = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal("10.0"))
    due_soon_cycles = models.PositiveSmallIntegerField(default=10)
    # An earlier alert for airworthiness review certificates, in days before
    # expiry, where the organisation has turned one on (REQ-213).
    review_alert_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # The net mass change since the last weighing over which an aircraft is marked
    # for a reweigh (REQ-257). Ours: no rule read gives one, so there is no default.
    reweigh_threshold_kilograms = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    # The organisation's own default limits, in days, for a deferred defect
    # (REQ-214). ML.A.403(b) says who may defer; the regulation gives no number.
    deferral_days_non_required = models.PositiveSmallIntegerField(db_default=30)
    deferral_days_with_agreement = models.PositiveSmallIntegerField(db_default=30)
    deferral_days_certifying_staff = models.PositiveSmallIntegerField(db_default=30)
    # The Civil Aviation Authority's written approval to keep records in this
    # system, and the day the parallel run began (REQ-173, REQ-174).
    records_approval_reference = models.CharField(max_length=100, blank=True)
    records_approval_dated = models.DateField(null=True, blank=True)
    parallel_run_started_on = models.DateField(null=True, blank=True)
    # The highest certificate serial known to have been issued. It matters only
    # after a restore from backup, when certificates issued since the backup are
    # no longer in the records: the next serial still follows it (REQ-154). Set
    # by the owner of the records, never by the application, and never lowered.
    certificate_serial_floor = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            # CAO.A.095 gives the privileges of a Part-CAO: an organisation set up
            # as one has at least one. The privileges of the other approvals are
            # not yet recorded (REQ-200).
            models.CheckConstraint(
                condition=(Q(privileges__len__gte=1) | ~Q(approval_type=ApprovalType.PART_CAO))
                & Q(approval_type__in=ApprovalType.values)
                & Q(
                    privileges__contained_by=[
                        Privilege.MAINTENANCE,
                        Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT,
                        Privilege.AIRWORTHINESS_REVIEW,
                        Privilege.PERMIT_TO_FLY,
                    ]
                ),
                name="organisation_has_known_privileges",
            ),
            models.CheckConstraint(
                condition=Q(records_approval_reference="", records_approval_dated__isnull=True)
                | (~Q(records_approval_reference="") & Q(records_approval_dated__isnull=False)),
                name="organisation_records_approval_has_its_date",
            ),
            models.CheckConstraint(
                condition=Q(due_soon_hours__gte=0),
                name="organisation_due_soon_hours_not_below_zero",
            ),
            models.CheckConstraint(
                condition=Q(review_alert_days__isnull=True)
                | Q(review_alert_days__gt=F("due_soon_days")),
                name="organisation_review_alert_is_the_earlier",
            ),
            # The most each may be (REQ-212 to REQ-214). Ours, not the regulation's.
            models.CheckConstraint(
                condition=Q(due_soon_days__lte=365)
                & Q(due_soon_hours__lte=Decimal("999.9"))
                & Q(due_soon_cycles__lte=9999)
                & (Q(review_alert_days__isnull=True) | Q(review_alert_days__lte=365))
                & Q(deferral_days_non_required__lte=365)
                & Q(deferral_days_with_agreement__lte=365)
                & Q(deferral_days_certifying_staff__lte=365),
                name="organisation_settings_are_within_their_bounds",
            ),
            models.CheckConstraint(
                condition=Q(reweigh_threshold_kilograms__isnull=True)
                | Q(
                    reweigh_threshold_kilograms__gt=0,
                    reweigh_threshold_kilograms__lte=Decimal("999.9"),
                ),
                name="organisation_reweigh_threshold_above_zero_and_within_bounds",
            ),
            models.CheckConstraint(
                condition=Q(deferral_days_non_required__gte=1)
                & Q(deferral_days_with_agreement__gte=1)
                & Q(deferral_days_certifying_staff__gte=1),
                name="organisation_deferral_limits_are_at_least_a_day",
            ),
            # CAO.A.095(c): airworthiness review is open to an organisation
            # whose approval includes maintenance or continuing airworthiness
            # management.
            models.CheckConstraint(
                condition=~Q(privileges__contains=[Privilege.AIRWORTHINESS_REVIEW])
                | Q(privileges__contains=[Privilege.MAINTENANCE])
                | Q(privileges__contains=[Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT]),
                name="organisation_review_needs_maintenance_or_management",
            ),
            # CAO.A.095(d): the permit to fly privilege is open to an
            # organisation whose approval includes airworthiness review.
            models.CheckConstraint(
                condition=~Q(privileges__contains=[Privilege.PERMIT_TO_FLY])
                | Q(privileges__contains=[Privilege.AIRWORTHINESS_REVIEW]),
                name="organisation_permit_to_fly_needs_review",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ApprovalPrivilege(models.TextChoices):
    """A privilege of a Part-CAMO or a Part-145 held only when the approval says so (REQ-682).

    CAMO.A.125(d)(3): limited tasks with subcontracted organisations "as
    listed on the certificate"; CAMO.A.125(e) and (f): "may additionally be
    approved"; 145.A.75(f): "if specifically approved". Every other privilege
    of those points comes with the approval itself. The privileges of a
    Part-CAO are on the organisation record (CAO.A.095).
    """

    LIMITED_TASKS = (
        "Limited Continuing Airworthiness Tasks With Subcontracted Organisations",
        "Limited Continuing Airworthiness Tasks With Subcontracted Organisations",
    )
    AIRWORTHINESS_REVIEW = "Airworthiness Review", "Airworthiness Review"
    PERMIT_TO_FLY = "Permit to Fly", "Permit to Fly"


class Approval(Record):
    """One approval an organisation holds, with its reference (REQ-200).

    An approval is recorded once for an organisation. One that ends is kept,
    marked with the day it ended, and may be recorded as held again.
    ``privileges`` are those of a Part-CAMO or a Part-145 that need specific
    approval (REQ-682); a Part-CAO's are on the organisation.
    """

    organisation = models.ForeignKey(
        Organisation, on_delete=models.PROTECT, related_name="approvals"
    )
    approval = models.CharField("Approval", max_length=20, choices=ApprovalType.choices)
    reference = models.CharField("Approval Reference", max_length=40)
    no_longer_held_on = models.DateField("No Longer Held From", null=True, blank=True)
    privileges = ArrayField(
        models.CharField(max_length=80, choices=ApprovalPrivilege.choices),
        default=list,
        db_default=models.Value([], output_field=ArrayField(models.CharField(max_length=80))),
        blank=True,
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["organisation", "approval"], name="approval_held_once"),
            models.CheckConstraint(
                condition=Q(approval__in=ApprovalType.values) & ~Q(reference=""),
                name="approval_is_known_and_has_its_reference",
            ),
            # CAMO.A.125(d)(3), (e), (f) and 145.A.75(f) (REQ-682).
            models.CheckConstraint(
                condition=(Q(approval=ApprovalType.PART_CAO) & Q(privileges=[]))
                | (
                    Q(approval=ApprovalType.PART_CAMO)
                    & Q(
                        privileges__contained_by=[
                            ApprovalPrivilege.LIMITED_TASKS,
                            ApprovalPrivilege.AIRWORTHINESS_REVIEW,
                            ApprovalPrivilege.PERMIT_TO_FLY,
                        ]
                    )
                )
                | (
                    Q(approval=ApprovalType.PART_145)
                    & Q(privileges__contained_by=[ApprovalPrivilege.AIRWORTHINESS_REVIEW])
                ),
                name="approval_privileges_are_those_of_the_approval",
            ),
            # CAMO.A.125(f): permit to fly for an organisation holding (e).
            models.CheckConstraint(
                condition=~Q(privileges__contains=[ApprovalPrivilege.PERMIT_TO_FLY])
                | Q(privileges__contains=[ApprovalPrivilege.AIRWORTHINESS_REVIEW]),
                name="approval_permit_to_fly_needs_review",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.approval}, {self.reference}"

    @property
    def held(self) -> bool:
        """Return whether the approval is held now."""
        return self.no_longer_held_on is None

    def held_on(self, day: date) -> bool:
        """Return whether the record says the approval was held on ``day``.

        The database also uses this rule when it records an activity's approval
        reference. Before the first ending, the initial start is unknown
        and the approval is taken as held, as before (REQ-206).
        """
        return self.reference_on(day) is not None

    def reference_on(self, day: date) -> str | None:
        """Return the reference in force on the given day, if held."""
        with connections[self._state.db or "default"].cursor() as cursor:
            cursor.execute("SELECT organisations_approval_reference_on(%s, %s)", [self.pk, day])
            result = cursor.fetchone()
        return str(result[0]) if result and result[0] is not None else None


class ScopeClass(models.TextChoices):
    """A class of the scope of work (REQ-683).

    Appendix I to Part-CAO, points (b) to (e): aircraft, engine, component
    and non-destructive testing ratings. Appendix II to Part-145, point (l):
    the classes Aircraft, Engines, Components and Specialised Services,
    whose one rating is D1 Non-Destructive Testing. A Part-CAMO's scope is
    of aircraft alone (CAMO.A.125(c), (d)(1)).
    """

    AIRCRAFT = "Aircraft", "Aircraft"
    ENGINES = "Engines", "Engines"
    COMPONENTS = "Components", "Components"
    NON_DESTRUCTIVE_TESTING = "Non-Destructive Testing", "Non-Destructive Testing"


class ScopeLine(Record):
    """One line of the scope of work of an approval held (REQ-683, REQ-684).

    The board's table: the class, the rating, any limitation, and whether
    maintenance, continuing airworthiness management and airworthiness
    review are within it. Each of the three is Yes, No, or not applicable
    (empty) for this approval and class. What a line says is never altered;
    a line taken out of the scope is kept with the day it was removed.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    approval = models.ForeignKey(Approval, on_delete=models.PROTECT, related_name="scope_lines")
    scope_class = models.CharField("Class", max_length=30, choices=ScopeClass.choices)
    rating = models.CharField("Rating", max_length=200)
    limitation = models.CharField("Limitation", max_length=300, blank=True)
    maintenance = models.BooleanField("Maintenance", null=True, blank=True)
    management = models.BooleanField("Management", null=True, blank=True)
    review = models.BooleanField("Review", null=True, blank=True)
    in_scope_from = models.DateField("In Scope From", null=True, blank=True)
    removed_on = models.DateField("Removed From Scope", null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(scope_class__in=ScopeClass.values) & ~Q(rating=""),
                name="scope_line_has_its_class_and_rating",
            ),
            # Management and review are of aircraft only (REQ-683).
            models.CheckConstraint(
                condition=Q(scope_class=ScopeClass.AIRCRAFT)
                | Q(management__isnull=True, review__isnull=True),
                name="scope_line_management_and_review_are_of_aircraft",
            ),
            models.CheckConstraint(
                condition=Q(removed_on__isnull=True)
                | Q(in_scope_from__isnull=True)
                | Q(removed_on__gte=F("in_scope_from")),
                name="scope_line_removed_on_or_after_it_came_in",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.scope_class}, {self.rating}"


class ChangeCategory(models.TextChoices):
    CERTIFICATE = "certificate", "Certificate or Terms of Approval"
    NOMINATED = "nominated", "Accountable Manager or Nominated Person Requiring Prior Approval"
    CONTROL = "control", "Procedure for Changes Without Prior Approval"
    AIRCRAFT = "aircraft", "Aircraft Type Within CAO.A.105(a)(3)"
    TURBINE = "turbine", "Complete Turbine Engine Scope"
    REPORTING = "reporting", "Reporting Lines to the Accountable Manager"
    LOCATION = "location", "Additional Location Within 145.A.85(a)(5)"
    OTHER_PRIOR = "other_prior", "Other Change Requiring Prior Approval"
    OWN = "own", "Change Covered by the Approved Exposition Procedure"


class OrganisationChange(Record):
    """A proposal and dated evidence, scoped to the approval it affects."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    approval = models.ForeignKey(Approval, on_delete=models.PROTECT, related_name="+")
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=ChangeCategory.choices)
    basis = models.CharField(max_length=250)
    applied_on = models.DateField(blank=True, null=True)
    approved_on = models.DateField(blank=True, null=True)
    approval_reference = models.CharField(max_length=200, blank=True)
    made_on = models.DateField(blank=True, null=True)
    procedure_due_on = models.DateField(blank=True, null=True)
    notified_on = models.DateField(blank=True, null=True)
    notification_reference = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ["title", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=ChangeCategory.values) & ~Q(title="") & ~Q(basis=""),
                name="organisation_change_has_basis_and_category",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        category=ChangeCategory.OWN,
                        applied_on=None,
                        approved_on=None,
                        approval_reference="",
                    )
                    | (
                        ~Q(category=ChangeCategory.OWN)
                        & Q(procedure_due_on=None, notified_on=None, notification_reference="")
                    )
                ),
                name="organisation_change_evidence_matches_route",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        Q(approved_on=None, approval_reference="")
                        | (
                            Q(
                                approved_on__isnull=False,
                                applied_on__isnull=False,
                                approved_on__gte=F("applied_on"),
                            )
                            & ~Q(approval_reference="")
                        )
                    )
                    & (
                        Q(category=ChangeCategory.OWN)
                        | Q(made_on=None)
                        | Q(approved_on__isnull=False, made_on__gte=F("approved_on"))
                    )
                    & (
                        Q(notified_on=None, notification_reference="")
                        | (Q(notified_on__isnull=False) & ~Q(notification_reference=""))
                    )
                ),
                name="organisation_change_chronological_evidence",
            ),
        ]
