"""Forms of the Management System. Labels follow design-system/Writing.md."""

from typing import Any

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.management_system.findings import Level
from airworthiness_plus.management_system.models import AuditKind
from airworthiness_plus.people.models import Person
from airworthiness_rules import risk


class PersonChoice(forms.ModelChoiceField):  # type: ignore[type-arg]
    """A person of the organisation who has not left, by name."""

    def __init__(self, label: str, **kwargs: Any) -> None:
        super().__init__(
            queryset=Person.objects.filter(left_on__isnull=True), label=label, **kwargs
        )

    def label_from_instance(self, obj: Person) -> str:
        return obj.full_name


def _scale(words: dict[int, str]) -> list[tuple[int, str]]:
    return [(value, f"{words[value]} {value}") for value in sorted(words, reverse=True)]


class HazardForm(Form):
    """Record a hazard with its risk now and after mitigation (REQ-511, REQ-512)."""

    title = forms.CharField(label="Hazard", max_length=300)
    source = forms.CharField(label="Source", max_length=200)
    raised_on = forms.DateField(label="Raised")
    existing_controls = forms.CharField(label="Controls in Place", widget=forms.Textarea)
    severity_now = forms.TypedChoiceField(
        label="Severity Now", choices=_scale(risk.SEVERITY), coerce=int
    )
    likelihood_now = forms.TypedChoiceField(
        label="Likelihood Now", choices=_scale(risk.LIKELIHOOD), coerce=int
    )
    further_mitigation = forms.CharField(label="Further Mitigation", widget=forms.Textarea)
    severity_after = forms.TypedChoiceField(
        label="Severity After Mitigation", choices=_scale(risk.SEVERITY), coerce=int
    )
    likelihood_after = forms.TypedChoiceField(
        label="Likelihood After Mitigation", choices=_scale(risk.LIKELIHOOD), coerce=int
    )
    owner = PersonChoice("Owner")
    due_on = forms.DateField(label="Mitigation Due")
    assessed_by = PersonChoice("Assessed By")
    next_review_on = forms.DateField(label="Next Review")


class PersonDayForm(Form):
    """Name a person and a day: a second assessment or an endorsement (REQ-513, REQ-514)."""

    by = PersonChoice("Name")
    on = forms.DateField(label="Day")


class ReviewForm(Form):
    """Record a review of a hazard (REQ-515)."""

    reviewed_on = forms.DateField(label="Reviewed")
    next_review_on = forms.DateField(label="Next Review")


class ActionForm(Form):
    """Add an action (REQ-520)."""

    text = forms.CharField(label="Action", max_length=300)
    owner = PersonChoice("Owner")
    due_on = forms.DateField(label="Due")


class DoneForm(Form):
    """Record an action done (REQ-520)."""

    on = forms.DateField(label="Done")
    note = forms.CharField(label="What Was Done", widget=forms.Textarea)


class DayForm(Form):
    """Give a day: verification, plan accepted (REQ-521, REQ-528, REQ-529)."""

    on = forms.DateField(label="Day")


class CycleForm(Form):
    """Record an audit cycle (REQ-524)."""

    starts_on = forms.DateField(label="First Day")
    ends_on = forms.DateField(label="Last Day")


class AuditForm(Form):
    """Plan an audit (REQ-524, REQ-525)."""

    area = forms.CharField(label="Area", max_length=200)
    planned_on = forms.DateField(label="Planned")
    kind = forms.ChoiceField(label="Audit Type", choices=AuditKind.choices)
    auditor = PersonChoice("Auditor")
    responsible = PersonChoice("Responsible for the Area")


class CompleteAuditForm(Form):
    """Record an audit completed (REQ-526)."""

    completed_on = forms.DateField(label="Completed")
    report = forms.CharField(label="What Was Checked", widget=forms.Textarea)


class FindingForm(Form):
    """Raise a finding from an audit (REQ-527)."""

    title = forms.CharField(label="Finding", max_length=300)
    level = forms.ChoiceField(label="Level", choices=Level.choices)
    raised_on = forms.DateField(label="Raised")
    due_on = forms.DateField(label="Corrective Action Due")
    owner = PersonChoice("Owner")


class ResponseForm(Form):
    """Record the root cause, correction and plan of a finding (REQ-528)."""

    root_cause = forms.CharField(label="Root Cause", widget=forms.Textarea)
    correction = forms.CharField(label="Correction", widget=forms.Textarea)
    corrective_action_plan = forms.CharField(label="Corrective Action Plan", widget=forms.Textarea)
