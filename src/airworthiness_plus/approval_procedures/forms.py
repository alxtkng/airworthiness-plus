"""Forms of the Part-CAMO and Part-145 procedures (REQ-740 to REQ-779)."""

from typing import Any

from django import forms

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.approval_procedures import services
from airworthiness_plus.approval_procedures.models import (
    Concession,
    ConcessionStage,
    DesignKind,
    EngagedBy,
    EngineeringDesign,
    FollowUp,
    Problem,
    ReleaseBasis,
)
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


def _set_operator(form: Form, organisation: Organisation) -> None:
    field = form.fields["by"]
    assert isinstance(field, forms.ModelChoiceField)  # noqa: S101  declared by the form
    field.queryset = Person.objects.filter(organisation=organisation).order_by("full_name")


class ConcessionForm(Form):
    title = forms.CharField(label="Object of Concession", max_length=200)
    procedure = forms.CharField(label="Exposition Procedure and Revision", max_length=200)
    justification = forms.CharField(label="Justification", widget=forms.Textarea)
    conditions = forms.CharField(label="Compensating Conditions", widget=forms.Textarea)
    compliance = forms.CharField(
        label="How Regulatory Requirements Remain Satisfied", widget=forms.Textarea
    )
    valid_from = forms.DateField(label="Valid From")
    valid_to = forms.DateField(label="Valid Until")
    dated = forms.DateField(label="Request Date")
    by = forms.ModelChoiceField(label="Responsible Person", queryset=Person.objects)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _set_operator(self, organisation)


class ConcessionStepForm(Form):
    kind = forms.ChoiceField(label="Progress")
    granted_from = forms.DateField(label="Approved From", required=False)
    granted_to = forms.DateField(label="Approved Until", required=False)
    granted_conditions = forms.CharField(
        label="Conditions in the Authority Decision",
        required=False,
        widget=forms.Textarea,
        help_text="For an approval, record the authority's conditions or that it imposed none.",
    )
    evidence = forms.CharField(
        label="Decision, Evidence and Reference",
        widget=forms.Textarea,
        help_text=(
            "For validation, record the internal assessment and submission reference. "
            "For the authority response, identify its written decision and conditions. "
            "For follow-up, record the outcome and feedback to the authority."
        ),
    )
    dated = forms.DateField(label="Decision Date")
    by = forms.ModelChoiceField(label="Responsible Person", queryset=Person.objects)

    def __init__(
        self, *args: Any, organisation: Organisation, case: Concession, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        _set_operator(self, organisation)
        field = self.fields["kind"]
        assert isinstance(field, forms.ChoiceField)  # noqa: S101  declared above
        choices = services.concession_next(case)
        field.choices = [(step.value, step.label) for step in choices]
        if ConcessionStage.APPROVED not in choices:
            for name in ("granted_from", "granted_to", "granted_conditions"):
                self.fields.pop(name)


class EngineeringDesignForm(Form):
    title = forms.CharField(label="Design", max_length=200)
    category = forms.ChoiceField(label="Kind of Design", choices=DesignKind.choices)
    revision = forms.CharField(label="Design Reference and Revision", max_length=120)
    applicability = forms.CharField(
        label="Applicable Types and Configurations", widget=forms.Textarea
    )
    aircraft = forms.ModelChoiceField(
        label="Aircraft Where Specific to One", queryset=Aircraft.objects, required=False
    )
    documents = forms.CharField(label="Supporting Documents and Forms", widget=forms.Textarea)
    dated = forms.DateField(label="Design Date")
    by = forms.ModelChoiceField(label="Responsible Person", queryset=Person.objects)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _set_operator(self, organisation)
        field = self.fields["aircraft"]
        assert isinstance(field, forms.ModelChoiceField)  # noqa: S101  declared above
        field.queryset = Aircraft.objects.filter(organisation=organisation).order_by("registration")


class EngineeringDesignStepForm(Form):
    kind = forms.ChoiceField(label="Progress")
    evidence = forms.CharField(
        label="Decision, Evidence and Reference",
        widget=forms.Textarea,
        help_text=(
            "Identify the design revision and the evidence for acceptance, "
            "submission or the authority decision."
        ),
    )
    dated = forms.DateField(label="Decision Date")
    by = forms.ModelChoiceField(
        label="Responsible Person",
        queryset=Person.objects,
        help_text="For acceptance, select the person who accepted this design before submission.",
    )

    def __init__(
        self, *args: Any, organisation: Organisation, case: EngineeringDesign, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        _set_operator(self, organisation)
        field = self.fields["kind"]
        assert isinstance(field, forms.ChoiceField)  # noqa: S101  declared above
        field.choices = [(step.value, step.label) for step in services.design_next(case)]
