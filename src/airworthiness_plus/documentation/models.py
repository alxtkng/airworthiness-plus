"""Controlled documents and their revisions (REQ-540 to REQ-548).

Sources, read in the UK text of Regulation (EU) No 1321/2014 (Civil Aviation
Authority edition of September 2026, amendment 2) on 29 November 2026:
CAO.A.025 (the exposition, and amendments handled under CAO.A.105),
CAO.A.105(a) and (b) (changes needing prior approval, and changes under the
organisation's own control procedure), 145.A.200(a)(5) and CAMO.A.200(a)(5)
(documentation of key processes and the procedure for amending it).
"""

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import F, Q

from airworthiness_plus.accounts.models import User
from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person


class Kind(models.TextChoices):
    """What a controlled document is. The Manuals and Procedures board's types."""

    EXPOSITION = "Exposition", "Exposition"
    # The board writes Policy. Safety Policy says which policy, so that its
    # layout (AMC1 145.A.200(a)(2), AMC1 CAMO.A.200(a)(2)) can be shown with it.
    SAFETY_POLICY = "Safety Policy", "Safety Policy"
    FORMS = "Forms", "Forms"
    TRAINING = "Training", "Training"
    LOCAL_PROCEDURE = "Local Procedure", "Local Procedure"
    MANUAL = "Manual", "Manual"


class Route(models.TextChoices):
    """How a revision is approved (CAO.A.105, 145.A.85, CAMO.A.130)."""

    PRIOR_APPROVAL = "Prior Approval", "Prior Approval"
    OWN_PROCEDURE = "Own Procedure", "Own Procedure"
    # A document outside the exposition, approved inside the organisation.
    INTERNAL = "Internal", "Internal"


class Stage(models.TextChoices):
    """Where a revision stands. Issued and Withdrawn are final."""

    DRAFT = "Draft", "Draft"
    IN_REVIEW = "In Review", "In Review"
    ISSUED = "Issued", "Issued"
    WITHDRAWN = "Withdrawn", "Withdrawn"


OPEN_STAGES = (Stage.DRAFT, Stage.IN_REVIEW)


class ControlledDocument(Record):
    """One controlled document of the organisation (REQ-540).

    Its revision and the day it took effect are those of its latest issued
    revision. An organisation has one exposition.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    title = models.CharField("Document", max_length=200)
    kind = models.CharField("Type", max_length=40, choices=Kind.choices)
    owner = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="+")
    next_review_on = models.DateField("Next Review")

    class Meta:
        ordering = ["title"]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=Kind.values) & ~Q(title=""),
                name="document_has_a_title_and_a_known_type",
            ),
            models.UniqueConstraint(
                fields=["organisation", "title"], name="document_title_used_once"
            ),
            models.UniqueConstraint(
                fields=["organisation"],
                condition=Q(kind=Kind.EXPOSITION),
                name="document_one_exposition",
            ),
        ]

    def __str__(self) -> str:
        return self.title


class DocumentRevision(Record):
    """One revision of a controlled document (REQ-542 to REQ-545).

    Started as a draft, put in review, then issued on the day it takes
    effect, or withdrawn. One revision of a document is open at a time. An
    issued or withdrawn revision is never changed, except that the day an
    amendment was sent to the Civil Aviation Authority is recorded once.
    The database holds these rules (``documentation.sql``).
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    document = models.ForeignKey(
        ControlledDocument, on_delete=models.PROTECT, related_name="revisions"
    )
    label = models.CharField("Revision", max_length=60)
    changes = models.TextField("Changes")
    # The chapters of the exposition the revision changes (AMC1 CAO.A.025).
    chapters = ArrayField(models.CharField(max_length=6), default=list, blank=True)
    route = models.CharField("Route", max_length=20, choices=Route.choices)
    stage = models.CharField("Status", max_length=20, choices=Stage.choices, default=Stage.DRAFT)
    started_on = models.DateField("Started")
    authority_approved_on = models.DateField(
        "Approved by the Civil Aviation Authority", null=True, blank=True
    )
    issued_on = models.DateField("Effective", null=True, blank=True)
    issued_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, related_name="+")
    withdrawn_on = models.DateField("Withdrawn", null=True, blank=True)
    submitted_on = models.DateField("Sent to the Civil Aviation Authority", null=True, blank=True)

    class Meta:
        ordering = ["started_on", "label"]
        constraints = [
            models.CheckConstraint(
                condition=Q(route__in=Route.values)
                & Q(stage__in=Stage.values)
                & ~Q(label="")
                & ~Q(changes=""),
                name="revision_has_a_label_changes_route_and_stage",
            ),
            models.UniqueConstraint(
                fields=["document", "label"], name="document_revision_label_used_once"
            ),
            models.UniqueConstraint(
                fields=["document"],
                condition=Q(stage__in=OPEN_STAGES),
                name="document_revision_one_open",
            ),
            models.CheckConstraint(
                condition=(
                    Q(stage=Stage.ISSUED, issued_on__isnull=False, withdrawn_on__isnull=True)
                    & Q(issued_on__gte=F("started_on"))
                )
                | Q(stage=Stage.WITHDRAWN, issued_on__isnull=True, withdrawn_on__isnull=False)
                | Q(stage__in=OPEN_STAGES, issued_on__isnull=True, withdrawn_on__isnull=True),
                name="revision_stage_has_its_dates",
            ),
            # A revision needing prior approval is issued only once approved,
            # and not before (CAO.A.105(a)).
            models.CheckConstraint(
                condition=Q(authority_approved_on__isnull=True)
                | Q(route=Route.PRIOR_APPROVAL, authority_approved_on__gte=F("started_on")),
                name="revision_approval_only_for_prior_approval",
            ),
            models.CheckConstraint(
                condition=~Q(route=Route.PRIOR_APPROVAL, stage=Stage.ISSUED)
                | Q(authority_approved_on__isnull=False, issued_on__gte=F("authority_approved_on")),
                name="revision_prior_approval_issued_after_approval",
            ),
            # The amendment sent under the organisation's own procedure
            # (CAO.A.105(b)), only for an issued revision.
            models.CheckConstraint(
                condition=Q(submitted_on__isnull=True)
                | Q(
                    route=Route.OWN_PROCEDURE,
                    stage=Stage.ISSUED,
                    submitted_on__gte=F("started_on"),
                ),
                name="revision_sent_only_under_own_procedure",
            ),
        ]

    def __str__(self) -> str:
        return self.label
