"""Forms of the Part-CAMO and Part-145 procedures (REQ-740 to REQ-779)."""

from typing import Any

from django import forms

from airworthiness_plus.approval_procedures.models import EngagedBy, FollowUp, Problem, ReleaseBasis
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.maintenance_data.models import DataSet
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.planning.models import WorkPackage


def _people(organisation: Organisation) -> Any:
    return Person.objects.filter(organisation=organisation, left_on__isnull=True).order_by(
        "full_name"
    )


class InaccuracyForm(Form):
    data_set = forms.ModelChoiceField(label="Maintenance Data", queryset=DataSet.objects)
    revision = forms.CharField(label="Revision Used", max_length=60)
    location = forms.CharField(label="Task, Page or Paragraph", max_length=200)
    problem = forms.ChoiceField(label="Problem", choices=Problem.choices)
    description = forms.CharField(label="What Was Found", max_length=400)
    effect = forms.CharField(
        label="Effect on the Work in Progress",
        max_length=400,
        help_text="What was done with the task while the data is in doubt.",
    )
    package = forms.ModelChoiceField(
        label="Found During Work Package", queryset=WorkPackage.objects, required=False
    )
    found_on = forms.DateField(label="Found On")
    found_by = forms.ModelChoiceField(label="Found By", queryset=Person.objects)
    safety_report = forms.CharField(
        label="Internal Safety Report",
        max_length=60,
        help_text="The reference of the report in the internal safety reporting scheme.",
    )

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["data_set"].queryset = DataSet.objects.filter(organisation=organisation)
        fields["package"].queryset = WorkPackage.objects.filter(organisation=organisation)
        fields["found_by"].queryset = _people(organisation)


class InaccuracyFollowUpForm(Form):
    kind = forms.ChoiceField(label="Follow-Up", choices=FollowUp.choices)
    dated = forms.DateField(label="On")
    by = forms.ModelChoiceField(label="Recorded By", queryset=Person.objects)
    detail = forms.CharField(
        label="Detail",
        max_length=400,
        help_text="Who was told and how, or what the author did, such as an amendment.",
    )
    staff_told = forms.CharField(
        label="How Staff Were Told",
        max_length=400,
        required=False,
        help_text="For a clarification only.",
    )

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["by"].queryset = _people(organisation)


class ExternalTeamForm(Form):
    team = forms.CharField(label="External Working Team", max_length=200)
    facility = forms.CharField(label="Facility", max_length=200)
    scope = forms.CharField(label="Work Order and Scope", max_length=400)
    engaged_by = forms.ChoiceField(label="Contracting Party", choices=EngagedBy.choices)
    release_basis = forms.ChoiceField(label="Release Responsibility", choices=ReleaseBasis.choices)
    external_approval = forms.CharField(
        label="External Team Approval Reference", max_length=40, required=False
    )
    hazards = forms.CharField(label="Hazards of Concurrent Work", widget=forms.Textarea)
    controls = forms.CharField(label="Controls and Coordination", widget=forms.Textarea)
    arrangements = forms.CharField(
        label="Oversight and Release Arrangements",
        widget=forms.Textarea,
        help_text=(
            "Record the agreed responsibilities for equipment, instructions, checks and release. "
            "For host approval, include staff training, supervision and certification."
        ),
    )
    dated = forms.DateField(label="Agreement Date")
    by = forms.ModelChoiceField(label="Responsible Person", queryset=Person.objects)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        field = self.fields["by"]
        assert isinstance(field, forms.ModelChoiceField)  # noqa: S101  declared above
        field.queryset = Person.objects.filter(organisation=organisation).order_by("full_name")
