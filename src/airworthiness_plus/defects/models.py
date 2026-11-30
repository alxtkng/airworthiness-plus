"""Defects of an aircraft, and the action taken on a repeat defect (REQ-220 to REQ-229)."""

from typing import Any

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.history.models import Record, RecordsAreNeverDeletedError
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import MaintenanceAuthorisation, Person
from airworthiness_plus.programme.models import WorkDone
from airworthiness_rules.defects import FIRST_CHAPTER, LAST_CHAPTER, MOST_DAYS


class Decision(models.TextChoices):
    """What was decided of a defect, ML.A.403(a) and (b)."""

    NOT_DEFERRABLE = "Not Deferrable", "Not Deferrable"
    DEFERRED = "Deferred", "Deferred"


class Basis(models.TextChoices):
    """Who deferred the defect, and under which point of ML.A.403(b)."""

    PILOT_NON_REQUIRED = "Pilot-in-Command", "Pilot-in-Command"
    PILOT_LIST = (
        "Pilot-in-Command, Minimum Equipment List",
        "Pilot-in-Command, Minimum Equipment List",
    )
    PILOT_WITH_AGREEMENT = "Pilot-in-Command, With Agreement", "Pilot-in-Command, With Agreement"
    CERTIFYING_STAFF = "Certifying Staff", "Certifying Staff"


# The point of ML.A.403(b) each basis is, as the Settings page gives them (REQ-214).
POINTS = {
    Basis.PILOT_NON_REQUIRED: "ML.A.403(b)(1)",
    Basis.PILOT_LIST: "ML.A.403(b)(2)",
    Basis.PILOT_WITH_AGREEMENT: "ML.A.403(b)(3)",
    Basis.CERTIFYING_STAFF: "ML.A.403(b)(4)",
}


class Defect(Record):
    """One defect of one aircraft (REQ-220).

    The decision is recorded with the defect and is never altered: who
    decided, their licence as it then stood, the day and the limit. The
    database writes the name and the licence itself and refuses any later
    change to them. Closing the defect adds the rectification; after that
    nothing of it changes.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(Aircraft, on_delete=models.PROTECT, related_name="defects")
    title = models.CharField("Defect", max_length=200)
    note = models.CharField("Note", max_length=200, blank=True)
    found_on = models.DateField("Found")
    chapter = models.PositiveSmallIntegerField("Chapter")
    section = models.CharField("ATA Section", max_length=2, blank=True)
    system = models.CharField("System", max_length=100)

    decision = models.CharField("Decision", max_length=20, choices=Decision.choices)
    basis = models.CharField("Deferred By", max_length=60, choices=Basis.choices, blank=True)
    decided_on = models.DateField("Decided")
    decided_by = models.ForeignKey(
        Person, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    maintenance_authorisation = models.ForeignKey(
        MaintenanceAuthorisation, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    scope_confirmed = models.BooleanField(default=False)
    legacy_evidence = models.CharField(
        "Signed Legacy Evidence Reference", max_length=160, blank=True
    )
    # As they stood on the day the defect was recorded, written by the database.
    decided_by_name = models.CharField(max_length=200, blank=True)
    decided_by_licence = models.CharField(max_length=100, blank=True)
    # The organisation's default for the decision, as it stood (REQ-214).
    default_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # A limit specified in the maintenance data or the minimum equipment list.
    default_started_on = models.DateField(null=True, editable=False)
    data_limit_on = models.DateField("Limit in the Maintenance Data", null=True, blank=True)
    limit_on = models.DateField("Limit", null=True, blank=True)

    rectification = models.CharField("Rectification", max_length=200, blank=True)
    closed_on = models.DateField("Closed", null=True, blank=True)
    work_done = models.ForeignKey(
        WorkDone, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["found_on", "title", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(title="")
                & ~Q(system="")
                & Q(chapter__gte=FIRST_CHAPTER, chapter__lte=LAST_CHAPTER)
                & Q(decided_on__gte=F("found_on")),
                name="defect_has_a_title_a_system_and_a_decision_not_before_it_was_found",
            ),
            models.CheckConstraint(
                condition=Q(section="") | Q(section__regex=r"^[0-9]{2}$"),
                name="defect_ata_section_is_two_digits_or_blank",
            ),
            # Not Deferrable has no basis and no limit; Deferred has both.
            models.CheckConstraint(
                condition=Q(
                    decision=Decision.NOT_DEFERRABLE,
                    basis="",
                    default_days__isnull=True,
                    data_limit_on__isnull=True,
                    limit_on__isnull=True,
                )
                | Q(
                    decision=Decision.DEFERRED,
                    basis__in=Basis.values,
                    limit_on__isnull=False,
                    limit_on__gte=F("found_on"),
                ),
                name="defect_deferred_has_a_basis_and_a_limit",
            ),
            models.CheckConstraint(
                condition=Q(default_days__isnull=True)
                | Q(default_days__gte=1, default_days__lte=MOST_DAYS),
                name="defect_default_limit_from_1_to_365_days",
            ),
            # The list gives its own limit; every other deferral has the organisation's default.
            models.CheckConstraint(
                condition=~Q(decision=Decision.DEFERRED)
                | Q(basis=Basis.PILOT_LIST, default_days__isnull=True, data_limit_on__isnull=False)
                | (~Q(basis=Basis.PILOT_LIST) & Q(default_days__isnull=False)),
                name="defect_limit_comes_from_the_list_or_the_default",
            ),
            # Certifying staff are named; a pilot is not a person of the organisation.
            models.CheckConstraint(
                condition=Q(basis=Basis.CERTIFYING_STAFF, decided_by__isnull=False)
                | Q(basis="")
                | Q(
                    basis__in=[
                        Basis.PILOT_NON_REQUIRED,
                        Basis.PILOT_LIST,
                        Basis.PILOT_WITH_AGREEMENT,
                    ],
                    decided_by__isnull=True,
                ),
                name="defect_certifying_staff_are_named_and_a_pilot_is_not",
            ),
            models.CheckConstraint(
                condition=Q(closed_on__isnull=True, rectification="", work_done__isnull=True)
                | (Q(closed_on__isnull=False, closed_on__gte=F("found_on")) & ~Q(rectification="")),
                name="defect_closed_has_a_rectification_and_a_day",
            ),
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def open(self) -> bool:
        """Return whether the defect is still to be rectified."""
        return self.closed_on is None

    @property
    def decided_by_text(self) -> str:
        """Return who decided, as recorded: Sam Patel, Part-66 B1.2, or Pilot-in-Command."""
        if self.decided_by_name:
            return ", ".join(
                part for part in (self.decided_by_name, self.decided_by_licence) if part
            )
        return self.basis if self.basis else "Not Recorded"

    @property
    def point(self) -> str:
        """Return the point of ML.A.403 the decision was made under."""
        if self.decision == Decision.NOT_DEFERRABLE:
            return "ML.A.403(a)"
        return POINTS[Basis(self.basis)]

    @property
    def system_text(self) -> str:
        """Return the system as the Repeat Defects board writes it: Chapter 33, Lights."""
        classification = f"{self.chapter:02d}-{self.section}" if self.section else str(self.chapter)
        return f"Chapter {classification}, {self.system}"


class RepeatAction(Record):
    """What was done about the same defect on one type (REQ-227).

    Added and never changed: a later action for the same type and chapter
    takes its place on the page, and the earlier one stays in the record.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    type_rating = models.CharField("Type Rating", max_length=200)
    chapter = models.PositiveSmallIntegerField("Chapter")
    action = models.CharField("Action", max_length=200)
    recorded_on = models.DateField("Recorded")
    # The action this one takes the place of, for the same type rating and chapter.
    supersedes = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="superseded_by"
    )

    class Meta:
        ordering = ["type_rating", "chapter", "recorded_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(type_rating="")
                & ~Q(action="")
                & Q(chapter__gte=FIRST_CHAPTER, chapter__lte=LAST_CHAPTER),
                name="repeat_action_has_a_type_a_chapter_and_an_action",
            ),
        ]

    def __str__(self) -> str:
        return self.action

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Add the action. One that exists is never saved again."""
        if not self._state.adding:
            raise RecordsAreNeverDeletedError("An action is added, never changed")
        super().save(*args, **kwargs)


class AircraftDrawing(Record):
    """A plotted aircraft view pinned to a named drawing revision."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(Aircraft, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Drawing Reference", max_length=100)
    revision = models.CharField(max_length=40)
    view = models.CharField("View Name", max_length=100)
    outline = models.CharField("Outline Points", max_length=1000)
    supersedes = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="superseded_by"
    )

    class Meta:
        ordering = ["reference", "view", "revision"]
        constraints = [
            models.UniqueConstraint(
                fields=["aircraft", "reference", "view", "revision"], name="unique_aircraft_drawing"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference}, {self.view}, revision {self.revision}"


class DamageEntry(Record):
    """One version of a physical finding and the evidence that supports its disposition."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(Aircraft, on_delete=models.PROTECT, related_name="+")
    drawing = models.ForeignKey(AircraftDrawing, on_delete=models.PROTECT, related_name="markers")
    title = models.CharField("Finding", max_length=200)
    found_on = models.DateField("Found On")
    frame_or_zone = models.CharField("Physical Frame or Zone", max_length=150)
    dimensions = models.CharField("Dimensions and Units", max_length=150)
    evidence = models.CharField("Finding Evidence Reference", max_length=200)
    applicable_reference = models.CharField("Applicable Reference and Revision", max_length=200)
    disposition = models.CharField(max_length=200)
    marker_x = models.PositiveSmallIntegerField("Marker X")
    marker_y = models.PositiveSmallIntegerField("Marker Y")
    defect = models.ForeignKey(Defect, on_delete=models.PROTECT, null=True, blank=True)
    repair = models.ForeignKey(
        WorkDone, on_delete=models.PROTECT, null=True, blank=True, verbose_name="Repair Work Done"
    )
    follow_up = models.ForeignKey(
        "programme.Task",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="Follow-up Programme Task",
    )
    supersedes = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="superseded_by"
    )

    class Meta:
        ordering = ["-found_on", "title", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(marker_x__lte=100, marker_y__lte=100), name="damage_marker_in_view"
            )
        ]

    def __str__(self) -> str:
        return self.title


class FlightEvent(Record):
    """An identified flight on the aircraft, from the original flight record."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(Aircraft, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Flight Reference", max_length=100)
    flown_on = models.DateField("Flight Date")
    departure = models.CharField(max_length=100)
    arrival = models.CharField(max_length=100)

    class Meta:
        ordering = ["-flown_on", "reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["aircraft", "reference", "flown_on"], name="unique_aircraft_flight_event"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference}, {self.flown_on}"


class ReportKind(models.TextChoices):
    PILOT = "Pilot Report", "Pilot Report"
    MAINTENANCE = "Maintenance Finding", "Maintenance Finding"


class FlightReport(Record):
    """The original attribution and text of a source report, with structured links."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    flight = models.ForeignKey(FlightEvent, on_delete=models.PROTECT, related_name="reports")
    kind = models.CharField(max_length=24, choices=ReportKind.choices)
    chapter = models.PositiveSmallIntegerField("ATA Chapter")
    section = models.CharField("ATA Section", max_length=2, blank=True)
    component = models.ForeignKey(
        "components.Component", on_delete=models.PROTECT, null=True, blank=True
    )
    part_number = models.CharField(max_length=60, blank=True)
    defect = models.ForeignKey(Defect, on_delete=models.PROTECT, null=True, blank=True)
    source_reference = models.CharField(max_length=150)
    reporter = models.CharField("Original Reporter", max_length=200)
    report = models.TextField("Original Report", max_length=4000)
    recorded_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    recorder_name = models.CharField(max_length=200)
    verification_at = models.DateTimeField()

    class Meta:
        ordering = ["-flight__flown_on", "flight", "kind", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["flight", "kind", "source_reference"], name="unique_flight_report_source"
            ),
            models.CheckConstraint(
                condition=Q(chapter__gte=FIRST_CHAPTER, chapter__lte=LAST_CHAPTER)
                & (Q(section="") | Q(section__regex=r"^[0-9]{2}$"))
                & Q(kind__in=ReportKind.values),
                name="flight_report_has_ata_and_kind",
            ),
        ]


class FlightReportRelease(Record):
    """Link a separate certificate that addresses a report, with the linking action audited."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    report = models.OneToOneField(
        FlightReport, on_delete=models.PROTECT, related_name="certification"
    )
    release = models.ForeignKey("releases.Release", on_delete=models.PROTECT, related_name="+")


# The technical log, Part-CAO exposition E.4 (REQ-489 to REQ-494). M.A.306(a): for commercial
# air transport, commercial specialised operations and commercial training, the operator
# uses a technical log with information about each flight, the current release, the next
# maintenance due, the outstanding deferred defects and maintenance support guidance; (b) its
# initial issue is approved by the Civil Aviation Authority and its amendments are managed
# under CAO.A.025(c). CAO.A.075(b)(9): the CAO archives it where there is one.


class LogBasis(models.TextChoices):
    """Why the aircraft has a technical log (M.A.306(a))."""

    COMMERCIAL_AIR_TRANSPORT = "Commercial Air Transport", "Commercial Air Transport"
    SPECIALISED = "Commercial Specialised Operations", "Commercial Specialised Operations"
    TRAINING = "Commercial Training Organisation", "Commercial Training Organisation"
    CHOSEN = "Kept by the Owner's Choice", "Kept by the Owner's Choice"


REQUIRED_BASES = (
    LogBasis.COMMERCIAL_AIR_TRANSPORT,
    LogBasis.SPECIALISED,
    LogBasis.TRAINING,
)


class TechnicalLogSystem(Record):
    """One version of an aircraft's technical log system. The latest stands."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(Aircraft, on_delete=models.PROTECT, related_name="+")
    basis = models.CharField(
        "Why There Is a Technical Log", max_length=60, choices=LogBasis.choices
    )
    operator = models.CharField("Operator Name and Address", max_length=300)
    reference = models.CharField("Technical Log System Reference", max_length=150)
    approval_reference = models.CharField(
        "Civil Aviation Authority Approval of the Initial Issue", max_length=150, blank=True
    )
    approved_on = models.DateField("Approved On", null=True, blank=True)
    amendment_procedure = models.CharField(
        "Exposition Procedure for Amendments", max_length=200, blank=True
    )
    support = models.CharField("Maintenance Support Information", max_length=600)
    effective_on = models.DateField("Effective From")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_on", "-recorded_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(basis__in=LogBasis.values)
                & ~Q(operator="")
                & ~Q(reference="")
                & ~Q(support="")
                & (
                    Q(basis=LogBasis.CHOSEN)
                    | (
                        ~Q(approval_reference="")
                        & Q(approved_on__isnull=False)
                        & ~Q(amendment_procedure="")
                    )
                ),
                name="technical_log_system_required_one_is_approved",
            ),
        ]

    def __str__(self) -> str:
        return self.reference


class FlightDetail(Record):
    """What the technical log holds of one flight, beyond its reference and places."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    flight = models.OneToOneField(FlightEvent, on_delete=models.PROTECT, related_name="detail")
    took_off_at = models.TimeField("Take-Off Time")
    landed_at = models.TimeField("Landing Time")
    flight_hours = models.DecimalField("Flight Time in Hours", max_digits=5, decimal_places=1)
    landings = models.PositiveSmallIntegerField("Landings")
    total_hours = models.DecimalField(
        "Running Total of Flying Hours", max_digits=8, decimal_places=1
    )
    fuel = models.CharField("Fuel Uplifted and on Board", max_length=200)
    oil = models.CharField("Oil Uplifted", max_length=100)
    pre_flight_by = models.CharField("Pre-Flight Inspection Signed By", max_length=200)
    commander = models.CharField("Commander", max_length=200)
    nil_defects = models.BooleanField("Commander Signed for No Defects")
    source_reference = models.CharField("Technical Log Page", max_length=150)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(flight_hours__gt=0, flight_hours__lte=24, landings__gte=1)
                & Q(total_hours__gte=F("flight_hours"))
                & ~Q(fuel="")
                & ~Q(oil="")
                & ~Q(pre_flight_by="")
                & ~Q(commander="")
                & ~Q(source_reference=""),
                name="flight_detail_is_complete",
            ),
        ]


class TechnicalLogRelease(Record):
    """The Section 2 source identifying a release for the complete aircraft."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    release = models.OneToOneField("releases.Release", on_delete=models.PROTECT, related_name="+")
    source_reference = models.CharField("Technical Log Source Reference", max_length=150)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(source_reference=""), name="technical_log_release_source"
            ),
        ]
