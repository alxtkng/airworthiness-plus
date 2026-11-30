"""Forms for booking, assessing, signing and following staff competence."""

from typing import Any

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.training import competency
from airworthiness_plus.training.forms import PersonChoice, _current_people
from airworthiness_plus.training.models import Assessment
from airworthiness_rules.competency import CHECKS, OUTSIDE, TRIGGERS


def choices(values: Any) -> list[tuple[str, str]]:
    return [(value, value) for value in values]


class StartAssessment(Form):
    person = PersonChoice(label="Candidate", queryset=_current_people())
    assessor = PersonChoice(label="Assessor", queryset=_current_people())
    reason = forms.ChoiceField(label="Reason", choices=choices(TRIGGERS))
    scope = forms.CharField(label="Position or Scope", max_length=200)
    scheduled_on = forms.DateField(label="Assessment Date")

    def clean(self) -> dict[str, Any]:
        values = super().clean() or {}
        if values.get("assessor") and values.get("person") == values["assessor"]:
            self.add_error("assessor", "Choose a Different Person to Assess the Candidate")
        return values


class MinimumForm(Form):
    minimum = forms.IntegerField(label="Organisation Minimum", min_value=1, max_value=10)


class ChecksForm(Form):
    revision = forms.IntegerField(widget=forms.HiddenInput, label="Assessment Revision")
    locals().update(
        {
            key: forms.ChoiceField(
                label=title,
                choices=[("", "Not Checked"), *choices(("Yes", "No", "Not Applicable"))],
                required=False,
            )
            for key, title in CHECKS.items()
        }
    )


class AnswerForm(Form):
    revision = forms.IntegerField(widget=forms.HiddenInput, label="Assessment Revision")
    rating = forms.ChoiceField(
        label="Rating",
        choices=[
            ("", "Choose a Rating"),
            *choices(map(str, range(1, 11))),
            (OUTSIDE, "Not Applicable to Scope"),
        ],
    )
    feedback = forms.CharField(
        label="Feedback", max_length=1000, required=False, widget=forms.Textarea
    )


class ObservationForm(Form):
    revision = forms.IntegerField(widget=forms.HiddenInput, label="Assessment Revision")
    observed_on = forms.DateField(label="Date Observed")
    activity = forms.CharField(label="Activity Observed", max_length=1000, widget=forms.Textarea)
    rating = forms.ChoiceField(
        label="Score", choices=[("", "Choose a Score"), *choices(map(str, range(1, 11)))]
    )
    development = forms.CharField(label="Development Action", required=False, max_length=1000)
    feedback = forms.CharField(label="Feedback", required=False, max_length=1000)


class VerdictForm(Form):
    revision = forms.IntegerField(widget=forms.HiddenInput, label="Assessment Revision")
    result = forms.ChoiceField(
        label="Assessment Result", choices=choices((competency.COMPETENT, competency.SUPPORT))
    )
    effect = forms.ChoiceField(label="Effect on Authorisation", choices=choices(competency.EFFECTS))
    statement = forms.CharField(
        label="Statement by Assessor", max_length=2000, widget=forms.Textarea
    )
    reassess_on = forms.DateField(label="Reassessment Date", required=False)


class CandidateForm(Form):
    feedback = forms.CharField(
        label="Candidate Feedback", required=False, max_length=2000, widget=forms.Textarea
    )


class MeasureForm(Form):
    kind = forms.ChoiceField(label="Support Measure", choices=choices(competency.MEASURES))
    need = forms.CharField(label="Need", max_length=400)
    due_on = forms.DateField(label="Review By")
    progress = forms.CharField(label="Progress", max_length=400, required=False)


class ProgressForm(Form):
    progress = forms.CharField(label="Progress", max_length=400)
    complete = forms.BooleanField(label="Mark Completed", required=False)
    previous = forms.CharField(label="Previous Progress", widget=forms.HiddenInput, required=False)


class ChangeForm(Form):
    person = PersonChoice(label="Person", queryset=_current_people())
    reported_on = forms.DateField(label="Reported On")
    change = forms.CharField(
        label="Change Affecting Work",
        max_length=300,
        help_text=(
            "Record the effect on work. Keep medical details in the occupational health record."
        ),
    )
    next_step = forms.CharField(label="Next Step", max_length=300)
    assessment = forms.ModelChoiceField(
        label="Follow-Up Assessment", queryset=Assessment.objects.all(), required=False
    )

    def clean(self) -> dict[str, Any]:
        values = super().clean() or {}
        if (assessment := values.get("assessment")) and assessment.person != values.get("person"):
            self.add_error("assessment", "Choose an Assessment for This Person")
        return values
