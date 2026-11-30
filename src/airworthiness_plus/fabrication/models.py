"""Parts the organisation fabricates for its own work (REQ-475 to REQ-478).

CAO.A.020(c): a CAO may fabricate, in conformity with maintenance data, a restricted range
of parts for use in the course of undergoing work within its own facilities, as indicated
in its exposition. 145.A.42(b)(iii) gives a Part-145 the same, with procedures in its
exposition. CAO.A.070(a) issues no CAA Form 1 for them. AMC1 145.A.42(b)(iii) asks for
approved data, the processes available, and an inspection of each part, separately from
its installation, stating its conformity, with the part marked and the records kept.
"""

from django.db import models
from django.db.models import Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class FabricationScope(Record):
    """One kind of part the exposition lets the organisation fabricate."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    approval = models.ForeignKey(
        "organisations.Approval", on_delete=models.PROTECT, related_name="+"
    )
    approval_reference = models.CharField("Approval Reference", max_length=40)
    kind = models.CharField("Parts", max_length=200)
    exposition_reference = models.CharField("Exposition Reference", max_length=160)
    listed_on = models.DateField("Listed On")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kind", "listed_on"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(kind="") & ~Q(exposition_reference=""),
                name="fabrication_scope_has_kind_and_exposition",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind}, {self.exposition_reference}"


class DataSource(models.TextChoices):
    """Who approved the data the part is made to (AMC1 145.A.42(b)(iii)(c))."""

    AUTHORITY = "Civil Aviation Authority", "Civil Aviation Authority"
    TYPE_HOLDER = "Type Certificate Holder", "Type Certificate Holder"
    SUPPLEMENTAL = (
        "Supplemental Type Certificate Holder",
        "Supplemental Type Certificate Holder",
    )
    DESIGN = (
        "Design Organisation Approved Under Part 21",
        "Design Organisation Approved Under Part 21",
    )


class FabricatedPart(Record):
    """One batch of parts fabricated to approved data, within the listed scope."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    scope = models.ForeignKey(FabricationScope, on_delete=models.PROTECT, related_name="parts")
    part_number = models.CharField("Part Number", max_length=100)
    description = models.CharField("Part", max_length=200)
    quantity = models.PositiveIntegerField("Quantity")
    data_reference = models.CharField("Approved Data and Revision", max_length=300)
    data_source = models.CharField("Data Approved By", max_length=60, choices=DataSource.choices)
    material = models.CharField("Material, Specification and Batch", max_length=300)
    processes = models.CharField("Processes and Inspections the Data Requires", max_length=300)
    processes_held = models.BooleanField("Every One Available Within the Organisation")
    marking = models.CharField("Marking", max_length=200)
    package = models.ForeignKey(
        "planning.WorkPackage", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    fabricated_on = models.DateField("Fabricated On")
    fabricated_by = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    fabricated_by_name = models.CharField("Fabricated By at Recording", max_length=200)
    record_reference = models.CharField("Fabrication Record", max_length=200)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fabricated_on", "part_number"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1)
                & Q(data_source__in=DataSource.values)
                & Q(processes_held=True)
                & ~Q(part_number="")
                & ~Q(description="")
                & ~Q(data_reference="")
                & ~Q(material="")
                & ~Q(processes="")
                & ~Q(marking="")
                & ~Q(record_reference=""),
                name="fabricated_part_is_made_to_approved_data_within_the_organisation",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.part_number} {self.description}"


class InspectionOutcome(models.TextChoices):
    CONFORMS = "Conforms to the Approved Data", "Conforms to the Approved Data"
    REJECTED = "Does Not Conform", "Does Not Conform"


class FabricationInspection(Record):
    """The inspection of a fabricated part before, and apart from, its installation."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    part = models.OneToOneField(FabricatedPart, on_delete=models.PROTECT, related_name="inspection")
    inspected_on = models.DateField("Inspected On")
    inspector = models.ForeignKey("people.Person", on_delete=models.PROTECT, related_name="+")
    inspector_name = models.CharField("Inspected By at Recording", max_length=200)
    outcome = models.CharField("Outcome", max_length=40, choices=InspectionOutcome.choices)
    statement = models.CharField("Statement and Evidence", max_length=400)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(outcome__in=InspectionOutcome.values)
                & ~Q(statement="")
                & ~Q(inspector_name=""),
                name="fabrication_inspection_has_outcome_and_statement",
            ),
        ]
