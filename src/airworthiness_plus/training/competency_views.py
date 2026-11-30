"""Staff competency register and the assigned assessor's form."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from airworthiness_plus.accounts.permissions import requires, signed_in
from airworthiness_plus.accounts.permissions import signed_in_user as _user
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.aircraft import services as aircraft
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.training import competency as work
from airworthiness_plus.training import competency_forms as forms
from airworthiness_plus.training.models import (
    AbilityChange,
    Assessment,
    AssessmentStandard,
    SupportMeasure,
)
from airworthiness_rules.competency import CHECKS, QUESTIONS, SECTIONS, TRIGGERS


def _entry(
    request: HttpRequest,
    title: str,
    form: Form,
    save: Callable[[dict[str, Any]], Any],
    *,
    record: Assessment | None = None,
    button: str = "Save",
) -> HttpResponse:
    if request.method == "POST" and form.is_valid():
        try:
            saved = save(dict(form.cleaned_data))
        except work.Refused as error:
            form.add_error(None, str(error))
        else:
            detail = saved if isinstance(saved, Assessment) else record
            return (
                redirect("competency_form", assessment_id=detail.pk)
                if detail
                else redirect("competency_assessments")
            )
    return render(
        request,
        "training/competency_entry.html",
        {"title": title, "form": form, "record": record, "button": button},
    )


def _record(assessment_id: UUID) -> Assessment:
    return get_object_or_404(
        Assessment.objects.select_related("person", "assessor"), pk=assessment_id
    )


def _assigned(request: HttpRequest, record: Assessment) -> None:
    if record.assessor.user_id != _user(request).pk:
        raise PermissionDenied


@requires(Action.VIEW_RECORDS)
def register(request: HttpRequest) -> HttpResponse:
    """Read the assessment register, support measures and reasons for assessment."""
    user = _user(request)
    manage = user.may(Action.MANAGE_ASSESSMENTS)
    records = Assessment.objects.select_related("person", "assessor").order_by(
        "-scheduled_on", "person__full_name"
    )
    measures = SupportMeasure.objects.select_related("assessment__person").order_by("due_on")
    return render(
        request,
        "training/competency.html",
        {
            "rows": [
                (
                    record,
                    work.due_state(record),
                    manage or user.pk in (record.person.user_id, record.assessor.user_id),
                )
                for record in records
            ],
            "minimum": work.minimum_for(user),
            "may_set": user.may(Action.SET_TRAINING_CYCLES),
            "manage": manage,
            "measures": measures if manage else measures.filter(assessment__person__user=user),
            "changes": AbilityChange.objects.select_related("person", "assessment").order_by(
                "-reported_on"
            )
            if manage
            else [],
            "triggers": TRIGGERS.items(),
        },
    )


@requires(Action.VIEW_RECORDS)
def detail(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Read the assessment form and its scored sections."""
    record, user = _record(assessment_id), _user(request)
    if not user.may(Action.MANAGE_ASSESSMENTS) and user.id not in (
        record.person.user_id,
        record.assessor.user_id,
    ):
        raise PermissionDenied
    sections = work.summary(record)
    groups = [
        (
            section,
            [(key, title, prompt, record.answers.get(key, {})) for key, title, prompt in items],
            sections[section],
        )
        for section, items in SECTIONS.items()
    ]
    return render(
        request,
        "training/assessment.html",
        {
            "record": record,
            "state": work.due_state(record),
            "groups": groups,
            "low_scores": [
                (QUESTIONS[key][0] if key in QUESTIONS else "Activity Observed", answer["rating"])
                for key, answer in record.answers.items()
                if isinstance(answer.get("rating"), int) and answer["rating"] < record.minimum
            ],
            "checks": [(title, record.checks.get(key)) for key, title in CHECKS.items()],
            "job": record.answers.get("job", {}),
            "job_summary": sections["On the Job"],
            "below": sum(s.below for s in sections.values()),
            "edit": record.assessor.user_id == user.pk
            and user.may(Action.CONDUCT_ASSESSMENT)
            and not record.assessor_signed_on
            and not record.evidence_reference,
            "candidate": record.person.user_id == user.pk
            and record.assessor_signed_on
            and not record.candidate_signed_on,
            "manage": user.may(Action.MANAGE_ASSESSMENTS),
            "measures": record.measures.order_by("due_on"),
        },
    )


@requires(Action.MANAGE_ASSESSMENTS)
@require_http_methods(["GET", "POST"])
def start(request: HttpRequest) -> HttpResponse:
    """Book a named candidate and assessor for a position or scope."""
    user = _user(request)

    def save(values: dict[str, Any]) -> Assessment:
        with transaction.atomic():
            record, created = Assessment.objects.get_or_create(
                organisation=user.organisation,
                person=values["person"],
                reason=values["reason"],
                scheduled_on=values["scheduled_on"],
                scope=values["scope"],
                defaults={"assessor": values["assessor"], "minimum": work.minimum_for(user)},
            )
            if not created and record.assessor != values["assessor"]:
                raise work.Refused("An Assessment Is Already Booked for This Scope and Date")
            return record

    return _entry(
        request,
        "Start an Assessment",
        forms.StartAssessment(request.POST or None),
        save,
        button="Book Assessment",
    )


@requires(Action.SET_TRAINING_CYCLES)
@require_http_methods(["GET", "POST"])
def standard(request: HttpRequest) -> HttpResponse:
    """Set the organisation's minimum for new assessments."""
    user = _user(request)
    return _entry(
        request,
        "Assessment Standard",
        forms.MinimumForm(request.POST or None, initial={"minimum": work.minimum_for(user)}),
        lambda data: AssessmentStandard.objects.update_or_create(
            organisation=user.organisation, defaults=data
        ),
        button="Save Standard",
    )


@requires(Action.CONDUCT_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def checks(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Record pre-interview checks for the assigned candidate."""
    record = _record(assessment_id)
    _assigned(request, record)
    return _entry(
        request,
        "Pre-Interview Checks",
        forms.ChecksForm(
            request.POST or None, initial={**record.checks, "revision": record.revision}
        ),
        lambda data: work.save_checks(record, _user(request), data.pop("revision"), data),
        record=record,
        button="Save Checks",
    )


@requires(Action.CONDUCT_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def question(request: HttpRequest, assessment_id: UUID, key: str) -> HttpResponse:
    """Record one applicable score or mark a question outside scope."""
    record = _record(assessment_id)
    _assigned(request, record)
    if key not in QUESTIONS:
        raise Http404
    return _entry(
        request,
        QUESTIONS[key][0],
        forms.AnswerForm(
            request.POST or None,
            initial={**record.answers.get(key, {}), "revision": record.revision},
        ),
        lambda data: work.answer(record, _user(request), key=key, **data),
        record=record,
        button="Save Answer",
    )


@requires(Action.CONDUCT_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def observation(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Record the dated observation, score and development action."""
    record = _record(assessment_id)
    _assigned(request, record)
    initial = {
        **record.answers.get("job", {}),
        "revision": record.revision,
        "observed_on": record.observed_on,
        "activity": record.activity,
        "development": record.development,
    }
    return _entry(
        request,
        "On the Job",
        forms.ObservationForm(request.POST or None, initial=initial),
        lambda data: work.answer(record, _user(request), key="job", **data),
        record=record,
        button="Save Observation",
    )


@requires(Action.CONDUCT_ASSESSMENT)
@require_http_methods(["GET", "POST"])
def verdict(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Sign the completed assessment and its authorisation decision as the assigned assessor."""
    record = _record(assessment_id)
    _assigned(request, record)
    return _entry(
        request,
        "Statement by Assessor",
        forms.VerdictForm(request.POST or None, initial={"revision": record.revision}),
        lambda data: work.finalise(record, _user(request), **data),
        record=record,
        button="Sign as Assessor",
    )


@signed_in
@require_http_methods(["GET", "POST"])
def candidate(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Sign the assessor's completed form as its named candidate."""
    record = _record(assessment_id)
    if record.person.user_id != _user(request).pk:
        raise PermissionDenied
    return _entry(
        request,
        "Candidate Feedback",
        forms.CandidateForm(request.POST or None),
        lambda data: work.sign_candidate(record, _user(request), **data),
        record=record,
        button="Sign as Candidate",
    )


@requires(Action.MANAGE_ASSESSMENTS)
@require_http_methods(["GET", "POST"])
def measure(request: HttpRequest, assessment_id: UUID) -> HttpResponse:
    """Record a support measure linked to an assessment."""
    record = _record(assessment_id)

    def save(data: dict[str, Any]) -> None:
        if data["due_on"] < aircraft.today():
            raise work.Refused("Choose Today or a Later Review Date")
        with transaction.atomic():
            Assessment.objects.select_for_update().get(pk=record.pk)
            SupportMeasure.objects.get_or_create(
                organisation_id=record.organisation_id, assessment=record, **data
            )

    return _entry(
        request,
        "Add Support Measure",
        forms.MeasureForm(request.POST or None),
        save,
        record=record,
        button="Record Support",
    )


@requires(Action.MANAGE_ASSESSMENTS)
@require_http_methods(["GET", "POST"])
def progress(request: HttpRequest, measure_id: UUID) -> HttpResponse:
    """Update progress and retain completion of a support measure."""
    item = get_object_or_404(SupportMeasure, pk=measure_id)

    def save(data: dict[str, Any]) -> None:
        with transaction.atomic():
            current = SupportMeasure.objects.select_for_update().get(pk=item.pk)
            if current.completed_on or current.progress != data["previous"]:
                raise work.Refused("Reopen the Support Measure Before Saving")
            current.progress = data["progress"]
            if data["complete"]:
                current.completed_on = aircraft.today()
            current.save(update_fields=["progress", "completed_on"])

    return _entry(
        request,
        "Support Progress",
        forms.ProgressForm(
            request.POST or None, initial={"previous": item.progress, "progress": item.progress}
        ),
        save,
        record=item.assessment,
        button="Save Progress",
    )


@requires(Action.MANAGE_ASSESSMENTS)
@require_http_methods(["GET", "POST"])
def ability(request: HttpRequest) -> HttpResponse:
    """Record the operational change and any linked reassessment."""

    def save(data: dict[str, Any]) -> None:
        if data["reported_on"] > aircraft.today():
            raise work.Refused("A Change Cannot Be Reported in the Future")
        AbilityChange.objects.create(organisation_id=_user(request).organisation_id, **data)

    return _entry(
        request,
        "Record Change in Ability",
        forms.ChangeForm(request.POST or None),
        save,
        button="Record Change",
    )
