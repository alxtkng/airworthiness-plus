"""Forms of Permits to Fly (REQ-468 to REQ-474)."""

from typing import Any

from django import forms

from airworthiness_plus.aircraft.models import Aircraft, Regime
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.permits.models import ApprovedBy, NoticeKind, Purpose
from airworthiness_plus.releases.models import Release


def _people(organisation: Organisation) -> Any:
    return Person.objects.filter(
        organisation=organisation, left_on__isnull=True, user__isnull=False
    ).order_by("full_name")


class ConditionsForm(Form):
    aircraft = forms.ModelChoiceField(label="Aircraft Registration", queryset=Aircraft.objects)
    purpose = forms.ChoiceField(label="Purpose", choices=Purpose.choices)
    design_related = forms.BooleanField(label="Related to the Safety of the Design", required=False)
    approved_by = forms.ChoiceField(label="Approved By", choices=ApprovedBy.choices)
    design_organisation = forms.CharField(
        label="Design Organisation", max_length=200, required=False
    )
    approval_reference = forms.CharField(label="Approval Reference", max_length=100)
    approved_on = forms.DateField(label="Approved On")
    valid_to = forms.DateField(label="Valid To", required=False)
    configuration = forms.CharField(label="Configuration", max_length=400)
    restrictions = forms.CharField(
        label="Conditions and Restrictions", max_length=2000, widget=forms.Textarea
    )
    maintenance_before_flight = forms.CharField(
        label="Maintenance Before Flight", max_length=400, required=False
    )
    substantiation = forms.CharField(label="Substantiation of Safe Flight", max_length=300)
    configuration_control = forms.CharField(label="Control of the Configuration", max_length=300)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["aircraft"].queryset = Aircraft.objects.filter(
            organisation=organisation, regime=Regime.PART_21
        ).order_by("registration")


class AttestationForm(Form):
    attested_on = forms.DateField(label="Attested On")
    attested_by = forms.ModelChoiceField(label="Attested By", queryset=Person.objects)
    inspection = forms.CharField(label="Inspection of the Aircraft", max_length=400)
    compliance = forms.CharField(label="How Compliance Was Verified", max_length=400)
    release = forms.ModelChoiceField(
        label="Certificate of Release to Service",
        queryset=Release.objects,
        required=False,
        help_text="Needed when the flight conditions call for maintenance before flight.",
    )
    briefing = forms.CharField(label="Pilot-in-Command Briefed", max_length=300)

    def __init__(
        self, *args: Any, organisation: Organisation, aircraft: Aircraft, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["attested_by"].queryset = _people(organisation)
        fields["release"].queryset = Release.objects.filter(work__aircraft=aircraft).order_by(
            "-issued_on"
        )


class IssueForm(Form):
    issued_on = forms.DateField(label="Issued On")
    valid_to = forms.DateField(label="Valid To")
    issued_by = forms.ModelChoiceField(label="Issued By", queryset=Person.objects)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["issued_by"].queryset = _people(organisation)


class NoticeForm(Form):
    kind = forms.ChoiceField(label="What Happened", choices=NoticeKind.choices)
    on = forms.DateField(label="On")
    detail = forms.CharField(label="Reason or Evidence", max_length=400)
