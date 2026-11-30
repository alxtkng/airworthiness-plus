"""External occurrence register, sendings and follow-up (REQ-501 to REQ-505)."""

from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.permissions import signed_in_user as _user
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.management_system import occurrences
from airworthiness_plus.management_system.models import Occurrence
from airworthiness_plus.management_system.report_forms import (
    FollowUpForm,
    OccurrenceForm,
    SendingForm,
)


@requires(Action.VIEW_RECORDS)
def register(request: HttpRequest) -> HttpResponse:
    """List the reports and their reporting and follow-up status."""
    now = timezone.now()
    today = now.astimezone(occurrences.UK).date()
    rows = [
        (
            r,
            occurrences.sending_status(r, now),
            occurrences.follow_up_status(r, today),
            occurrences.first_authority_sending(r),
        )
        for r in Occurrence.objects.select_related("aircraft").prefetch_related("sendings")
    ]
    return render(
        request,
        "management_system/occurrences.html",
        {
            "rows": rows,
            "due": sum(f in {"Follow-Up Due", "Follow-Up Overdue"} for _, _, f, _ in rows),
            "past": sum(s == "Past 72 Hours" for _, s, _, _ in rows),
            "sent": sum(
                sent is not None and sent.sent_at.astimezone(occurrences.UK).year == today.year
                for _, _, _, sent in rows
            ),
            "may_record": _user(request).may(Action.RECORD_OCCURRENCE_REPORT),
        },
    )


@requires(Action.RECORD_OCCURRENCE_REPORT)
@require_http_methods(["GET", "POST"])
def add(request: HttpRequest) -> HttpResponse:
    """Record an external occurrence."""
    form = OccurrenceForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        report = occurrences.record(_user(request).organisation, **form.cleaned_data)
        return redirect("occurrence", report.pk)
    return render(
        request,
        "management_system/add_occurrence.html",
        {"form": form},
        status=400 if form.is_bound else 200,
    )


def _detail(
    request: HttpRequest,
    report: Occurrence,
    sending: SendingForm | None = None,
    follow: FollowUpForm | None = None,
) -> HttpResponse:
    now = timezone.now()
    return render(
        request,
        "management_system/occurrence.html",
        {
            "report": report,
            "sending_status": occurrences.sending_status(report, now),
            "deadline": occurrences.deadline(report.identified_at),
            "follow_status": occurrences.follow_up_status(
                report, now.astimezone(occurrences.UK).date()
            ),
            "follow_due": occurrences.follow_up_due(
                report.reporter_notified_at or report.identified_at
            ),
            "may_record": _user(request).may(Action.RECORD_OCCURRENCE_REPORT),
            "sending": sending or SendingForm(),
            "follow": follow or FollowUpForm(),
        },
        status=400 if sending or follow else 200,
    )


@requires(Action.VIEW_RECORDS)
def detail(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Show one occurrence, its sendings and outcome."""
    return _detail(request, get_object_or_404(Occurrence, pk=report_id))


@requires(Action.RECORD_OCCURRENCE_REPORT)
@require_POST
def add_sending(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Record a sending to one recipient."""
    report = get_object_or_404(Occurrence, pk=report_id)
    form = SendingForm(request.POST)
    if form.is_valid():
        try:
            occurrences.record_sending(report, **form.cleaned_data)
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            return redirect("occurrence", report.pk)
    return _detail(request, report, sending=form)


@requires(Action.RECORD_OCCURRENCE_REPORT)
@require_POST
def follow_up(request: HttpRequest, report_id: UUID) -> HttpResponse:
    """Record follow-up results or why no follow-up is needed."""
    report = get_object_or_404(Occurrence, pk=report_id)
    form = FollowUpForm(request.POST)
    if form.is_valid():
        try:
            occurrences.follow_up(report, **form.cleaned_data)
        except ValueError as error:
            form.add_error(None, str(error))
        else:
            return redirect("occurrence", report.pk)
    return _detail(request, report, follow=form)
