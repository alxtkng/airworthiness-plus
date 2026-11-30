"""Authority audit records and findings under REQ-689 to REQ-694."""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.management_system.findings import FindingRecord, Level
from airworthiness_plus.organisations.models import Approval, Organisation


class AuthorityAudit(Record):
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    approval = models.ForeignKey(Approval, on_delete=models.PROTECT, related_name="+")
    title = models.CharField(max_length=200)
    planned_month = models.DateField(null=True, blank=True)
    audited_on = models.DateField(null=True, blank=True)
    report_reference = models.CharField(max_length=200, blank=True)
    closed_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["planned_month", "audited_on", "title", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(title="")
                & (Q(planned_month__isnull=False) | Q(audited_on__isnull=False))
                & (Q(planned_month=None) | Q(planned_month__day=1)),
                name="authority_audit_date_or_plan",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        Q(audited_on=None, report_reference="")
                        | (Q(audited_on__isnull=False) & ~Q(report_reference=""))
                    )
                    & (
                        Q(closed_on=None)
                        | Q(audited_on__isnull=False, closed_on__gte=F("audited_on"))
                    )
                ),
                name="authority_audit_report_and_closure",
            ),
        ]


class AuthorityFinding(FindingRecord):
    """The same finding shape as internal monitoring, with the authority's evidence."""

    audit = models.ForeignKey(AuthorityAudit, on_delete=models.PROTECT, related_name="findings")
    due_on = models.DateField("Initial Corrective Action Due", null=True, blank=True)  # type: ignore[assignment]  # Level 1 has no statutory correction period.
    extension_due_on = models.DateField(blank=True, null=True)
    extension_agreed_on = models.DateField(blank=True, null=True)
    extension_reference = models.CharField(max_length=200, blank=True)
    closure_reference = models.CharField(max_length=200, blank=True)

    class Meta(FindingRecord.Meta):
        constraints = [
            *FindingRecord.Meta.constraints,
            models.CheckConstraint(
                condition=(
                    (Q(level=Level.LEVEL_1) | Q(due_on__isnull=False))
                    & (Q(due_on=None) | Q(due_on__gte=F("raised_on")))
                ),
                name="authority_finding_has_authority_period",
            ),
            models.CheckConstraint(
                condition=(
                    Q(extension_due_on=None, extension_agreed_on=None, extension_reference="")
                    | (
                        Q(
                            level=Level.LEVEL_2,
                            extension_agreed_on__isnull=False,
                            extension_due_on__gt=F("due_on"),
                            extension_due_on__isnull=False,
                            extension_agreed_on__gte=F("raised_on"),
                            plan_accepted_on__isnull=False,
                        )
                        & ~Q(extension_reference="")
                    )
                ),
                name="authority_finding_agreed_extension",
            ),
            models.CheckConstraint(
                condition=(
                    Q(verified_on=None, closure_reference="")
                    | (
                        Q(
                            verified_on__isnull=False,
                            submitted_on__isnull=False,
                            verified_on__gte=F("submitted_on"),
                        )
                        & ~Q(closure_reference="")
                    )
                ),
                name="authority_finding_verified_with_authority_evidence",
            ),
        ]
