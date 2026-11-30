"""What can be done with controlled documents and their revisions. Views check the role first.

Sources are in ``documentation.models``. What is ours, and not the
regulation's, is in design-system/Decisions.md, Phase 6 Documentation.
"""

from dataclasses import dataclass
from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.documentation import exposition
from airworthiness_plus.documentation.models import (
    OPEN_STAGES,
    ControlledDocument,
    DocumentRevision,
    Kind,
    Route,
    Stage,
)
from airworthiness_plus.interface import formatting
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_plus.programme import due
from airworthiness_rules import documents as rules
from airworthiness_rules.intervals import Unit
from airworthiness_rules.programme import Flag

# What a revision entered with its document says when what it changed is not known.
ENTERED = "In Force When Entered in the Register"


class RefusedError(ValueError):
    """What was asked for does not agree with the regulation or the records."""


def today() -> date:
    """Return today in the United Kingdom, as every other module does."""
    return aircraft_services.today()


def _not_after_today(day: date, what: str) -> None:
    if day > today():
        raise RefusedError(f"{what} Is Not After Today")


def _routes_for(kind: str) -> tuple[str, ...]:
    """The exposition is amended with or without prior approval; anything else is internal."""
    if kind == Kind.EXPOSITION:
        return (Route.PRIOR_APPROVAL, Route.OWN_PROCEDURE)
    return (Route.INTERNAL,)


def _check_owner(owner: Person, on: date) -> None:
    if owner.left_on is not None and owner.left_on < on:
        raise RefusedError("The Owner Has Left the Organisation")


def _changes(kind: str, chapters: list[str], changes: str) -> tuple[list[str], str]:
    """Return the chapters in order and the changes in words (REQ-545)."""
    changes = changes.strip()
    if kind != Kind.EXPOSITION:
        if chapters:
            raise RefusedError("Only a Revision of the Exposition Names Its Chapters")
        if not changes:
            raise RefusedError("A Revision Says What Changed")
        return [], changes
    unknown = [code for code in chapters if code not in exposition.BY_CODE]
    if unknown:
        raise RefusedError("A Revision Names Only Chapters of AMC1 CAO.A.025")
    ordered = [chapter.code for chapter in exposition.CHAPTERS if chapter.code in chapters]
    if not ordered:
        raise RefusedError("A Revision of the Exposition Names the Chapters It Changes")
    return ordered, changes or exposition.describe(ordered)


@transaction.atomic
def add_document(
    organisation: Organisation,
    *,
    title: str,
    kind: Kind | str,
    owner: Person,
    revision: str,
    effective_on: date,
    next_review_on: date,
    route: Route | str,
    authority_approved_on: date | None = None,
    changes: str = "",
    chapters: list[str] | None = None,
    by: User,
) -> ControlledDocument:
    """Enter a controlled document in the register with the revision now in force (REQ-540).

    The revision in force is recorded as issued on the day it took effect.
    Where what it changed is not given, it says that it was in force when
    entered in the register.
    """
    title, revision = title.strip(), revision.strip()
    if kind not in Kind.values:
        raise RefusedError("A Document Has a Known Type")
    if not title or not revision:
        raise RefusedError("A Document Has a Title and the Revision in Force")
    _not_after_today(effective_on, "The Day the Revision Took Effect")
    if next_review_on <= effective_on:
        raise RefusedError("The Next Review Is After the Day the Revision Took Effect")
    if route not in _routes_for(str(kind)):
        raise RefusedError(_route_reason(str(kind)))
    _check_owner(owner, effective_on)
    if route == Route.PRIOR_APPROVAL and (
        authority_approved_on is None or authority_approved_on > effective_on
    ):
        raise RefusedError(
            "A Revision Needing Prior Approval Took Effect Only Once Approved, CAO.A.105(a)"
        )
    if route != Route.PRIOR_APPROVAL:
        authority_approved_on = None
    if changes.strip() or chapters:
        ordered, changes = _changes(str(kind), list(chapters or []), changes)
    else:
        ordered, changes = [], ENTERED
    Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
    if ControlledDocument.objects.filter(title__iexact=title).exists():
        raise RefusedError("A Document of This Title Is Already in the Register")
    if kind == Kind.EXPOSITION and ControlledDocument.objects.filter(kind=Kind.EXPOSITION).exists():
        raise RefusedError("The Organisation Already Has an Exposition")
    document = ControlledDocument.objects.create(
        organisation=organisation,
        title=title,
        kind=kind,
        owner=owner,
        next_review_on=next_review_on,
    )
    DocumentRevision.objects.create(
        organisation=organisation,
        document=document,
        label=revision,
        changes=changes,
        chapters=ordered,
        route=route,
        stage=Stage.ISSUED,
        started_on=authority_approved_on or effective_on,
        authority_approved_on=authority_approved_on,
        issued_on=effective_on,
        issued_by=by,
    )
    return document


def _route_reason(kind: str) -> str:
    if kind == Kind.EXPOSITION:
        return "The Exposition Is Amended With Prior Approval or Under Its Own Procedure"
    return "A Document Outside the Exposition Is Revised Internally"


@transaction.atomic
def change_document(
    document: ControlledDocument, *, owner: Person, next_review_on: date
) -> ControlledDocument:
    """Change who owns a document and when it is next reviewed (REQ-540, REQ-541)."""
    document = ControlledDocument.objects.select_for_update().get(pk=document.pk)
    _check_owner(owner, today())
    current = current_revision(document)
    if (
        current is not None
        and current.issued_on is not None
        and next_review_on <= current.issued_on
    ):
        raise RefusedError("The Next Review Is After the Day the Revision Took Effect")
    document.owner = owner
    document.next_review_on = next_review_on
    document.save(update_fields=["owner", "next_review_on"])
    return document


@transaction.atomic
def start_revision(
    document: ControlledDocument,
    *,
    label: str,
    changes: str,
    route: Route | str,
    started_on: date,
    chapters: list[str] | None = None,
) -> DocumentRevision:
    """Start a revision as a draft (REQ-542). One revision of a document is open at a time."""
    document = ControlledDocument.objects.select_for_update().get(pk=document.pk)
    label = label.strip()
    if not label:
        raise RefusedError("A Revision Has a Number")
    if route not in _routes_for(document.kind):
        raise RefusedError(_route_reason(document.kind))
    ordered, words = _changes(document.kind, list(chapters or []), changes)
    _not_after_today(started_on, "The Day a Revision Is Started")
    if document.revisions.filter(stage__in=OPEN_STAGES).exists():
        raise RefusedError("This Document Already Has a Revision in Progress")
    if document.revisions.filter(label__iexact=label).exists():
        raise RefusedError("This Document Already Has a Revision of That Number")
    current = current_revision(document)
    if current is not None and current.issued_on is not None and started_on < current.issued_on:
        raise RefusedError("A Revision Is Not Started Before the One in Force Took Effect")
    return DocumentRevision.objects.create(
        organisation_id=document.organisation_id,
        document=document,
        label=label,
        changes=words,
        chapters=ordered,
        route=route,
        stage=Stage.DRAFT,
        started_on=started_on,
    )


def _open(revision: DocumentRevision) -> DocumentRevision:
    revision = DocumentRevision.objects.select_for_update().get(pk=revision.pk)
    if revision.stage not in OPEN_STAGES:
        raise RefusedError("This Revision Is No Longer in Progress")
    return revision


@transaction.atomic
def put_in_review(revision: DocumentRevision) -> DocumentRevision:
    """Move a draft into review (REQ-542)."""
    revision = _open(revision)
    if revision.stage != Stage.DRAFT:
        raise RefusedError("This Revision Is Already in Review")
    revision.stage = Stage.IN_REVIEW
    revision.save(update_fields=["stage"])
    return revision


@transaction.atomic
def return_to_draft(revision: DocumentRevision) -> DocumentRevision:
    """Return a revision in review to its draft (REQ-542)."""
    revision = _open(revision)
    if revision.stage != Stage.IN_REVIEW:
        raise RefusedError("This Revision Is Not in Review")
    revision.stage = Stage.DRAFT
    revision.save(update_fields=["stage"])
    return revision


@transaction.atomic
def record_authority_approval(revision: DocumentRevision, approved_on: date) -> DocumentRevision:
    """Record the day the Civil Aviation Authority approved a revision (REQ-543, CAO.A.105(a))."""
    revision = _open(revision)
    if revision.route != Route.PRIOR_APPROVAL:
        raise RefusedError("This Revision Does Not Need Prior Approval")
    if revision.authority_approved_on is not None:
        raise RefusedError("The Approval of This Revision Is Already Recorded")
    _not_after_today(approved_on, "The Day of Approval")
    if approved_on < revision.started_on:
        raise RefusedError("A Revision Is Not Approved Before It Was Started")
    revision.authority_approved_on = approved_on
    revision.save(update_fields=["authority_approved_on"])
    return revision


@transaction.atomic
def issue_revision(
    revision: DocumentRevision, *, issued_on: date, next_review_on: date, by: User
) -> DocumentRevision:
    """Issue a revision in review on the day it takes effect (REQ-542, REQ-543, REQ-548).

    The revision before it stays in the record, superseded. A revision that
    needs prior approval is issued only once approved, and not before the
    day of approval (CAO.A.105(a)). The document's next review becomes the
    day given.
    """
    document = ControlledDocument.objects.select_for_update().get(pk=revision.document_id)
    revision = _open(revision)
    if revision.stage != Stage.IN_REVIEW:
        raise RefusedError("A Revision Is Reviewed Before It Is Issued")
    _not_after_today(issued_on, "The Day a Revision Takes Effect")
    if issued_on < revision.started_on:
        raise RefusedError("A Revision Does Not Take Effect Before It Was Started")
    if revision.route == Route.PRIOR_APPROVAL:
        if revision.authority_approved_on is None:
            raise RefusedError(
                "This Revision Needs the Approval of the Civil Aviation Authority, CAO.A.105(a)"
            )
        if issued_on < revision.authority_approved_on:
            raise RefusedError("A Revision Does Not Take Effect Before It Was Approved")
    current = current_revision(document)
    if current is not None and current.issued_on is not None and issued_on < current.issued_on:
        raise RefusedError("A Revision Does Not Take Effect Before the One in Force")
    if next_review_on <= issued_on:
        raise RefusedError("The Next Review Is After the Day the Revision Takes Effect")
    revision.stage = Stage.ISSUED
    revision.issued_on = issued_on
    revision.issued_by = by
    revision.save(update_fields=["stage", "issued_on", "issued_by"])
    document.next_review_on = next_review_on
    document.save(update_fields=["next_review_on"])
    return revision


@transaction.atomic
def withdraw_revision(revision: DocumentRevision, withdrawn_on: date) -> DocumentRevision:
    """Withdraw a revision that will not be issued. It stays in the record (REQ-542)."""
    revision = _open(revision)
    _not_after_today(withdrawn_on, "The Day a Revision Is Withdrawn")
    if withdrawn_on < revision.started_on:
        raise RefusedError("A Revision Is Not Withdrawn Before It Was Started")
    revision.stage = Stage.WITHDRAWN
    revision.withdrawn_on = withdrawn_on
    revision.save(update_fields=["stage", "withdrawn_on"])
    return revision


@transaction.atomic
def record_submission(revision: DocumentRevision, submitted_on: date) -> DocumentRevision:
    """Record the day the amendment went to the Civil Aviation Authority, once (REQ-544).

    CAO.A.105(b): within 15 days from the day on which the change took place.
    """
    revision = DocumentRevision.objects.select_for_update().get(pk=revision.pk)
    if revision.route != Route.OWN_PROCEDURE or revision.stage != Stage.ISSUED:
        raise RefusedError("Only an Issued Revision Under the Organisation's Own Procedure Is Sent")
    if revision.submitted_on is not None:
        raise RefusedError("The Day This Amendment Was Sent Is Already Recorded")
    _not_after_today(submitted_on, "The Day the Amendment Was Sent")
    if submitted_on < revision.started_on:
        raise RefusedError("An Amendment Is Not Sent Before Its Revision Was Started")
    revision.submitted_on = submitted_on
    revision.save(update_fields=["submitted_on"])
    return revision


def current_revision(document: ControlledDocument) -> DocumentRevision | None:
    """Return the revision in force: the latest issued (REQ-542)."""
    return (
        document.revisions.filter(stage=Stage.ISSUED)
        .order_by("issued_on", "started_on", "label")
        .last()
    )


def open_revision(document: ControlledDocument) -> DocumentRevision | None:
    """Return the revision in progress, if there is one."""
    return document.revisions.filter(stage__in=OPEN_STAGES).first()


def exposition_document() -> ControlledDocument | None:
    """Return the organisation's exposition, if it is in the register."""
    return ControlledDocument.objects.filter(kind=Kind.EXPOSITION).first()


@dataclass(frozen=True)
class DocumentLine:
    """One document of the register and where its review stands (REQ-540, REQ-541)."""

    document: ControlledDocument
    current: DocumentRevision | None
    in_progress: DocumentRevision | None
    flag: Flag
    days: int

    @property
    def next_review(self) -> str:
        """Return the next review as the board writes it: 12 December 2026, 24 Days."""
        text = formatting.long_date(self.document.next_review_on)
        if self.flag is Flag.NONE:
            return text
        return f"{text}, {remaining(self.days)}"


def remaining(days: int) -> str:
    """Write days left as the boards do: 24 Days, Due Today, 5 Days Overdue."""
    if days == 0:
        return "Due Today"
    written = formatting.amount(Unit.CALENDAR, abs(days))
    return f"{written} Overdue" if days < 0 else written


def document_lines(organisation: Organisation, on: date) -> list[DocumentLine]:
    """Return the register, in order of title (REQ-540)."""
    lead = due.thresholds_of(organisation).days
    lines = []
    for document in ControlledDocument.objects.select_related("owner"):
        flag = rules.date_flag(on, document.next_review_on, lead)
        lines.append(
            DocumentLine(
                document=document,
                current=current_revision(document),
                in_progress=open_revision(document),
                flag=flag,
                days=rules.days_left(on, document.next_review_on),
            )
        )
    return lines


@dataclass(frozen=True)
class Register:
    """The counts above the register: 5 Controlled Documents, 2 Revisions in Progress."""

    documents: int
    in_progress: int
    review_due: int
    lead_days: int


def register_counts(organisation: Organisation, lines: list[DocumentLine]) -> Register:
    """Return the counts of the Manuals and Procedures board (REQ-541)."""
    return Register(
        documents=len(lines),
        in_progress=sum(line.in_progress is not None for line in lines),
        review_due=sum(line.flag is not Flag.NONE for line in lines),
        lead_days=due.thresholds_of(organisation).days,
    )


@dataclass(frozen=True)
class RevisionLine:
    """One revision and where it stands (REQ-542 to REQ-545, REQ-565)."""

    revision: DocumentRevision
    send_by: date | None
    send_flag: Flag

    @property
    def status(self) -> str:
        """Return Draft, In Review, Issued 30 October 2026 or Withdrawn 1 June 2026."""
        revision = self.revision
        if revision.stage == Stage.ISSUED and revision.issued_on is not None:
            return f"Issued {formatting.long_date(revision.issued_on)}"
        if revision.stage == Stage.WITHDRAWN and revision.withdrawn_on is not None:
            return f"Withdrawn {formatting.long_date(revision.withdrawn_on)}"
        return str(revision.stage)

    @property
    def changes(self) -> str:
        """Return what changed: the chapters for the exposition, otherwise the words."""
        if self.revision.chapters:
            return exposition.describe(self.revision.chapters)
        return self.revision.changes


def revision_line(revision: DocumentRevision, on: date, lead_days: int) -> RevisionLine:
    """Return one revision with the day its amendment is due at the authority, if one is."""
    send_by = None
    flag = Flag.NONE
    if (
        revision.route == Route.OWN_PROCEDURE
        and revision.stage == Stage.ISSUED
        and revision.issued_on is not None
        and revision.changes != ENTERED
    ):
        send_by = rules.authority_submission_deadline(revision.issued_on)
        if revision.submitted_on is None:
            flag = rules.date_flag(on, send_by, lead_days)
    return RevisionLine(revision, send_by, flag)


def _revision_order(revision: DocumentRevision) -> tuple[int, int, str]:
    open_first = 0 if revision.stage in OPEN_STAGES else 1
    day = revision.issued_on or revision.withdrawn_on or revision.started_on
    return (open_first, -day.toordinal(), revision.document.title)


def revision_lines(
    organisation: Organisation, on: date, document: ControlledDocument | None = None
) -> list[RevisionLine]:
    """Return revisions in progress first, then the rest, latest first (REQ-565)."""
    lead = due.thresholds_of(organisation).days
    revisions = DocumentRevision.objects.select_related("document")
    if document is not None:
        revisions = revisions.filter(document=document)
    return [
        revision_line(revision, on, lead) for revision in sorted(revisions, key=_revision_order)
    ]
