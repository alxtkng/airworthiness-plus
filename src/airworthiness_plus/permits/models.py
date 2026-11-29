"""Flight conditions, the attestation of conformity with them, and permits to fly.

A Part-CAO approved for airworthiness review may be approved to issue a permit to fly
under 21.A.711(d) for aircraft for which it can issue the review certificate, when it
attests conformity with the approved flight conditions (CAO.A.095(d)). The flight
conditions are those of 21.A.708, approved under 21.A.710. The permit is CAA Form 20b;
it states its purpose and conditions (21.A.711(e)), a copy goes to the Civil Aviation
Authority within 3 days (21.A.711(f)), it lasts at most 12 months (21.A.723(a)), and it is
revoked and the authority told when its conditions are no longer met (21.A.711(g)).
"""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class Purpose(models.TextChoices):
    """The purposes of 21.A.701(a) the example exposition's B.12 gives a Part-CAO."""

    FERRY = (
        "Flying to a Location for Maintenance, Review or Storage",
        "Flying to a Location for Maintenance, Review or Storage",
    )
    CHECK = (
        "Troubleshooting or Checking Systems After Maintenance",
        "Troubleshooting or Checking Systems After Maintenance",
    )


PURPOSE_POINTS = {Purpose.FERRY: "21.A.701(a)(11)", Purpose.CHECK: "21.A.701(a)(16)"}


class ApprovedBy(models.TextChoices):
    """Who approved the flight conditions (21.A.710(a), (b))."""

    AUTHORITY = "Civil Aviation Authority", "Civil Aviation Authority"
    DESIGN = "Design Organisation", "Design Organisation"


class FlightConditions(Record):
    """Flight conditions approved for one aircraft (21.A.708, 21.A.710)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(
        "aircraft.Aircraft", on_delete=models.PROTECT, related_name="flight_conditions"
    )
    purpose = models.CharField("Purpose", max_length=80, choices=Purpose.choices)
    design_related = models.BooleanField("Related to the Safety of the Design")
    approved_by = models.CharField("Approved By", max_length=40, choices=ApprovedBy.choices)
    design_organisation = models.CharField("Design Organisation", max_length=200, blank=True)
    approval_reference = models.CharField("Approval Reference", max_length=100)
    approved_on = models.DateField("Approved On")
    valid_to = models.DateField("Valid To", null=True, blank=True)
    configuration = models.CharField("Configuration", max_length=400)
    restrictions = models.TextField("Conditions and Restrictions", max_length=2000)
    maintenance_before_flight = models.CharField(
        "Maintenance Before Flight", max_length=400, blank=True
    )
    substantiation = models.CharField("Substantiation of Safe Flight", max_length=300)
    configuration_control = models.CharField("Control of the Configuration", max_length=300)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-approved_on", "-recorded_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(purpose__in=Purpose.values)
                & ~Q(approval_reference="")
                & ~Q(configuration="")
                & ~Q(restrictions="")
                & ~Q(substantiation="")
                & ~Q(configuration_control="")
                & (Q(valid_to__isnull=True) | Q(valid_to__gte=F("approved_on")))
                & (
                    Q(approved_by=ApprovedBy.AUTHORITY, design_organisation="")
                    | (
                        Q(approved_by=ApprovedBy.DESIGN, design_related=True)
                        & ~Q(design_organisation="")
                    )
                ),
                name="flight_conditions_are_complete_and_approved_as_21_a_710",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.approval_reference}, {self.approved_on}"

    @property
    def point(self) -> str:
        return PURPOSE_POINTS[Purpose(self.purpose)]


class Attestation(Record):
    """The attestation of conformity with approved flight conditions (CAO.A.095(d), B.11)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    conditions = models.ForeignKey(
        FlightConditions, on_delete=models.PROTECT, related_name="attestations"
    )
    attested_on = models.DateField("Attested On")
    attested_by = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    attested_by_name = models.CharField("Attested By at Recording", max_length=200)
    inspection = models.CharField("Inspection of the Aircraft", max_length=400)
    compliance = models.CharField("How Compliance Was Verified", max_length=400)
    release = models.ForeignKey(
        "releases.Release", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    briefing = models.CharField("Pilot-in-Command Briefed", max_length=300)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-attested_on", "-recorded_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(inspection="")
                & ~Q(compliance="")
                & ~Q(briefing="")
                & ~Q(attested_by_name=""),
                name="attestation_has_its_evidence",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.attested_by_name}, {self.attested_on}"


class Permit(Record):
    """A permit to fly, CAA Form 20b, issued under CAO.A.095(d). What it says is never changed."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey("aircraft.Aircraft", on_delete=models.PROTECT, related_name="+")
    attestation = models.OneToOneField(Attestation, on_delete=models.PROTECT, related_name="permit")
    serial = models.PositiveIntegerField("Serial")
    reference = models.CharField("Permit Reference", max_length=80)
    purpose = models.CharField("Purpose", max_length=80, choices=Purpose.choices)
    issued_on = models.DateField("Issued On")
    valid_to = models.DateField("Valid To")
    issued_by = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    # As they stood on the day of issue, written by the database.
    issued_by_name = models.CharField("Issued By at Issue", max_length=200)
    organisation_name = models.CharField("Organisation at Issue", max_length=200)
    approval_reference = models.CharField("Approval Reference at Issue", max_length=40)
    registration = models.CharField("Aircraft Registration at Issue", max_length=10)
    type_rating = models.CharField("Type Rating at Issue", max_length=200)
    serial_number = models.CharField("Serial Number at Issue", max_length=60)
    conditions_reference = models.CharField("Flight Conditions at Issue", max_length=100)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-issued_on", "-serial"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "serial"], name="permit_serial_once_per_organisation"
            ),
            models.CheckConstraint(
                condition=Q(serial__gte=1)
                & Q(purpose__in=Purpose.values)
                & Q(valid_to__gte=F("issued_on"))
                & ~Q(reference=""),
                name="permit_has_serial_purpose_and_validity",
            ),
        ]

    def __str__(self) -> str:
        return self.reference


class NoticeKind(models.TextChoices):
    """What follows the issue of a permit, each recorded once."""

    COPY_SENT = (
        "Copy Sent to the Civil Aviation Authority",
        "Copy Sent to the Civil Aviation Authority",
    )
    REVOKED = "Revoked", "Revoked"
    AUTHORITY_TOLD = (
        "Civil Aviation Authority Told of the Revocation",
        "Civil Aviation Authority Told of the Revocation",
    )
    RETURNED = (
        "Returned to the Civil Aviation Authority",
        "Returned to the Civil Aviation Authority",
    )


class PermitNotice(Record):
    """One of the four events that follow the issue of a permit, recorded once each."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    permit = models.ForeignKey(Permit, on_delete=models.PROTECT, related_name="notices")
    kind = models.CharField("What Happened", max_length=60, choices=NoticeKind.choices)
    on = models.DateField("On")
    detail = models.CharField("Reason or Evidence", max_length=400)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["on", "recorded_at"]
        constraints = [
            models.UniqueConstraint(fields=["permit", "kind"], name="permit_notice_once"),
            models.CheckConstraint(
                condition=Q(kind__in=NoticeKind.values) & ~Q(detail=""),
                name="permit_notice_has_kind_and_detail",
            ),
        ]
