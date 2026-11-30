"""Minimum equipment lists and the deferrals made under them (REQ-479 to REQ-483).

NCO.GEN.155: an MEL may be established for each aircraft, based on the master list, and it
and every amendment are notified to the Civil Aviation Authority. AMC1 NCO.GEN.155: it
gives the revisions of the master list and of itself; a rectification interval for each
item, no less restrictive than the master list's; the operational and maintenance
procedures, the maintenance ones completed before operating with the item inoperative;
and an amended list is notified within 90 days of the master list's change. ML.A.403(b)(2):
the pilot may defer a defect on required equipment using the list.
"""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation
from airworthiness_rules.defects import FIRST_CHAPTER, LAST_CHAPTER


class EquipmentList(Record):
    """One revision of an aircraft's minimum equipment list."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    aircraft = models.ForeignKey(
        "aircraft.Aircraft", on_delete=models.PROTECT, related_name="equipment_lists"
    )
    reference = models.CharField("Reference", max_length=100)
    revision = models.CharField("Revision", max_length=40)
    master_list = models.CharField("Master List and Revision", max_length=200)
    effective_on = models.DateField("Effective From")
    master_change_on = models.DateField("Master List Change Effective On", null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_on", "-recorded_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["aircraft", "reference", "revision"], name="equipment_list_revision_once"
            ),
            models.CheckConstraint(
                condition=~Q(reference="")
                & ~Q(revision="")
                & ~Q(master_list="")
                & (Q(master_change_on__isnull=True) | Q(master_change_on__lte=F("effective_on"))),
                name="equipment_list_is_identified_and_dated_in_order",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference}, Revision {self.revision}"


class EquipmentItem(Record):
    """One item of a list, with its dispatch condition and rectification interval."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    equipment_list = models.ForeignKey(
        EquipmentList, on_delete=models.PROTECT, related_name="items"
    )
    chapter = models.PositiveSmallIntegerField("ATA Chapter")
    number = models.CharField("Item Number", max_length=20)
    title = models.CharField("Item", max_length=200)
    installed = models.PositiveSmallIntegerField("Number Installed", null=True, blank=True)
    required = models.PositiveSmallIntegerField("Number Required for Dispatch")
    interval_days = models.PositiveSmallIntegerField(
        "Rectification Interval in Days", null=True, blank=True
    )
    interval = models.CharField("Rectification Interval as the List States It", max_length=100)
    maintenance_procedure = models.CharField("Maintenance Procedure", max_length=300, blank=True)
    operational_procedure = models.CharField("Operational Procedure", max_length=300, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["chapter", "number"]
        constraints = [
            models.UniqueConstraint(
                fields=["equipment_list", "number"], name="equipment_item_once_in_its_list"
            ),
            models.CheckConstraint(
                condition=Q(chapter__gte=FIRST_CHAPTER, chapter__lte=LAST_CHAPTER)
                & ~Q(number="")
                & ~Q(title="")
                & ~Q(interval="")
                & (Q(interval_days__isnull=True) | Q(interval_days__gte=1))
                & (Q(installed__isnull=True) | Q(required__lte=F("installed"))),
                name="equipment_item_has_chapter_interval_and_numbers",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.chapter:02d}-{self.number} {self.title}"


class ListDeferral(Record):
    """That a deferred defect was deferred under an item of the list in force."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    defect = models.OneToOneField(
        "defects.Defect", on_delete=models.PROTECT, related_name="list_deferral"
    )
    item = models.ForeignKey(EquipmentItem, on_delete=models.PROTECT, related_name="deferrals")
    procedure_done_on = models.DateField("Maintenance Procedure Done On", null=True, blank=True)
    evidence = models.CharField("Evidence", max_length=400)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(evidence=""), name="list_deferral_has_evidence"),
        ]


class ListNotice(Record):
    """That the list, or its amendment, was notified to the Civil Aviation Authority. Once."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    equipment_list = models.OneToOneField(
        EquipmentList, on_delete=models.PROTECT, related_name="notice"
    )
    notified_on = models.DateField("Notified On")
    evidence = models.CharField("Evidence", max_length=300)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(evidence=""), name="list_notice_has_evidence"),
        ]
