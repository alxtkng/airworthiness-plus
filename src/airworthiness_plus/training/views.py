"""Pages of the Training section (REQ-580 to REQ-619).

Every view names the action it takes, and the role matrix is checked on the
server before it runs (REQ-006). A record of another organisation is not
found, because the database does not show it (REQ-003).
"""

import uuid

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.people.models import Person
from airworthiness_plus.training import services
from airworthiness_plus.training.forms import (
    BookingForm,
    CycleForm,
    NotRequiredForm,
    PersonTrainingForm,
    TrainingRecordForm,
)
from airworthiness_plus.training.models import Subject, TrainingExemption


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


@never_cache
@requires(Action.VIEW_RECORDS)
def recurrent_training(request: HttpRequest) -> HttpResponse:
    """Everyone's recurrent training, booked sessions and the cycles (REQ-582 to REQ-587)."""
    user = _user(request)
    today = aircraft_services.today()
    settings = services.settings_of(user.organisation)
    return render(
        request,
        "training/recurrent.html",
        {
            "lines": services.recurrent_training(user.organisation, today),
            "subjects": [setting.cycle.title for setting in settings.values()],
            "sessions": services.booked_sessions(user.organisation, today),
            "settings": settings.values(),
            "exemptions": TrainingExemption.objects.filter(ended_on__isnull=True).select_related(
                "person"
            ),
            "may_record": user.may(Action.RECORD_TRAINING),
            "may_book": user.may(Action.BOOK_TRAINING),
            "may_set": user.may(Action.SET_TRAINING_CYCLES),
        },
    )


def _form_page(
    request: HttpRequest, title: str, form: object, button: str, person: Person | None = None
) -> HttpResponse:
    return render(
        request,
        "training/form.html",
        {"title": title, "form": form, "button": button, "person": person},
    )


@never_cache
@requires(Action.RECORD_TRAINING)
@require_http_methods(["GET", "POST"])
def record_training(request: HttpRequest) -> HttpResponse:
    """Record a completed session for anyone of the organisation (REQ-581)."""
    form = TrainingRecordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        values = dict(form.cleaned_data)
        person = values.pop("person")
        try:
            services.record_training(person, **values)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("recurrent_training")
    return _form_page(request, "Record Training", form, "Record Training")


def record_person_training(request: HttpRequest, person_id: uuid.UUID) -> HttpResponse:
    """Record a completed session from a person's page (REQ-299, REQ-581)."""
    person = get_object_or_404(Person, pk=person_id)
    form = PersonTrainingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_training(person, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("person", person_id=person.id)
    return _form_page(request, "Record Recurrent Training", form, "Save Training", person)


@never_cache
@requires(Action.BOOK_TRAINING)
@require_http_methods(["GET", "POST"])
def book_training(request: HttpRequest) -> HttpResponse:
    """Book a session for one or more people (REQ-586)."""
    form = BookingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            services.book_training(_user(request).organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("recurrent_training")
    return _form_page(request, "Book Training", form, "Book Training")


@never_cache
@requires(Action.RECORD_TRAINING)
@require_http_methods(["GET", "POST"])
def record_not_required(request: HttpRequest) -> HttpResponse:
    """Record that a subject is not required for a person's role (REQ-585)."""
    form = NotRequiredForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        values = dict(form.cleaned_data)
        person = values.pop("person")
        try:
            services.record_not_required(person, **values)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("recurrent_training")
    return _form_page(request, "Record Not Required for Role", form, "Record Not Required")


@never_cache
@requires(Action.RECORD_TRAINING)
@require_POST
def end_not_required(request: HttpRequest, exemption_id: uuid.UUID) -> HttpResponse:
    """Record that the subject is required again (REQ-585)."""
    exemption = get_object_or_404(TrainingExemption, pk=exemption_id)
    try:
        services.end_not_required(exemption)
    except services.RefusedError:
        pass
    return redirect("recurrent_training")


@never_cache
@requires(Action.SET_TRAINING_CYCLES)
@require_http_methods(["GET", "POST"])
def change_training_cycle(request: HttpRequest, subject: str) -> HttpResponse:
    """Change the organisation's own cycle for one subject (REQ-580)."""
    if subject not in Subject.values:
        raise Http404
    organisation = _user(request).organisation
    setting = services.settings_of(organisation)[subject]
    initial = {
        "first_due_months": setting.cycle.stages[0].months_from_joining,
        "interval_months": setting.cycle.interval_months,
        "required_for": list(setting.required_for),
    }
    form = CycleForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            services.set_cycle(organisation, subject=subject, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("recurrent_training")
    return _form_page(request, f"Change {setting.cycle.title} Cycle", form, "Save Cycle")
