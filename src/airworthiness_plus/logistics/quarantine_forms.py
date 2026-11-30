"""Forms of the Quarantine and Scrap page (REQ-460 to REQ-463)."""

from typing import Any

from django import forms

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.logistics.models import (
    Destination,
    LocationKind,
    Receipt,
    StoreLocation,
)
from airworthiness_plus.logistics.quarantine_models import (
    QuarantineDecisionKind,
    QuarantineDuty,
    QuarantineReason,
)
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person


class QuarantineItemForm(Form):
    item = forms.CharField(label="Item", max_length=200)
    identity = forms.CharField(label="Part Number, Serial or Batch", max_length=200)
    reason = forms.ChoiceField(
        label="Reason",
        choices=QuarantineReason.choices,
        help_text="A certified life limit or a non-repairable defect makes it unsalvageable.",
    )
    detail = forms.CharField(label="What Was Found", max_length=300)
    source = forms.CharField(label="Where It Came From", max_length=200)
    quarantined_on = forms.DateField(label="In Quarantine Since")
    location = forms.ModelChoiceField(label="Quarantine Location", queryset=StoreLocation.objects)
    tag = forms.CharField(label="Tag or Label Evidence", max_length=200)
    receipt = forms.ModelChoiceField(
        label="Receipt at Goods In", queryset=Receipt.objects, required=False
    )
    aircraft = forms.ModelChoiceField(
        label="Removed From Aircraft", queryset=Aircraft.objects, required=False
    )

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["location"].queryset = StoreLocation.objects.filter(
            organisation=organisation, kind=LocationKind.QUARANTINE, active=True
        )
        fields["receipt"].queryset = Receipt.objects.filter(
            organisation=organisation, disposition__outcome=Destination.QUARANTINE
        )
        fields["aircraft"].queryset = Aircraft.objects.filter(organisation=organisation)


def _people(organisation: Organisation) -> Any:
    return Person.objects.filter(organisation=organisation, left_on__isnull=True).order_by(
        "full_name"
    )


class QuarantineDecisionForm(Form):
    decision = forms.ChoiceField(label="Decision", choices=QuarantineDecisionKind.choices)
    decided_on = forms.DateField(label="Decided On")
    decided_by = forms.ModelChoiceField(label="Decided By", queryset=Person.objects)
    basis = forms.CharField(label="Reason for the Decision", max_length=300)
    reentry_basis = forms.CharField(
        label="Extended Life Limit or Approved Repair",
        max_length=300,
        required=False,
        help_text="Only to maintain an unsalvageable item.",
    )

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["decided_by"].queryset = _people(organisation)


class QuarantineCompletionForm(Form):
    completed_on = forms.DateField(label="Done On")
    done = forms.CharField(label="What Was Done", max_length=300)
    recipient = forms.CharField(label="Sent or Transferred To", max_length=200, required=False)
    record_reference = forms.CharField(
        label="Entry in the Aircraft Continuing Airworthiness Records",
        max_length=200,
        required=False,
        help_text="Needed when custody is transferred to the owner.",
    )
    evidence = forms.CharField(label="Evidence", max_length=300)


class QuarantineResponsibilityForm(Form):
    person = forms.ModelChoiceField(label="Person", queryset=Person.objects)
    duty = forms.ChoiceField(label="Responsibility", choices=QuarantineDuty.choices)
    starts_on = forms.DateField(label="From")
    procedure = forms.CharField(label="Procedure", max_length=160)
    evidence = forms.CharField(label="Appointment Evidence", max_length=300)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["person"].queryset = _people(organisation)


class QuarantineResponsibilityEndForm(Form):
    ends_on = forms.DateField(label="Last Day")
    reason = forms.CharField(label="Reason", max_length=300)
