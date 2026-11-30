"""Forms of Maintenance Check Flights (REQ-484 to REQ-488)."""

from typing import Any

from django import forms

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.check_flights.models import Outcome, Scenario
from airworthiness_plus.defects.models import Defect
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.permits.models import Permit
from airworthiness_plus.releases.models import Release


class PlanForm(Form):
    aircraft = forms.ModelChoiceField(label="Aircraft Registration", queryset=Aircraft.objects)
    scenario = forms.ChoiceField(label="Scenario", choices=Scenario.choices)
    reason = forms.CharField(label="Reason for the Flight", max_length=300)
    data_reference = forms.CharField(label="Maintenance Data Reference", max_length=300)
    limitations = forms.CharField(label="Aircraft Limitations and Effects", max_length=400)
    after_flight = forms.CharField(label="Maintenance Actions After the Flight", max_length=400)
    release = forms.ModelChoiceField(
        label="Certificate of Release to Service Before the Flight",
        queryset=Release.objects,
        required=False,
    )
    permit = forms.ModelChoiceField(label="Permit to Fly", queryset=Permit.objects, required=False)
    crew = forms.CharField(
        label="Crew Appointed and Briefed",
        max_length=300,
        required=False,
        help_text="Where the crew gather data in flight for the release.",
    )
    planned_on = forms.DateField(label="Planned For")

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["aircraft"].queryset = Aircraft.objects.filter(organisation=organisation).order_by(
            "registration"
        )
        fields["release"].queryset = Release.objects.filter(organisation=organisation).order_by(
            "-issued_on"
        )
        fields["permit"].queryset = Permit.objects.filter(organisation=organisation)


class ResultForm(Form):
    flown_on = forms.DateField(label="Flown On")
    outcome = forms.ChoiceField(label="Outcome", choices=Outcome.choices)
    findings = forms.CharField(label="Findings and Data Obtained", max_length=600)
    final_release = forms.ModelChoiceField(
        label="Certificate of Release to Service After the Flight",
        queryset=Release.objects,
        required=False,
    )
    defect = forms.ModelChoiceField(label="Defect Found", queryset=Defect.objects, required=False)

    def __init__(self, *args: Any, aircraft: Aircraft, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["final_release"].queryset = Release.objects.filter(work__aircraft=aircraft).order_by(
            "-issued_on"
        )
        fields["defect"].queryset = Defect.objects.filter(aircraft=aircraft).order_by("-found_on")
