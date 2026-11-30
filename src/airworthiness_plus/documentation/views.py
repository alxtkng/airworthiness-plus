"""Pages for controlled documents, revisions and the exposition (REQ-540 to REQ-565).

Every view names the action it takes, and the role matrix is checked on
the server before it runs (REQ-006). A record of another organisation is
not found, because the database does not show it (REQ-003).
"""

import uuid
from collections.abc import Callable
from typing import Any

from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.permissions import requires
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.documentation import exposition, reading, safety_policy, services
from airworthiness_plus.documentation.forms import (
    ApprovalForm,
    ChangeDocumentForm,
    DocumentForm,
    ExpositionRevisionForm,
    IssueForm,
    NoticeForm,
    ReadingForm,
    RevisionForm,
    SubmissionForm,
    WithdrawForm,
)
from airworthiness_plus.documentation.models import (
    ControlledDocument,
    DocumentRevision,
    Kind,
    Notice,
    Reading,
    ReadingRecipient,
    Route,
    Stage,
)
from airworthiness_plus.interface import formatting
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType
from airworthiness_rules.documents import next_review_proposed


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101  guaranteed by ``requires``
    return user


@never_cache
@requires(Action.VIEW_RECORDS)
def manuals_page(request: HttpRequest) -> HttpResponse:
    """The register of controlled documents (REQ-540, REQ-541)."""
    user = _user(request)
    lines = services.document_lines(user.organisation, services.today())
    return render(
        request,
        "documentation/manuals.html",
        {
            "lines": lines,
            "counts": services.register_counts(user.organisation, lines),
            "exposition": services.exposition_document(),
            "may_record": user.may(Action.RECORD_CONTROLLED_DOCUMENT),
        },
    )


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_http_methods(["GET", "POST"])
def add_document(request: HttpRequest) -> HttpResponse:
    """Enter a controlled document in the register with the revision in force (REQ-540)."""
    user = _user(request)
    form = DocumentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            document = services.add_document(user.organisation, by=user, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("document", document_id=document.id)
    return render(
        request,
        "documentation/form.html",
        {"form": form, "title": "Add a Document", "button": "Add Document"},
    )


def _revision_form(document: ControlledDocument, data: Any = None) -> Form:
    if document.kind == Kind.EXPOSITION:
        return ExpositionRevisionForm(data)
    return RevisionForm(data)


def _document_page(
    request: HttpRequest,
    document: ControlledDocument,
    *,
    refused: Form | None = None,
    change_form: Form | None = None,
    revision_form: Form | None = None,
) -> HttpResponse:
    user = _user(request)
    on = services.today()
    in_progress = services.open_revision(document)
    return render(
        request,
        "documentation/document.html",
        {
            "document": document,
            "current": services.current_revision(document),
            "in_progress": in_progress,
            "lines": services.revision_lines(user.organisation, on, document),
            "layout": safety_policy.LAYOUT if document.kind == Kind.SAFETY_POLICY else (),
            "amc": safety_policy.AMC,
            "may_record": user.may(Action.RECORD_CONTROLLED_DOCUMENT),
            "refused": refused,
            "change_form": change_form
            or ChangeDocumentForm(
                initial={"owner": document.owner_id, "next_review_on": document.next_review_on}
            ),
            "revision_form": revision_form or _revision_form(document),
            "issue_form": IssueForm(
                auto_id="issue_%s",
                initial={"issued_on": on, "next_review_on": next_review_proposed(on)},
            ),
            "approval_form": ApprovalForm(),
            "withdraw_form": WithdrawForm(),
            "submission_form": SubmissionForm(),
            "needs_approval": in_progress is not None
            and in_progress.route == Route.PRIOR_APPROVAL
            and in_progress.authority_approved_on is None,
            "is_exposition": document.kind == Kind.EXPOSITION,
            "entered": services.ENTERED,
            "draft": Stage.DRAFT,
            "in_review": Stage.IN_REVIEW,
        },
    )


def _document(document_id: uuid.UUID) -> ControlledDocument:
    return get_object_or_404(ControlledDocument.objects.select_related("owner"), pk=document_id)


@never_cache
@requires(Action.VIEW_RECORDS)
def document_page(request: HttpRequest, document_id: uuid.UUID) -> HttpResponse:
    """One controlled document, its revisions and, for the safety policy, its layout."""
    return _document_page(request, _document(document_id))


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def change_document(request: HttpRequest, document_id: uuid.UUID) -> HttpResponse:
    """Change who owns a document and when it is next reviewed (REQ-540, REQ-541)."""
    document = _document(document_id)
    form = ChangeDocumentForm(request.POST)
    if form.is_valid():
        try:
            services.change_document(document, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("document", document_id=document.id)
    return _document_page(request, document, change_form=form)


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def start_revision(request: HttpRequest, document_id: uuid.UUID) -> HttpResponse:
    """Start a revision as a draft (REQ-542, REQ-545)."""
    document = _document(document_id)
    form = _revision_form(document, request.POST)
    if form.is_valid():
        values = dict(form.cleaned_data)
        values.setdefault("route", Route.INTERNAL)
        try:
            services.start_revision(document, **values)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("document", document_id=document.id)
    if services.open_revision(document) is not None:
        # The form is not on the page while a revision is open: say why it was refused.
        return _document_page(request, document, refused=form)
    return _document_page(request, document, revision_form=form)


def _on_revision(
    request: HttpRequest,
    revision_id: uuid.UUID,
    form_class: type[Form] | None,
    act: Callable[[DocumentRevision, dict[str, Any]], object],
) -> HttpResponse:
    """Run one step of a revision from a small form on its document's page."""
    revision = get_object_or_404(DocumentRevision, pk=revision_id)
    document = _document(revision.document_id)
    form = form_class(request.POST) if form_class else None
    if form is None or form.is_valid():
        try:
            act(revision, form.cleaned_data if form else {})
        except services.RefusedError as error:
            if form is None:
                form = Form({})
                form.is_valid()
            form.add_error(None, str(error))
        else:
            return redirect("document", document_id=document.id)
    return _document_page(request, document, refused=form)


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def put_revision_in_review(request: HttpRequest, revision_id: uuid.UUID) -> HttpResponse:
    """Move a draft revision into review (REQ-542)."""
    return _on_revision(request, revision_id, None, lambda r, _: services.put_in_review(r))


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def return_revision_to_draft(request: HttpRequest, revision_id: uuid.UUID) -> HttpResponse:
    """Return a revision in review to its draft (REQ-542)."""
    return _on_revision(request, revision_id, None, lambda r, _: services.return_to_draft(r))


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def record_revision_approval(request: HttpRequest, revision_id: uuid.UUID) -> HttpResponse:
    """Record the day the Civil Aviation Authority approved a revision (REQ-543)."""
    return _on_revision(
        request,
        revision_id,
        ApprovalForm,
        lambda r, data: services.record_authority_approval(r, data["approved_on"]),
    )


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def issue_revision(request: HttpRequest, revision_id: uuid.UUID) -> HttpResponse:
    """Issue a revision in review on the day it takes effect (REQ-542, REQ-548)."""
    user = _user(request)
    return _on_revision(
        request,
        revision_id,
        IssueForm,
        lambda r, data: services.issue_revision(r, by=user, **data),
    )


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def withdraw_revision(request: HttpRequest, revision_id: uuid.UUID) -> HttpResponse:
    """Withdraw a revision that will not be issued (REQ-542)."""
    return _on_revision(
        request,
        revision_id,
        WithdrawForm,
        lambda r, data: services.withdraw_revision(r, data["withdrawn_on"]),
    )


@never_cache
@requires(Action.RECORD_CONTROLLED_DOCUMENT)
@require_POST
def record_revision_sent(request: HttpRequest, revision_id: uuid.UUID) -> HttpResponse:
    """Record the day the amendment went to the Civil Aviation Authority (REQ-544)."""
    return _on_revision(
        request,
        revision_id,
        SubmissionForm,
        lambda r, data: services.record_submission(r, data["submitted_on"]),
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def revisions_page(request: HttpRequest) -> HttpResponse:
    """Revisions in progress, then those issued or withdrawn, and what changed (REQ-565)."""
    user = _user(request)
    return render(
        request,
        "documentation/revisions.html",
        {"lines": services.revision_lines(user.organisation, services.today())},
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def exposition_page(request: HttpRequest) -> HttpResponse:
    """The chapters of the exposition, what does each, and its revisions (REQ-560 to REQ-564)."""
    user = _user(request)
    document = services.exposition_document()
    held = approvals.types_held(user.organisation)
    parts = [
        (
            letter,
            heading,
            [
                (chapter, exposition.modules(chapter))
                for chapter in exposition.CHAPTERS
                if chapter.part == letter
            ],
        )
        for letter, heading in exposition.PARTS.items()
    ]
    return render(
        request,
        "documentation/exposition.html",
        {
            "document": document,
            "current": services.current_revision(document) if document else None,
            "lines": services.revision_lines(user.organisation, services.today(), document)
            if document
            else [],
            "parts": parts,
            "totals": exposition.totals(),
            "is_cao": ApprovalType.PART_CAO in held,
            "has_other_layout": any(
                t in held for t in (ApprovalType.PART_CAMO, ApprovalType.PART_145)
            ),
        },
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def notices_page(request: HttpRequest) -> HttpResponse:
    user = _user(request)
    notices = Notice.objects.annotate(
        total=Count("reading__recipients"),
        acknowledged=Count(
            "reading__recipients",
            filter=Q(reading__recipients__acknowledged_at__isnull=False)
            | ~Q(reading__recipients__previous_evidence=""),
        ),
    )
    return render(
        request,
        "documentation/notices.html",
        {"notices": notices, "may_record": user.may(Action.MANAGE_READING)},
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def notice_page(request: HttpRequest, notice_id: uuid.UUID) -> HttpResponse:
    return render(
        request, "documentation/notice.html", {"notice": get_object_or_404(Notice, pk=notice_id)}
    )


@never_cache
@requires(Action.MANAGE_READING)
@require_http_methods(["GET", "POST"])
def issue_notice(request: HttpRequest) -> HttpResponse:
    """Issue a safety or quality notice to staff (REQ-549)."""
    form = NoticeForm(
        request.POST if request.method == "POST" else None, initial={"issued_on": services.today()}
    )
    if form.is_valid():
        try:
            notice = reading.issue_notice(_user(request).organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("notice", notice_id=notice.id)
    return render(
        request,
        "documentation/form.html",
        {"form": form, "title": "Issue a Notice", "button": "Issue Notice"},
    )


@never_cache
@requires(Action.MANAGE_READING)
@require_http_methods(["GET", "POST"])
def assign_reading(request: HttpRequest) -> HttpResponse:
    """Assign a notice or issued revision to staff (REQ-552)."""
    form = ReadingForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            reading.assign(_user(request).organisation, **form.cleaned_data)
        except services.RefusedError as error:
            form.add_error(None, str(error))
        else:
            return redirect("required_reading")
    return render(
        request,
        "documentation/form.html",
        {"form": form, "title": "Assign Reading", "button": "Assign Reading"},
    )


@never_cache
@requires(Action.VIEW_RECORDS)
def required_reading(request: HttpRequest) -> HttpResponse:
    user = _user(request)
    on = services.today()
    entries = (
        Reading.objects.select_related("notice", "revision__document")
        .prefetch_related("recipients__person")
        .order_by("due_on", "id")
    )
    lines = []
    overdue = awaiting = items = 0
    for entry in entries:
        recipients = list(entry.recipients.all())
        pending = [r for r in recipients if r.acknowledged_at is None and not r.previous_evidence]
        due = "Complete"
        if pending:
            if entry.due_on is None:
                due = "Before Authorisation Is Issued"
            else:
                items += 1
                days = (entry.due_on - on).days
                due = f"{formatting.long_date(entry.due_on)}, {services.remaining(days)}"
                if days < 0:
                    overdue += len(pending)
                else:
                    awaiting += len(pending)
        own = next(
            (r for r in pending if r.person.user_id == user.id and r.person.left_on is None), None
        )
        lines.append(
            {
                "entry": entry,
                "total": len(recipients),
                "done": len(recipients) - len(pending),
                "pending": pending,
                "receipts": recipients,
                "own": own,
                "due": due,
            }
        )
    return render(
        request,
        "documentation/reading.html",
        {
            "lines": lines,
            "items": items,
            "overdue": overdue,
            "awaiting": awaiting,
            "may_record": user.may(Action.MANAGE_READING),
        },
    )


@never_cache
@requires(Action.ACKNOWLEDGE_READING)
@require_POST
def acknowledge_reading(request: HttpRequest, recipient_id: uuid.UUID) -> HttpResponse:
    """Acknowledge reading assigned to the signed-in person (REQ-554)."""
    user = _user(request)
    receipt = get_object_or_404(
        ReadingRecipient, pk=recipient_id, person__user=user, person__left_on__isnull=True
    )
    reading.acknowledge(receipt, user)
    return redirect("required_reading")
