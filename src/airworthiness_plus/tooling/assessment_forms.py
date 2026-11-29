"""Forms of Alternative Tooling and Tooling Need Evaluations (REQ-464 to REQ-467)."""

from typing import Any

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations.models import ApprovalType, Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.tooling.assessment_models import (
    AlternativeOutcome,
    AlternativeToolAssessment,
    Availability,
    NeedControl,
)
from airworthiness_plus.tooling.models import Tool

APPROVALS = [(kind, kind.label) for kind in (ApprovalType.PART_CAO, ApprovalType.PART_145)]


def _people(organisation: Organisation) -> Any:
    return Person.objects.filter(organisation=organisation, left_on__isnull=True).order_by(
        "full_name"
    )


class AssessmentForm(Form):
    approval = forms.ChoiceField(label="Approval", choices=APPROVALS)
    named_tool = forms.CharField(label="Tool in the Maintenance Data", max_length=200)
    data_reference = forms.CharField(label="Maintenance Data and Revision", max_length=200)
    alternative = forms.CharField(label="Alternative Tool", max_length=200)
    assessor = forms.ModelChoiceField(label="Assessed By", queryset=Person.objects)
    started_on = forms.DateField(label="Started On")

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["assessor"].queryset = _people(organisation)


class StepForm(Form):
    done_on = forms.DateField(label="Done On")
    satisfactory = forms.TypedChoiceField(
        label="Satisfactory",
        choices=[("True", "Yes"), ("False", "No")],
        coerce=lambda value: value == "True",
    )
    evidence = forms.CharField(label="Evidence", max_length=400)
    tool = forms.ModelChoiceField(
        label="Entered in the Register As",
        queryset=Tool.objects,
        required=False,
        help_text="Needed at acceptance.",
    )

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["tool"].queryset = Tool.objects.filter(organisation=organisation)


class DecisionForm(Form):
    outcome = forms.ChoiceField(label="Outcome", choices=AlternativeOutcome.choices)
    decided_on = forms.DateField(label="Decided On")
    reason = forms.CharField(label="Reason", max_length=400)


class EvaluationForm(Form):
    type_rating = forms.CharField(label="Type Rating", max_length=200)
    approval = forms.ChoiceField(label="Approval", choices=APPROVALS)
    evaluated_on = forms.DateField(label="Evaluated On")
    evaluator = forms.ModelChoiceField(label="Evaluated By", queryset=Person.objects)
    basis = forms.CharField(label="Scope of the Evaluation", max_length=300)

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["evaluator"].queryset = _people(organisation)


class NeedForm(Form):
    task = forms.CharField(label="Task", max_length=200)
    data_reference = forms.CharField(label="Maintenance Data Reference", max_length=200)
    named_tool = forms.CharField(label="Tool in the Maintenance Data", max_length=200)
    control = forms.ChoiceField(label="Control", choices=NeedControl.choices)
    occasional = forms.BooleanField(label="Used Only Occasionally", required=False)
    availability = forms.ChoiceField(label="Available As", choices=Availability.choices)
    tool = forms.ModelChoiceField(label="Tool Held", queryset=Tool.objects, required=False)
    assessment = forms.ModelChoiceField(
        label="Alternative Tool Assessment",
        queryset=AlternativeToolAssessment.objects,
        required=False,
    )
    arrangement = forms.CharField(
        label="Arrangement",
        max_length=300,
        required=False,
        help_text="How the tool is obtained when needed, or when it is expected.",
    )

    def __init__(self, *args: Any, organisation: Organisation, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        fields: Any = self.fields
        fields["tool"].queryset = Tool.objects.filter(organisation=organisation)
        fields["assessment"].queryset = AlternativeToolAssessment.objects.filter(
            organisation=organisation
        )
