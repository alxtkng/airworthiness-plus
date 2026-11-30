"""Maintenance check flights and their results (REQ-484 to REQ-488).

ML.A.301(f): continuing airworthiness includes maintenance check flights, when necessary.
GM1 ML.A.301(f): the flight is the operator's, under the Air Operations Regulation; it
gives four scenarios by the state of the maintenance before the flight, and the crew
appointed and briefed where data is gathered in flight for the release.
"""

from django.db import models
from django.db.models import Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class Scenario(models.TextChoices):
    """GM1 ML.A.301(f)(b)(1) to (4)."""

    INCOMPLETE = (
        "Maintenance Data Requires a Flight Before Completion",
        "Maintenance Data Requires a Flight Before Completion",
    )
    CHOSEN = (
        "Chosen After Maintenance Properly Carried Out",
        "Chosen After Maintenance Properly Carried Out",
    )
    CONFIRM = (
        "Confirming a Fix Made on the Ground",
        "Confirming a Fix Made on the Ground",
    )
    DIAGNOSE = (
        "Diagnosis Only Possible in Flight, Under a Permit to Fly",
        "Diagnosis Only Possible in Flight, Under a Permit to Fly",
    )


SCENARIO_POINTS = {
    Scenario.INCOMPLETE: "GM1 ML.A.301(f)(b)(1)",
    Scenario.CHOSEN: "GM1 ML.A.301(f)(b)(2)",
    Scenario.CONFIRM: "GM1 ML.A.301(f)(b)(3)",
    Scenario.DIAGNOSE: "GM1 ML.A.301(f)(b)(4)",
}


class CheckFlight(Record):
    """A maintenance check flight planned for an aircraft, and what it rests on."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(
        "aircraft.Aircraft", on_delete=models.PROTECT, related_name="check_flights"
    )
    scenario = models.CharField("Scenario", max_length=80, choices=Scenario.choices)
    reason = models.CharField("Reason for the Flight", max_length=300)
    data_reference = models.CharField("Maintenance Data Reference", max_length=300)
    limitations = models.CharField("Aircraft Limitations and Effects", max_length=400)
    after_flight = models.CharField("Maintenance Actions After the Flight", max_length=400)
    release = models.ForeignKey(
        "releases.Release", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    permit = models.ForeignKey(
        "permits.Permit", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    crew = models.CharField("Crew Appointed and Briefed", max_length=300, blank=True)
    planned_on = models.DateField("Planned For")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-planned_on", "-recorded_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(scenario__in=Scenario.values)
                & ~Q(reason="")
                & ~Q(data_reference="")
                & ~Q(limitations="")
                & ~Q(after_flight="")
                & (
                    Q(scenario=Scenario.DIAGNOSE, permit__isnull=False)
                    | (~Q(scenario=Scenario.DIAGNOSE) & Q(release__isnull=False))
                ),
                name="check_flight_rests_on_a_release_or_a_permit",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.planned_on}, {self.reason}"

    @property
    def point(self) -> str:
        return SCENARIO_POINTS[Scenario(self.scenario)]


class Outcome(models.TextChoices):
    SATISFACTORY = "Satisfactory", "Satisfactory"
    NOT_SATISFACTORY = "Not Satisfactory", "Not Satisfactory"


class CheckFlightResult(Record):
    """What the flight found, and the release that followed it. Recorded once."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    flight = models.OneToOneField(CheckFlight, on_delete=models.PROTECT, related_name="result")
    flown_on = models.DateField("Flown On")
    outcome = models.CharField("Outcome", max_length=20, choices=Outcome.choices)
    findings = models.CharField("Findings and Data Obtained", max_length=600)
    final_release = models.ForeignKey(
        "releases.Release", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    defect = models.ForeignKey(
        "defects.Defect", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(outcome__in=Outcome.values) & ~Q(findings=""),
                name="check_flight_result_has_outcome_and_findings",
            ),
        ]
