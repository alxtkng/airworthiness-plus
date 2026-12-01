"""Forms for Compliance Monitoring: audit programme and findings (REQ-420 to REQ-424)."""

from typing import Any

from django import forms

from airworthiness_plus.compliance.models import (
    ArtefactType,
    AuditItem,
    AuditMethod,
    AuditType,
    ConclusionRating,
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
    """Raise a Level 1, Level 2, or Level 3 compliance finding."""

    reference = forms.CharField(label="Reference", max_length=40)
    title = forms.CharField(label="Finding", max_length=200)
    regulation = forms.CharField(label="Regulation", max_length=80, required=False)
    audit_item = forms.ModelChoiceField(
        label="Audit",
        queryset=AuditItem.objects.none(),
        required=False,
    )
    source = forms.CharField(label="From", max_length=200, required=False)
    level = forms.ChoiceField(label="Level", choices=FindingLevel.choices)
    risk_tier = forms.ChoiceField(
        label="Risk Tier",
        choices=[
            ("High", "High (7 Days for Level 2)"),
            ("Medium", "Medium (30 Days for Level 2)"),
            ("Low", "Low (90 Days for Level 2)"),
        ],
        initial="Low",
        required=False,
    )
    raised_on = forms.DateField(label="Raised")
    owner = forms.CharField(label="Owner", max_length=200)
    due_on = forms.DateField(
        label="Corrective Action Due (Leave blank for automatic SLA)", required=False
    )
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


class AuditReportForm(Form):
    """Build and issue a formal Audit Report for an engagement."""

    # Section 1: Header, Scope & Participants
    audit_objectives = forms.CharField(
        label="Audit Objectives", widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    audit_client = forms.CharField(
        label="Audit Client",
        max_length=200,
        required=False,
        initial="Internal Compliance Monitoring Programme",
    )
    operational_area = forms.CharField(label="Operational Area", max_length=200, required=False)
    functional_areas = forms.CharField(label="Functional Areas", max_length=250, required=False)
    audit_mode = forms.ChoiceField(label="Audit Mode", choices=AuditType.choices)
    night_shift = forms.BooleanField(label="Night Shift Coverage", required=False)
    audit_method = forms.ChoiceField(label="Audit Method", choices=AuditMethod.choices)
    is_remote = forms.BooleanField(label="Remote Audit", required=False)
    remote_methodology_statement = forms.CharField(
        label="Remote Audit Methodology Statement",
        widget=forms.Textarea(attrs={"rows": 2}),
        required=False,
    )
    audit_team = forms.CharField(
        label="Audit Team", widget=forms.Textarea(attrs={"rows": 2}), required=False
    )
    report_writer = forms.CharField(label="Report Writer", max_length=200, required=False)
    auditees = forms.CharField(
        label="Auditees", widget=forms.Textarea(attrs={"rows": 2}), required=False
    )

    # Section 2: Audit Criteria, Evidence & Checklists
    audit_criteria = forms.CharField(
        label="Audit Criteria (Regulatory Clauses and Exposition Chapters)",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
    undocumented_practices_found = forms.BooleanField(
        label="Undocumented Practices Found", required=False
    )
    undocumented_practices_notes = forms.CharField(
        label="Undocumented Practices Notes",
        widget=forms.Textarea(attrs={"rows": 2}),
        required=False,
    )

    # Section 4: Conclusions, Limitations & Disclaimers
    conclusion_rating = forms.ChoiceField(
        label="Audit Conclusion Rating",
        choices=[("", "Select Rating"), *ConclusionRating.choices],
        required=False,
    )
    criteria_fulfilment = forms.CharField(
        label="Criteria Fulfilment Statement",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
    scope_limitations = forms.CharField(
        label="Scope Limitations", widget=forms.Textarea(attrs={"rows": 2}), required=False
    )
    diverging_opinions = forms.CharField(
        label="Unresolved Diverging Opinions",
        widget=forms.Textarea(attrs={"rows": 2}),
        required=False,
    )
    sampling_disclaimer = forms.CharField(
        label="Sampling Disclaimer",
        widget=forms.Textarea(attrs={"rows": 2}),
        required=False,
    )
    report_issued_on = forms.DateField(label="Report Issue Date", required=False)
