"""Pages of the Aircraft Maintenance Licence section (REQ-713, REQ-717, REQ-718).

Every view names the action it takes, and the role matrix is checked on the
server before it runs (REQ-006). A record of another organisation is not
found, because the database does not show it (REQ-003).
"""

import csv
import io
import uuid

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.exports.build import neutralised
from airworthiness_plus.interface.formatting import long_date
from airworthiness_plus.licensing import services
from airworthiness_plus.licensing.forms import (
    AimForm,
    AttemptForm,
    CategoryHeldForm,
    ConfirmEmploymentForm,
    CountersignForm,
    CourseResultsForm,
    DesignationForm,
    EmploymentForm,
    EndDesignationForm,
    EndEmploymentForm,
    EntryForm,
    FinalAssessmentForm,
    ProgrammeForm,
    RecommendationForm,
    ResultForm,
    TaskForm,
    TrainingRulesForm,
    TypeCourseForm,
    TypeExaminationForm,
)
from airworthiness_plus.licensing.models import (
    CategoryHeld,
    EmploymentPeriod,
    ExaminationAttempt,
    ExperienceEntry,
    TaskProgramme,
    TaskRecord,
    TrainingDesignation,
    TypeCourse,
)
from airworthiness_plus.people.models import Person


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


def _may_record(request: HttpRequest) -> bool:
    return _user(request).may(Action.RECORD_LICENCE_TRAINING)


# Basic Examinations (REQ-713)

EXAMINATION_RULES = (
    ("Examined By", "A Part-147 Organisation or the Civil Aviation Authority", "66.A.25(a)"),
    (
        "Pass Mark",
        "75% for the Multi-Choice Part and for Each Essay Question",
        "Appendix II to Part-66, 1.7, 1.8",
    ),
    (
        "How Long a Pass Can Be Used",
        "Passed Within 10 Years Before the Application, Unless Used for a Category Already Issued",
        "66.A.25(d); Appendix II to Part-66, 1.12",
    ),
    ("Part Failed", "Only the Multi-Choice or Essay Part Failed Is Sat Again", "Appendix II, 1.9"),
    (
        "Sitting Again After a Failure",
        "Not Before 90 Days, or 30 Days After Part-147 Retraining in the Failed Subjects",
        "Appendix II to Part-66, 1.11",
    ),
    (
        "Attempts",
        "At Most 3 Consecutive Attempts, Then 1 Year Before the Next Set of 3",
        "Appendix II to Part-66, 1.13",
    ),
)


def _examinations_page(request: HttpRequest, message: str = "", status: int = 200) -> HttpResponse:
    return render(
        request,
        "licensing/examinations.html",
        {
            "sections": services.examination_sections(),
            "held": CategoryHeld.objects.select_related("person").order_by(
                "person__full_name", "category"
            ),
            "rules": EXAMINATION_RULES,
            "may_record": _may_record(request),
            "message": message,
        },
        status=status,
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_GET
def basic_examinations(request: HttpRequest) -> HttpResponse:
    """Module examinations toward a licence category (REQ-713)."""
    return _examinations_page(request)


def _form_page(
    request: HttpRequest, form: object, title: str, button: str, back: tuple[str, str]
) -> HttpResponse:
    return render(
        request,
        "licensing/form.html",
        {"form": form, "title": title, "button": button, "back": back},
    )


_BACK_TO_EXAMINATIONS = ("basic_examinations", "Basic Examinations")
_BACK_TO_LOGBOOK = ("experience_logbook", "Experience Logbook")


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_licence_aim(request: HttpRequest) -> HttpResponse:
    """Record that a person works toward a licence category (REQ-710)."""
    form = AimForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            services.record_aim(data["person"], category=data["category"], route=data["route"])
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("basic_examinations")
    return _form_page(
        request, form, "Record a Licence Aim", "Save Licence Aim", _BACK_TO_EXAMINATIONS
    )


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_category_held(request: HttpRequest) -> HttpResponse:
    """Record a category of a Part-66 licence a person holds (REQ-711)."""
    form = CategoryHeldForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            services.record_category_held(
                data["person"],
                category=data["category"],
                licence_number=data["licence_number"],
                held_since=data["held_since"],
            )
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("basic_examinations")
    return _form_page(
        request, form, "Record a Category Held", "Save Category Held", _BACK_TO_EXAMINATIONS
    )


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_examination(request: HttpRequest) -> HttpResponse:
    """Record an attempt at a module, or book one (REQ-712)."""
    form = AttemptForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        person = data.pop("person")
        try:
            services.record_attempt(person, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("basic_examinations")
    return _form_page(
        request, form, "Record an Examination", "Save Examination", _BACK_TO_EXAMINATIONS
    )


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_POST
def record_examination_result(request: HttpRequest, attempt_id: uuid.UUID) -> HttpResponse:
    """Record the result of a booked attempt (REQ-712)."""
    attempt = get_object_or_404(ExaminationAttempt.objects.select_related("person"), pk=attempt_id)
    form = ResultForm(request.POST)
    if not form.is_valid():
        return _examinations_page(request, _first_error(form), status=400)
    try:
        services.record_result(attempt, **form.cleaned_data)
    except services.RefusedError as error:
        return _examinations_page(request, str(error), status=400)
    return redirect("basic_examinations")


def _first_error(form: object) -> str:
    errors = getattr(form, "errors", {})
    for field, messages in errors.items():
        label = getattr(form, "fields", {}).get(field)
        prefix = f"{label.label}: " if label is not None else ""
        return prefix + str(messages[0])
    return "There Is a Problem"


# Experience Logbook (REQ-717, REQ-718)


def _logbook_page(request: HttpRequest, message: str = "", status: int = 200) -> HttpResponse:
    return render(
        request,
        "licensing/logbook.html",
        {
            "sections": services.experience_sections(),
            "may_record": _may_record(request),
            "may_export": _user(request).may(Action.EXPORT_RECORDS),
            "message": message,
            "today": services.today(),
        },
        status=status,
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_GET
def experience_logbook(request: HttpRequest) -> HttpResponse:
    """Basic experience as in the CAP 741 logbook (REQ-717)."""
    return _logbook_page(request)


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_employment(request: HttpRequest) -> HttpResponse:
    """Record one employer of the CAP 741 Employment Record (REQ-714)."""
    form = EmploymentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        person = data.pop("person")
        try:
            services.record_employment(person, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("experience_logbook")
    return _form_page(request, form, "Record Employment", "Save Employment", _BACK_TO_LOGBOOK)


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_POST
def confirm_employment(request: HttpRequest, period_id: uuid.UUID) -> HttpResponse:
    """Record the employer's confirmation of a period (REQ-714)."""
    period = get_object_or_404(EmploymentPeriod, pk=period_id)
    form = ConfirmEmploymentForm(request.POST)
    if not form.is_valid():
        return _logbook_page(request, _first_error(form), status=400)
    try:
        services.confirm_employment(period, **form.cleaned_data)
    except services.RefusedError as error:
        return _logbook_page(request, str(error), status=400)
    return redirect("experience_logbook")


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_POST
def end_employment(request: HttpRequest, period_id: uuid.UUID) -> HttpResponse:
    """Give the last day of a continuing period (REQ-714)."""
    period = get_object_or_404(EmploymentPeriod, pk=period_id)
    form = EndEmploymentForm(request.POST)
    if not form.is_valid():
        return _logbook_page(request, _first_error(form), status=400)
    try:
        services.end_employment(period, **form.cleaned_data)
    except services.RefusedError as error:
        return _logbook_page(request, str(error), status=400)
    return redirect("experience_logbook")


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_experience_entry(request: HttpRequest) -> HttpResponse:
    """Record one task of the CAP 741 Maintenance Experience (REQ-715)."""
    form = EntryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        person = data.pop("person")
        try:
            services.record_entry(person, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("experience_logbook")
    return _form_page(request, form, "Add an Entry", "Save Entry", _BACK_TO_LOGBOOK)


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_POST
def countersign_experience_entry(request: HttpRequest, entry_id: uuid.UUID) -> HttpResponse:
    """Record the supervisor's countersignature of an entry (REQ-716)."""
    entry = get_object_or_404(ExperienceEntry, pk=entry_id)
    form = CountersignForm(request.POST)
    if not form.is_valid():
        return _logbook_page(request, _first_error(form), status=400)
    try:
        services.countersign(entry, **form.cleaned_data)
    except services.RefusedError as error:
        return _logbook_page(request, str(error), status=400)
    return redirect("experience_logbook")


@never_cache
@requires(Action.VIEW_RECORDS)
@require_GET
def experience_logbook_application(request: HttpRequest, person_id: uuid.UUID) -> HttpResponse:
    """The logbook in the order of CAP 741, to print for a licence application (REQ-718)."""
    person = get_object_or_404(Person, pk=person_id)
    return render(
        request,
        "licensing/application.html",
        {
            "logbook": services.application_logbook(person),
            "may_export": _user(request).may(Action.EXPORT_RECORDS),
        },
    )


@never_cache
@requires(Action.EXPORT_RECORDS)
@require_GET
def experience_logbook_csv(request: HttpRequest, person_id: uuid.UUID) -> HttpResponse:
    """The countersigned entries, collated by ATA chapter, as a CSV file (REQ-718)."""
    person = get_object_or_404(Person, pk=person_id)
    logbook = services.application_logbook(person)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "ATA Chapter",
            "Aircraft Type",
            "Activity Type",
            "Date",
            "Aircraft Registration",
            "Job Number",
            "Task Detail",
            "Supervisor",
            "Supervisor's Licence",
            "Countersigned On",
        ]
    )
    for page in logbook.pages:
        for entry in page.entries:
            writer.writerow(
                [
                    neutralised(value)
                    for value in (
                        page.chapter_text,
                        page.aircraft_type,
                        entry.activity_type,
                        entry.done_on.isoformat(),
                        entry.aircraft_registration,
                        entry.job_number,
                        entry.task_detail,
                        entry.supervisor_name,
                        entry.supervisor_licence,
                        entry.countersigned_on.isoformat() if entry.countersigned_on else "",
                    )
                ]
            )
    response = HttpResponse(buffer.getvalue().encode("utf-8"), content_type="text/csv")
    name = f"experience-logbook-{long_date(services.today())}.csv"
    response["Content-Disposition"] = f'attachment; filename="{name.replace(" ", "-")}"'
    return response


# Type Training (REQ-723)

TYPE_RULES = (
    (
        "Course",
        "A Part-147 Organisation, or as Directly Approved: Theory and Examination, "
        "Practical Training and Assessment",
        "66.A.45(b); Appendix III to Part-66, 1",
    ),
    ("Examination", "Pass Mark 75%", "Appendix III to Part-66, 4.1(g)"),
    (
        "Attendance",
        "No Certificate of Recognition Below the Minimum Attendance, at Least 90%",
        "Appendix III, 3.1(d); AMC to Point 3.1(d), (j)",
    ),
    (
        "Time Limit",
        "Each Element Started and Completed Within 3 Years Before the Application",
        "Appendix III to Part-66, 1(a)(iv), 1(b)(v)",
    ),
    (
        "First Type Rating",
        "Check the Endorsement Route. The CAA Requires "
        "Approved On the Job Training for the First Group 1 Rating",
        "66.A.45(c); CAA, Add a Type Rating",
    ),
    (
        "Group 2 and 3, Type Examination",
        "In Place of Type Training: a Type Examination and Practical Experience on the Type, "
        "Both Within 3 Years; 30 Days After a First Failure, 60 After a Second, a Year Between "
        "Sets of 3",
        "66.A.45(d); Appendix III to Part-66, 5(h)",
    ),
    (
        "Group 3, Full Group Rating",
        "By Practical Experience, With Limitations for Pressurised, Metal, Composite, Wooden "
        "and Metal Tubing and Fabric Aeroplanes Unless Shown. Not Recorded Here Yet",
        "66.A.45(f); 66.A.50",
    ),
)


def _type_page(request: HttpRequest, message: str = "", status: int = 200) -> HttpResponse:
    return render(
        request,
        "licensing/type_training.html",
        {
            "lines": services.course_lines(),
            "examinations": services.type_examination_lines(),
            "rules": TYPE_RULES,
            "may_record": _may_record(request),
            "message": message,
        },
        status=status,
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_GET
def type_training(request: HttpRequest) -> HttpResponse:
    """Type courses, type examinations and the day to apply by (REQ-723)."""
    return _type_page(request)


_BACK_TO_TYPE = ("type_training", "Type Training")
_BACK_TO_JOB = ("on_the_job_training", "On the Job Training")


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_type_course(request: HttpRequest) -> HttpResponse:
    """Record a type course when it is booked (REQ-720)."""
    form = TypeCourseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        person = data.pop("person")
        try:
            services.record_type_course(person, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("type_training")
    return _form_page(request, form, "Book a Type Course", "Save Type Course", _BACK_TO_TYPE)


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_course_results(request: HttpRequest, course_id: uuid.UUID) -> HttpResponse:
    """Add the results of a type course (REQ-720, REQ-721)."""
    course = get_object_or_404(TypeCourse.objects.select_related("person"), pk=course_id)
    initial = {name: getattr(course, name) for name in CourseResultsForm.base_fields}
    form = CourseResultsForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_course_results(course, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("type_training")
    title = f"Record Results, {course.person.full_name}, {course.type_rating}"
    return _form_page(request, form, title, "Save Results", _BACK_TO_TYPE)


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_type_examination(request: HttpRequest) -> HttpResponse:
    """Record a type examination taken in place of type training (REQ-722)."""
    form = TypeExaminationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        person = data.pop("person")
        try:
            services.record_type_examination(person, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("type_training")
    return _form_page(
        request, form, "Record a Type Examination", "Save Type Examination", _BACK_TO_TYPE
    )


# On the Job Training (REQ-728)


def _job_page(request: HttpRequest, message: str = "", status: int = 200) -> HttpResponse:
    organisation = _user(request).organisation
    held = services.training_rules(organisation.pk)
    return render(
        request,
        "licensing/on_the_job_training.html",
        {
            "states": services.programme_states(),
            "designations": TrainingDesignation.objects.select_related("person"),
            "training_rules": held,
            "rules_form": TrainingRulesForm(
                initial={name: getattr(held, name) for name in TrainingRulesForm.base_fields}
            )
            if _user(request).may(Action.CHANGE_ORGANISATION_RECORD)
            else None,
            "may_record": _may_record(request),
            "may_designate": _user(request).may(Action.DESIGNATE_TRAINING_STAFF),
            "message": message,
            "today": services.today(),
        },
        status=status,
    )


@never_cache
@requires(Action.VIEW_RECORDS)
@require_GET
def on_the_job_training(request: HttpRequest) -> HttpResponse:
    """The task logbooks, mentors and assessors, and the final assessment (REQ-728)."""
    return _job_page(request)


@never_cache
@requires(Action.DESIGNATE_TRAINING_STAFF)
@require_http_methods(["GET", "POST"])
def designate_training_staff(request: HttpRequest) -> HttpResponse:
    """Designate a mentor or an assessor (REQ-724)."""
    form = DesignationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        person = data.pop("person")
        try:
            services.designate(person, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("on_the_job_training")
    return _form_page(
        request, form, "Designate a Mentor or Assessor", "Save Designation", _BACK_TO_JOB
    )


@never_cache
@requires(Action.DESIGNATE_TRAINING_STAFF)
@require_POST
def end_designation(request: HttpRequest, designation_id: uuid.UUID) -> HttpResponse:
    """Record the day a designation ended (REQ-724)."""
    designation = get_object_or_404(TrainingDesignation, pk=designation_id)
    form = EndDesignationForm(request.POST)
    if not form.is_valid():
        return _job_page(request, _first_error(form), status=400)
    try:
        services.end_designation(designation, **form.cleaned_data)
    except services.RefusedError as error:
        return _job_page(request, str(error), status=400)
    return redirect("on_the_job_training")


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def start_task_programme(request: HttpRequest) -> HttpResponse:
    """Start a task programme for on the job training or practical experience (REQ-725)."""
    form = ProgrammeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        person = data.pop("person")
        try:
            services.start_programme(person, **data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("on_the_job_training")
    return _form_page(request, form, "Start a Task Programme", "Save Task Programme", _BACK_TO_JOB)


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_task(request: HttpRequest, programme_id: uuid.UUID) -> HttpResponse:
    """Record one task of a programme (REQ-726)."""
    programme = get_object_or_404(TaskProgramme.objects.select_related("person"), pk=programme_id)
    form = TaskForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_task(programme, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("on_the_job_training")
    title = f"Record a Task, {programme.person.full_name}, {programme.type_rating}"
    return _form_page(request, form, title, "Save Task", _BACK_TO_JOB)


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_POST
def countersign_task(request: HttpRequest, task_id: uuid.UUID) -> HttpResponse:
    """Record the supervisor's countersignature of a task (REQ-726)."""
    record = get_object_or_404(TaskRecord, pk=task_id)
    form = CountersignForm(request.POST)
    if not form.is_valid():
        return _job_page(request, _first_error(form), status=400)
    try:
        services.countersign_task(record, **form.cleaned_data)
    except services.RefusedError as error:
        return _job_page(request, str(error), status=400)
    return redirect("on_the_job_training")


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_POST
def record_recommendation(request: HttpRequest, programme_id: uuid.UUID) -> HttpResponse:
    """Record the mentor's recommendation for the final assessment (REQ-727)."""
    programme = get_object_or_404(TaskProgramme, pk=programme_id)
    form = RecommendationForm(request.POST)
    if not form.is_valid():
        return _job_page(request, _first_error(form), status=400)
    try:
        services.recommend(programme, **form.cleaned_data)
    except services.RefusedError as error:
        return _job_page(request, str(error), status=400)
    return redirect("on_the_job_training")


@never_cache
@requires(Action.RECORD_LICENCE_TRAINING)
@require_http_methods(["GET", "POST"])
def record_final_assessment(request: HttpRequest, programme_id: uuid.UUID) -> HttpResponse:
    """Record the final assessment of a completed on the job training (REQ-727)."""
    programme = get_object_or_404(TaskProgramme.objects.select_related("person"), pk=programme_id)
    form = FinalAssessmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_final_assessment(programme, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("on_the_job_training")
    title = f"Record the Final Assessment, {programme.person.full_name}"
    return _form_page(request, form, title, "Save Final Assessment", _BACK_TO_JOB)


@never_cache
@requires(Action.CHANGE_ORGANISATION_RECORD)
@require_POST
def set_training_rules(request: HttpRequest) -> HttpResponse:
    """Change the organisation's rules for on the job training (REQ-729)."""
    form = TrainingRulesForm(request.POST)
    if not form.is_valid():
        return _job_page(request, _first_error(form), status=400)
    try:
        services.set_training_rules(_user(request).organisation.pk, **form.cleaned_data)
    except services.RefusedError as error:
        return _job_page(request, str(error), status=400)
    return redirect("on_the_job_training")
