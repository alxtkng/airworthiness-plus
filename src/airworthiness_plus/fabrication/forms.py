"""Forms of Fabricated Parts (REQ-475 to REQ-478)."""

from typing import Any

from django import forms

from airworthiness_plus.fabrication.models import DataSource, FabricationScope, InspectionOutcome
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations.models import ApprovalType, Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.planning.models import WorkPackage

APPROVALS = [(kind, kind.label) for kind in (ApprovalType.PART_CAO, ApprovalType.PART_145)]


def _people(organisation: Organisation) -> Any:
    return Person.objects.filter(organisation=organisation, left_on__isnull=True).order_by(
        "full_name"
    )


class ScopeForm(Form):
    approval = forms.ChoiceField(label="Approval", choices=APPROVALS)
    kind = forms.CharField(label="Parts", max_length=200)
    exposition_reference = forms.CharField(label="Exposition Reference", max_length=160)
    listed_on = forms.DateField(label="Listed On")


class PartForm(Form):
    scope = forms.ModelChoiceField(label="Kind of Part", queryset=FabricationScope.objects)
    part_number = forms.CharField(label="Part Number", max_length=100)
    description = forms.CharField(label="Part", max_length=200)
    quantity = forms.IntegerField(label="Quantity", min_value=1)
    data_reference = forms.CharField(label="Approved Data and Revision", max_length=300)
    data_source = forms.ChoiceField(label="Data Approved By", choices=DataSource.choices)
    material = forms.CharField(label="Material, Specification and Batch", max_length=300)
    processes = forms.CharField(label="Processes and Inspections the Data Requires", max_length=300)
    processes_held = forms.BooleanField(
        label="Every One Available Within the Organisation", required=False
    )
    marking = forms.CharField(
        label="Marking",
        max_length=200,
        help_text="The part number and the organisation's identity, where there is room.",
    )
    package = forms.ModelChoiceField(
        label="For Work Package", queryset=WorkPackage.objects, required=False
    )
    fabricated_on = forms.DateField(label="Fabricated On")
    fabricated_by = forms.ModelChoiceField(label="Fabricated By", queryset=Person.objects)
    record_reference = forms.CharField(label="Fabrication Record", max_length=200)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["scope"].queryset = FabricationScope.objects.filter(organisation=organisation)
        fields["package"].queryset = WorkPackage.objects.filter(organisation=organisation)
        fields["fabricated_by"].queryset = _people(organisation)


class InspectionForm(Form):
    inspected_on = forms.DateField(label="Inspected On")
    inspector = forms.ModelChoiceField(label="Inspected By", queryset=Person.objects)
    outcome = forms.ChoiceField(label="Outcome", choices=InspectionOutcome.choices)
    statement = forms.CharField(label="Statement and Evidence", max_length=400)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["inspector"].queryset = _people(organisation)
