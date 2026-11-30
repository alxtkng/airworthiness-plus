"""Forms of the Training section (REQ-580 to REQ-619)."""

from typing import Any

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.people.models import Person, StaffGroup
from airworthiness_plus.training.models import STAGES, Subject


class PersonChoice(forms.ModelChoiceField):  # type: ignore[type-arg]
    """A person of the organisation who has not left, by name and role."""

    def label_from_instance(self, obj: Any) -> str:
        return f"{obj.full_name}, {obj.role}" if obj.role else str(obj.full_name)


class PeopleChoice(forms.ModelMultipleChoiceField):  # type: ignore[type-arg]
    """People of the organisation who have not left."""

    def label_from_instance(self, obj: Any) -> str:
        return f"{obj.full_name}, {obj.role}" if obj.role else str(obj.full_name)


def _current_people() -> Any:
    return Person.objects.filter(left_on__isnull=True).order_by("full_name")


class PersonTrainingForm(Form):
    """Record a completed session for the person whose page it is reached from."""

    subject = forms.ChoiceField(label="Training Subject", choices=Subject.choices)
    stage = forms.ChoiceField(
        label="Stage",
        choices=[(stage, stage) for stage in STAGES],
        help_text="Recurrent, or the initial stage the evidence shows.",
    )
    completed_on = forms.DateField(label="Completed On")
    evidence_reference = forms.CharField(label="Evidence Reference", max_length=160)
    delivered_by = forms.CharField(label="Delivered By", max_length=160, required=False)
    due_on = forms.DateField(
        label="Renewal Due On",
        required=False,
        help_text="Leave empty to use the organisation's training cycle.",
    )


class TrainingRecordForm(PersonTrainingForm):
    """Record a completed session for anyone of the organisation."""

    person = PersonChoice(label="Person", queryset=Person.objects.none())

    field_order = ["person"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = _current_people()  # type: ignore[attr-defined]


class BookingForm(Form):
    """Book a session for one or more people."""

    people = PeopleChoice(label="People", queryset=Person.objects.none())
    subjects = forms.MultipleChoiceField(
        label="Training", choices=Subject.choices, widget=forms.CheckboxSelectMultiple
    )
    booked_for = forms.DateField(label="Date")
    delivered_by = forms.CharField(label="Delivered By", max_length=160)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["people"].queryset = _current_people()  # type: ignore[attr-defined]


class NotRequiredForm(Form):
    """Record that a subject is not required for a person's role."""

    person = PersonChoice(label="Person", queryset=Person.objects.none())
    subject = forms.ChoiceField(label="Training Subject", choices=Subject.choices)
    reason = forms.CharField(label="Reason", max_length=300)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = _current_people()  # type: ignore[attr-defined]


class CycleForm(Form):
    """Change the organisation's cycle for one subject."""

    first_due_months = forms.IntegerField(
        label="First Due, Months After Joining",
        min_value=0,
        max_value=120,
        required=False,
        help_text="Leave empty where the first is due by no number of months.",
    )
    interval_months = forms.IntegerField(
        label="Renewed Every, Months", min_value=1, max_value=120, required=False
    )
    required_for = forms.MultipleChoiceField(
        label="Required For",
        choices=StaffGroup.choices,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
