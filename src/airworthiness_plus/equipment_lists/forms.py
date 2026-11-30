"""Forms of Minimum Equipment Lists (REQ-479 to REQ-483)."""

from typing import Any

from django import forms

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.defects.models import Basis, Decision, Defect
from airworthiness_plus.equipment_lists.models import EquipmentItem
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations.models import Organisation
from airworthiness_rules.defects import FIRST_CHAPTER, LAST_CHAPTER


class ListForm(Form):
    aircraft = forms.ModelChoiceField(label="Aircraft Registration", queryset=Aircraft.objects)
    reference = forms.CharField(label="Reference", max_length=100)
    revision = forms.CharField(label="Revision", max_length=40)
    master_list = forms.CharField(label="Master List and Revision", max_length=200)
    effective_on = forms.DateField(label="Effective From")
    master_change_on = forms.DateField(
        label="Master List Change Effective On",
        required=False,
        help_text="Where this revision follows a change to the master list.",
    )

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["aircraft"].queryset = Aircraft.objects.filter(organisation=organisation).order_by(
            "registration"
        )


class NoticeForm(Form):
    notified_on = forms.DateField(label="Notified On")
    evidence = forms.CharField(label="Evidence", max_length=300)


class ItemForm(Form):
    chapter = forms.IntegerField(
        label="ATA Chapter", min_value=FIRST_CHAPTER, max_value=LAST_CHAPTER
    )
    number = forms.CharField(label="Item Number", max_length=20)
    title = forms.CharField(label="Item", max_length=200)
    installed = forms.IntegerField(label="Number Installed", min_value=0, required=False)
    required = forms.IntegerField(label="Number Required for Dispatch", min_value=0)
    interval = forms.CharField(label="Rectification Interval as the List States It", max_length=100)
    interval_days = forms.IntegerField(
        label="Rectification Interval in Days", min_value=1, max_value=999, required=False
    )
    maintenance_procedure = forms.CharField(
        label="Maintenance Procedure", max_length=300, required=False
    )
    operational_procedure = forms.CharField(
        label="Operational Procedure", max_length=300, required=False
    )


class DeferralForm(Form):
    defect = forms.ModelChoiceField(label="Deferred Defect", queryset=Defect.objects)
    item = forms.ModelChoiceField(label="Item", queryset=EquipmentItem.objects)
    procedure_done_on = forms.DateField(label="Maintenance Procedure Done On", required=False)
    evidence = forms.CharField(label="Evidence", max_length=400)

    def __init__(self, *args: Any, equipment_list: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["defect"].queryset = Defect.objects.filter(
            aircraft_id=equipment_list.aircraft_id,
            decision=Decision.DEFERRED,
            basis=Basis.PILOT_LIST,
        ).order_by("-found_on")
        fields["item"].queryset = EquipmentItem.objects.filter(equipment_list=equipment_list)
