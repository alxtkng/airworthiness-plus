"""Forms for Compliance Monitoring: audit programme and findings (REQ-420 to REQ-424)."""

from typing import Any

from django import forms

from airworthiness_plus.compliance.models import (
    ArtefactType,
    AuditItem,
    AuditType,
    Control,
    ControlType,
    FindingLevel,
    RegulatoryClause,
)
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations.models import Organisation


class PlanAuditForm(Form):
    """Plan an audit in the Compliance Monitoring audit programme."""

    area = forms.CharField(label="Area", max_length=200)
    audit_type = forms.ChoiceField(label="Audit Type", choices=AuditType.choices)
    planned_on = forms.DateField(label="Planned")
    auditor = forms.CharField(label="Auditor", max_length=200)


class CompleteAuditForm(Form):
    """Record completion of a planned or unannounced audit."""

    completed_on = forms.DateField(label="Completed")


class RaiseFindingForm(Form):
    """Raise a Level 1 or Level 2 compliance finding."""

    reference = forms.CharField(label="Reference", max_length=40)
    title = forms.CharField(label="Finding", max_length=200)
    audit_item = forms.ModelChoiceField(
        label="Audit",
        queryset=AuditItem.objects.none(),
        required=False,
    )
    source = forms.CharField(label="From", max_length=200, required=False)
    level = forms.ChoiceField(label="Level", choices=FindingLevel.choices)
    raised_on = forms.DateField(label="Raised")
    owner = forms.CharField(label="Owner", max_length=200)
    due_on = forms.DateField(label="Corrective Action Due")
    immediate_action = forms.CharField(
        label="Immediate Action",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )

    def __init__(self, *args: Any, organisation: Organisation | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if organisation is not None:
            self.fields["audit_item"].queryset = AuditItem.objects.filter(  # type: ignore[attr-defined]
                organisation=organisation
            )


class UpdateFindingForm(Form):
    """Record root cause, corrective action plan, and submission for verification."""

    root_cause = forms.CharField(
        label="Root Cause", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    immediate_action = forms.CharField(
        label="Immediate Action", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    corrective_action_plan = forms.CharField(
        label="Corrective Action Plan", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    due_on = forms.DateField(label="Corrective Action Due")
    plan_accepted_on = forms.DateField(label="Plan Accepted", required=False)
    action_submitted_on = forms.DateField(label="Action Submitted", required=False)


class VerifyFindingForm(Form):
    """Verify corrective action and close a finding."""

    verified_on = forms.DateField(label="Verified")
    verified_by = forms.CharField(label="Verified By", max_length=200)
    verification_notes = forms.CharField(
        label="Verification Notes", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )


class ControlForm(Form):
    """Add an internal control to the Compliance Monitoring register."""

    reference = forms.CharField(label="Reference", max_length=40)
    title = forms.CharField(label="Control", max_length=200)
    control_type = forms.ChoiceField(label="Control Type", choices=ControlType.choices)
    owner = forms.CharField(label="Owner", max_length=200)
    description = forms.CharField(
        label="Description", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )


class ControlClauseLinkForm(Form):
    """Link an internal control to a regulatory clause."""

    control = forms.ModelChoiceField(label="Control", queryset=Control.objects.none())
    clause = forms.ModelChoiceField(
        label="Regulatory Clause", queryset=RegulatoryClause.objects.none()
    )

    def __init__(self, *args: Any, organisation: Organisation | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if organisation is not None:
            self.fields["control"].queryset = Control.objects.filter(  # type: ignore[attr-defined]
                organisation=organisation, superseded_by__isnull=True
            )
            self.fields["clause"].queryset = RegulatoryClause.objects.filter(  # type: ignore[attr-defined]
                organisation=organisation, superseded_by__isnull=True
            )


class AuditEngagementForm(Form):
    """Start an ISO 19011 audit engagement."""

    reference = forms.CharField(label="Reference", max_length=40)
    title = forms.CharField(label="Engagement", max_length=200)
    lead_auditor = forms.CharField(label="Lead Auditor", max_length=200)
    planned_start = forms.DateField(label="Planned Start")
    planned_end = forms.DateField(label="Planned End")
    scope = forms.CharField(label="Scope", widget=forms.Textarea(attrs={"rows": 3}), required=False)


class WorkpaperForm(Form):
    """Record an audit workpaper under an engagement."""

    reference = forms.CharField(label="Reference", max_length=40)
    title = forms.CharField(label="Workpaper", max_length=200)
    procedure = forms.CharField(
        label="Test Procedure", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    conclusion = forms.CharField(
        label="Conclusion", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    prepared_by = forms.CharField(label="Prepared By", max_length=200)
    prepared_on = forms.DateField(label="Prepared")


class EvidenceArtefactForm(Form):
    """Attach an objective evidence artefact with optional SHA-256 digest."""

    reference = forms.CharField(label="Reference", max_length=40)
    title = forms.CharField(label="Evidence", max_length=200)
    artefact_type = forms.ChoiceField(label="Artefact Type", choices=ArtefactType.choices)
    collected_by = forms.CharField(label="Collected By", max_length=200)
    collected_on = forms.DateField(label="Collected")
    sha256_digest = forms.CharField(label="SHA-256 Digest", max_length=64, required=False)
