"""Forms for controlled documents and revisions. Labels follow design-system/Writing.md."""

from typing import Any

from django import forms

from airworthiness_plus.documentation import exposition
from airworthiness_plus.documentation.models import (
    Audience,
    DocumentRevision,
    Kind,
    Notice,
    NoticeKind,
    Route,
    Stage,
)
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.people.models import Person


def _people() -> Any:
    """Everyone of the organisation who has not left, by name."""
    return Person.objects.filter(left_on__isnull=True).order_by("full_name", "id")


class DocumentForm(Form):
    """Enter a controlled document in the register, with the revision in force."""

    title = forms.CharField(label="Document", max_length=200)
    kind = forms.ChoiceField(label="Type", choices=Kind.choices)
    owner = forms.ModelChoiceField(label="Owner", queryset=Person.objects.none())
    revision = forms.CharField(label="Revision in Force", max_length=60)
    effective_on = forms.DateField(label="Effective")
    route = forms.ChoiceField(label="Route", choices=Route.choices, initial=Route.INTERNAL)
    authority_approved_on = forms.DateField(
        label="Approved by the Civil Aviation Authority", required=False
    )
    next_review_on = forms.DateField(label="Next Review")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["owner"].queryset = _people()  # type: ignore[attr-defined]


class ChangeDocumentForm(Form):
    """Change who owns a document and when it is next reviewed."""

    owner = forms.ModelChoiceField(label="Owner", queryset=Person.objects.none())
    next_review_on = forms.DateField(label="Next Review")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["owner"].queryset = _people()  # type: ignore[attr-defined]


class RevisionForm(Form):
    """Start a revision of a document outside the exposition. It is revised internally."""

    label = forms.CharField(label="Revision", max_length=60)
    changes = forms.CharField(label="Changes", widget=forms.Textarea)
    started_on = forms.DateField(label="Started")


class ExpositionRevisionForm(Form):
    """Start a revision of the exposition, naming the chapters it changes."""

    label = forms.CharField(label="Revision", max_length=60)
    route = forms.ChoiceField(
        label="Route",
        choices=[(Route.OWN_PROCEDURE, "Own Procedure"), (Route.PRIOR_APPROVAL, "Prior Approval")],
    )
    chapters = forms.MultipleChoiceField(
        label="Chapters Changed",
        choices=exposition.chapter_choices,
        widget=forms.CheckboxSelectMultiple,
    )
    changes = forms.CharField(
        label="Changes, If More Than the Chapters", widget=forms.Textarea, required=False
    )
    started_on = forms.DateField(label="Started")


class IssueForm(Form):
    """Issue a revision in review on the day it takes effect."""

    issued_on = forms.DateField(
        label="Effective", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
    )
    next_review_on = forms.DateField(
        label="Next Review", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
    )


class ApprovalForm(Form):
    """Record the day the Civil Aviation Authority approved a revision."""

    approved_on = forms.DateField(label="Approved by the Civil Aviation Authority")


class WithdrawForm(Form):
    """Withdraw a revision that will not be issued."""

    withdrawn_on = forms.DateField(label="Withdrawn")


class SubmissionForm(Form):
    """Record the day the amendment was sent to the Civil Aviation Authority."""

    submitted_on = forms.DateField(label="Sent to the Civil Aviation Authority")


class NoticeForm(Form):
    kind = forms.ChoiceField(label="Type", choices=NoticeKind.choices)
    subject = forms.CharField(label="Subject", max_length=200)
    body = forms.CharField(label="Notice Text", widget=forms.Textarea)
    issued_on = forms.DateField(label="Issued")


class ReadingForm(Form):
    revision = forms.ModelChoiceField(
        label="Issued Document Revision", queryset=DocumentRevision.objects.none(), required=False
    )
    notice = forms.ModelChoiceField(
        label="Issued Notice", queryset=Notice.objects.none(), required=False
    )
    part = forms.ChoiceField(
        label="Exposition Part",
        choices=[("", "Whole Document"), *exposition.PARTS.items()],
        required=False,
    )
    audience = forms.ChoiceField(label="Assign To", choices=Audience.choices)
    people = forms.ModelMultipleChoiceField(
        label="People for Selected Staff or New Starter",
        queryset=Person.objects.none(),
        required=False,
    )
    due_on = forms.DateField(label="Due Date, Except for a New Starter", required=False)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        revisions = DocumentRevision.objects.filter(stage=Stage.ISSUED).select_related("document")
        self.fields["revision"].queryset = revisions  # type: ignore[attr-defined]
        self.fields["revision"].label_from_instance = lambda r: f"{r.document.title}, {r.label}"  # type: ignore[attr-defined]
        self.fields["notice"].queryset = Notice.objects.all()  # type: ignore[attr-defined]
        self.fields["people"].queryset = _people()  # type: ignore[attr-defined]
