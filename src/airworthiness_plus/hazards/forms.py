"""Forms for the Hazard Log (REQ-426 to REQ-429)."""

from django import forms

from airworthiness_plus.hazards.services import LIKELIHOOD_LABELS, SEVERITY_LABELS
from airworthiness_plus.interface.forms import Form

_SEVERITY_CHOICES = [(k, f"{k} — {v}") for k, v in sorted(SEVERITY_LABELS.items(), reverse=True)]
_LIKELIHOOD_CHOICES = [
    (k, f"{k} — {v}") for k, v in sorted(LIKELIHOOD_LABELS.items(), reverse=True)
]
_OPT_SEVERITY_CHOICES: list[tuple[str | int, str]] = [("", "—"), *_SEVERITY_CHOICES]
_OPT_LIKELIHOOD_CHOICES: list[tuple[str | int, str]] = [("", "—"), *_LIKELIHOOD_CHOICES]


class AddHazardForm(Form):
    """Add a hazard to the Hazard Log."""

    reference = forms.CharField(label="Reference", max_length=40)
    title = forms.CharField(label="Hazard", max_length=200)
    source = forms.CharField(label="Source", max_length=200)
    raised_on = forms.DateField(label="Raised")
    existing_mitigation = forms.CharField(
        label="Existing Mitigation",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
    current_severity = forms.TypedChoiceField(
        label="Current Severity", choices=_SEVERITY_CHOICES, coerce=int
    )
    current_likelihood = forms.TypedChoiceField(
        label="Current Likelihood", choices=_LIKELIHOOD_CHOICES, coerce=int
    )
    further_mitigation = forms.CharField(
        label="Further Mitigation",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
    revised_severity = forms.TypedChoiceField(
        label="Revised Severity",
        choices=_OPT_SEVERITY_CHOICES,
        coerce=int,
        empty_value=None,
        required=False,
    )
    revised_likelihood = forms.TypedChoiceField(
        label="Revised Likelihood",
        choices=_OPT_LIKELIHOOD_CHOICES,
        coerce=int,
        empty_value=None,
        required=False,
    )
    owner = forms.CharField(label="Owner", max_length=200)
    action_due_on = forms.DateField(label="Action Due", required=False)
    next_review_on = forms.DateField(label="Next Review", required=False)


class SecondAssessmentForm(Form):
    """Record independent second assessment and Accountable Manager endorsement."""

    second_assessor = forms.CharField(label="Second Assessor", max_length=200)
    further_mitigation = forms.CharField(
        label="Further Mitigation",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
    revised_severity = forms.TypedChoiceField(
        label="Revised Severity",
        choices=_OPT_SEVERITY_CHOICES,
        coerce=int,
        empty_value=None,
        required=False,
    )
    revised_likelihood = forms.TypedChoiceField(
        label="Revised Likelihood",
        choices=_OPT_LIKELIHOOD_CHOICES,
        coerce=int,
        empty_value=None,
        required=False,
    )
    action_due_on = forms.DateField(label="Action Due", required=False)
    endorsed_by = forms.CharField(
        label="Accountable Manager Endorsement", max_length=200, required=False
    )
    endorsed_on = forms.DateField(label="Endorsed", required=False)
    next_review_on = forms.DateField(label="Next Review", required=False)


class CloseHazardForm(Form):
    """Close a mitigated hazard."""

    closed_on = forms.DateField(label="Closed")
