"""Forms of the licence route. Labels follow design-system/Writing.md."""

from typing import Any

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.licensing.models import (
    CATEGORY_CHOICES,
    EVERY_MODULE,
    ROUTE_CHOICES,
    ActivityType,
    AircraftGroup,
    DesignationRole,
    Examiner,
    HeldCategory,
    ProgrammeKind,
    TypeCategory,
)
from airworthiness_plus.people.models import Person, StaffGroup
from airworthiness_rules.licensing import Category, Route


def _people() -> Any:
    return Person.objects.filter(left_on__isnull=True)


class _PersonForm(Form):
    """A form that names the person of the organisation it is for."""

    person = forms.ModelChoiceField(label="Person", queryset=Person.objects.none())

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = _people()  # type: ignore[attr-defined]


class AimForm(_PersonForm):
    """Record that a person works toward a licence category (REQ-710)."""

    category = forms.ChoiceField(label="Category", choices=CATEGORY_CHOICES)
    route = forms.ChoiceField(label="Basic Experience Route", choices=ROUTE_CHOICES)

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if "category" in data:
            data["category"] = Category(data["category"])
        if "route" in data:
            data["route"] = Route(data["route"])
        return data


class CategoryHeldForm(_PersonForm):
    """Record a category of a Part-66 licence a person holds (REQ-711)."""

    category = forms.ChoiceField(label="Category", choices=HeldCategory.choices)
    licence_number = forms.CharField(label="Licence Number", max_length=40)
    held_since = forms.DateField(label="Held Since")


_MODULE_CHOICES = [(module, f"Module {module}") for module in EVERY_MODULE]
_MARK = {"min_value": 0, "max_value": 100, "required": False}


class AttemptForm(_PersonForm):
    """Record an attempt at a module, or book one by leaving the marks out (REQ-712)."""

    category = forms.ChoiceField(label="Category", choices=CATEGORY_CHOICES)
    module = forms.ChoiceField(label="Module", choices=_MODULE_CHOICES)
    sat_on = forms.DateField(label="Date")
    examiner = forms.ChoiceField(label="Examined By", choices=Examiner.choices)
    examining_organisation = forms.CharField(
        label="Part-147 Organisation and Approval", max_length=200, required=False
    )
    after_retraining = forms.BooleanField(
        label="After Part-147 Retraining in the Failed Subjects", required=False
    )
    multi_choice_mark = forms.IntegerField(label="Multi-Choice Mark", **_MARK)  # type: ignore[arg-type]
    essay_mark = forms.IntegerField(label="Essay Mark", **_MARK)  # type: ignore[arg-type]
    certificate_reference = forms.CharField(
        label="Certificate of Recognition", max_length=80, required=False
    )

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if "category" in data:
            data["category"] = Category(data["category"])
        if "examiner" in data:
            data["examiner"] = Examiner(data["examiner"])
        return data


class ResultForm(Form):
    """Record the result of a booked attempt (REQ-712)."""

    multi_choice_mark = forms.IntegerField(label="Multi-Choice Mark", **_MARK)  # type: ignore[arg-type]
    essay_mark = forms.IntegerField(label="Essay Mark", **_MARK)  # type: ignore[arg-type]
    certificate_reference = forms.CharField(
        label="Certificate of Recognition", max_length=80, required=False
    )


class EmploymentForm(_PersonForm):
    """Record one employer of the CAP 741 Employment Record (REQ-714)."""

    employer = forms.CharField(label="Employer", max_length=200)
    position = forms.CharField(label="Position in Company", max_length=120)
    duties = forms.CharField(label="Nature of Duties", max_length=300)
    aircraft_types = forms.CharField(label="Types of Aircraft", max_length=300)
    first_day = forms.DateField(label="From")
    last_day = forms.DateField(label="To", required=False)
    on_operating_aircraft = forms.BooleanField(
        label="Practical Maintenance Experience on Operating Aircraft",
        required=False,
        initial=True,
    )
    recent_for = forms.MultipleChoiceField(
        label="On Aircraft of the Categories",
        choices=CATEGORY_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    confirmed_by = forms.CharField(label="Confirmed By", max_length=200, required=False)
    confirmed_by_position = forms.CharField(label="Their Position", max_length=120, required=False)
    confirmed_on = forms.DateField(label="Confirmed On", required=False)


class ConfirmEmploymentForm(Form):
    """Record the employer's confirmation of a period (REQ-714)."""

    confirmed_by = forms.CharField(label="Confirmed By", max_length=200)
    confirmed_by_position = forms.CharField(label="Their Position", max_length=120)
    confirmed_on = forms.DateField(label="Confirmed On")


class EndEmploymentForm(Form):
    """Give the last day of a continuing period (REQ-714)."""

    last_day = forms.DateField(label="Last Day")


class EntryForm(_PersonForm):
    """Record one task of the CAP 741 Maintenance Experience (REQ-715)."""

    done_on = forms.DateField(label="Date")
    aircraft_registration = forms.CharField(label="Aircraft Registration", max_length=16)
    aircraft_type = forms.CharField(label="Aircraft Type", max_length=150)
    ata_chapter = forms.IntegerField(label="ATA Chapter", min_value=1, max_value=99)
    job_number = forms.CharField(label="Job Number", max_length=80)
    task_detail = forms.CharField(label="Task Detail", max_length=500, widget=forms.Textarea)
    activity_type = forms.ChoiceField(label="Activity Type", choices=ActivityType.choices)
    supervisor = forms.ModelChoiceField(label="Task Supervisor", queryset=Person.objects.none())

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["supervisor"].queryset = _people().filter(  # type: ignore[attr-defined]
            staff_group=StaffGroup.CERTIFYING
        )

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if "activity_type" in data:
            data["activity_type"] = ActivityType(data["activity_type"])
        return data


class CountersignForm(Form):
    """Record the supervisor's countersignature of an entry (REQ-716)."""

    countersigned_on = forms.DateField(label="Countersigned On")
    supervision_confirmed = forms.BooleanField(
        label="The Supervisor Personally Supervised the Task and Signed for It", required=False
    )


# Type training and on the job training (REQ-720 to REQ-729)


class TypeCourseForm(_PersonForm):
    """Record a type course when it is booked (REQ-720)."""

    type_rating = forms.CharField(label="Type Rating", max_length=150)
    category = forms.ChoiceField(label="Category", choices=TypeCategory.choices)
    aircraft_group = forms.ChoiceField(label="Aircraft Group", choices=AircraftGroup.choices)
    provider = forms.CharField(label="Part-147 Organisation and Approval", max_length=200)
    theory_starts_on = forms.DateField(label="Theory From")
    theory_ends_on = forms.DateField(label="Theory To")
    practical_starts_on = forms.DateField(label="Practical From", required=False)
    practical_ends_on = forms.DateField(label="Practical To", required=False)


_PERCENT = {"min_value": 0, "max_value": 100, "required": False}


class CourseResultsForm(Form):
    """Add the results of a type course as they come (REQ-720, REQ-721)."""

    attendance_percent = forms.IntegerField(label="Attendance", **_PERCENT)  # type: ignore[arg-type]
    examination_on = forms.DateField(label="Examination", required=False)
    examination_mark = forms.IntegerField(label="Examination Mark", **_PERCENT)  # type: ignore[arg-type]
    practical_starts_on = forms.DateField(label="Practical From", required=False)
    practical_ends_on = forms.DateField(label="Practical To", required=False)
    practical_assessed_on = forms.DateField(label="Practical Assessed", required=False)
    practical_assessor = forms.CharField(
        label="Designated Assessor", max_length=200, required=False
    )
    certificate_reference = forms.CharField(
        label="Certificate of Recognition", max_length=80, required=False
    )
    certificate_on = forms.DateField(label="Certificate Issued", required=False)


class TypeExaminationForm(_PersonForm):
    """Record a type examination taken in place of type training (REQ-722)."""

    type_rating = forms.CharField(label="Type Rating", max_length=150)
    category = forms.ChoiceField(label="Category", choices=TypeCategory.choices)
    aircraft_group = forms.ChoiceField(
        label="Aircraft Group",
        choices=[(AircraftGroup.GROUP_2, "Group 2"), (AircraftGroup.GROUP_3, "Group 3")],
    )
    sat_on = forms.DateField(label="Date")
    examiner = forms.ChoiceField(label="Examined By", choices=Examiner.choices)
    examining_organisation = forms.CharField(
        label="Part-147 Organisation and Approval", max_length=200, required=False
    )
    examiner_independent = forms.BooleanField(
        label="The Examiner Was Not Involved in the Applicant's Training", required=False
    )
    passed = forms.TypedChoiceField(
        label="Result",
        choices=[("Passed", "Passed"), ("Failed", "Failed")],
        coerce=lambda value: value == "Passed",
    )
    report_reference = forms.CharField(label="Examiner's Report", max_length=80)

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if "examiner" in data:
            data["examiner"] = Examiner(data["examiner"])
        return data


class DesignationForm(_PersonForm):
    """Designate a mentor or an assessor (REQ-724)."""

    role = forms.ChoiceField(label="Role", choices=DesignationRole.choices)
    designated_on = forms.DateField(label="Designated From")
    reference = forms.CharField(label="Exposition Reference", max_length=120)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = _people().filter(  # type: ignore[attr-defined]
            staff_group=StaffGroup.CERTIFYING
        )


class EndDesignationForm(Form):
    """Record the day a designation ended (REQ-724)."""

    ended_on = forms.DateField(label="Ended")


class ProgrammeForm(_PersonForm):
    """Start a task programme (REQ-725)."""

    kind = forms.ChoiceField(label="Programme", choices=ProgrammeKind.choices)
    type_rating = forms.CharField(label="Type Rating", max_length=150)
    category = forms.ChoiceField(label="Category", choices=TypeCategory.choices)
    reference = forms.CharField(label="Programme Reference", max_length=120)
    tasks_required = forms.IntegerField(label="Tasks Required", min_value=1, max_value=999)
    location = forms.CharField(label="Location", max_length=200)
    mentor = forms.ModelChoiceField(
        label="Mentor", queryset=Person.objects.none(), required=False, empty_label="None"
    )
    assessor = forms.ModelChoiceField(
        label="Assessor", queryset=Person.objects.none(), required=False, empty_label="None"
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        certifying = _people().filter(staff_group=StaffGroup.CERTIFYING)
        self.fields["mentor"].queryset = certifying  # type: ignore[attr-defined]
        self.fields["assessor"].queryset = certifying  # type: ignore[attr-defined]


class TaskForm(Form):
    """Record one task of a programme (REQ-726)."""

    done_on = forms.DateField(label="Date")
    aircraft_registration = forms.CharField(label="Aircraft Registration", max_length=16)
    task = forms.CharField(label="Task", max_length=300)
    job_card = forms.CharField(label="Job Card or Work Package", max_length=80)
    signed_by_trainee = forms.BooleanField(label="Signed by the Trainee", required=False)
    supervisor = forms.ModelChoiceField(label="Supervisor", queryset=Person.objects.none())

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["supervisor"].queryset = _people().filter(  # type: ignore[attr-defined]
            staff_group=StaffGroup.CERTIFYING
        )


class RecommendationForm(Form):
    """Record the mentor's recommendation for the final assessment (REQ-727)."""

    recommended_on = forms.DateField(label="Recommended On")


class FinalAssessmentForm(Form):
    """Record the final assessment (REQ-727)."""

    assessed_on = forms.DateField(label="Assessed On")
    passed = forms.TypedChoiceField(
        label="Result",
        choices=[("Passed", "Passed"), ("Failed", "Failed")],
        coerce=lambda value: value == "Passed",
    )
    diversity_confirmed = forms.BooleanField(
        label="The Required Diversity and Quantity of Tasks Is Confirmed", required=False
    )
    candidate_signed = forms.BooleanField(
        label="Signed by the Assessor and the Candidate", required=False
    )
    additional_training = forms.BooleanField(
        label="After Additional Training and a New Mentor Recommendation", required=False
    )
    note = forms.CharField(label="Note", max_length=300, required=False)


class TrainingRulesForm(Form):
    """Change the organisation's rules for on the job training (REQ-729)."""

    mentor_years = forms.IntegerField(
        label="Mentor Has Held the Category, Years", min_value=0, max_value=20
    )
    assessor_years = forms.IntegerField(
        label="Assessor Has Held the Category, Years", min_value=0, max_value=20
    )
    assessor_may_be_mentor = forms.BooleanField(
        label="The Assessor May Be the Trainee's Mentor", required=False
    )
    retake_months = forms.IntegerField(
        label="Months Before a Failed Final Assessment Is Taken Again", min_value=1, max_value=24
    )
    earlier_with_training = forms.BooleanField(
        label="Sooner After Additional Training and a New Mentor Recommendation", required=False
    )
    failures_before_repeat = forms.IntegerField(
        label="Failures After Which the Whole Training Is Repeated", min_value=1, max_value=10
    )
