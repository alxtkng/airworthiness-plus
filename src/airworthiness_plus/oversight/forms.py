"""Organisation Oversight fields, as submitted from the rendered board."""

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.management_system.findings import Level
from airworthiness_plus.people.models import Person


class AuditEvidence(Form):
    audited_on = forms.DateField(label="Audit Date", required=False)
    report_reference = forms.CharField(
        label="Authority Report Reference", max_length=200, required=False
    )
    closed_on = forms.DateField(label="Audit Closed", required=False)


class AuditForm(AuditEvidence):
    approval = forms.ChoiceField(label="Approval", choices=())
    title = forms.CharField(label="Audit", max_length=200)
    planned_month = forms.DateField(
        label="Planned Month",
        required=False,
        input_formats=["%Y-%m"],
        widget=forms.TextInput(attrs={"type": "month"}),
    )
    field_order = ["approval", "title", "planned_month"]


class FindingForm(Form):
    reference = forms.CharField(label="Authority Finding Reference", max_length=20)
    title = forms.CharField(label="Finding", max_length=300)
    level = forms.ChoiceField(label="Level", choices=Level.choices)
    raised_on = forms.DateField(label="Written Communication Received")
    due_on = forms.DateField(label="Initial Deadline Set by the Authority", required=False)
    owner = forms.ModelChoiceField(label="Owner", queryset=Person.objects.none())


class ResponseForm(Form):
    root_cause = forms.CharField(
        label="Root Cause and Contributing Factors", required=False, widget=forms.Textarea
    )
    correction = forms.CharField(label="Correction", required=False, widget=forms.Textarea)
    corrective_action_plan = forms.CharField(
        label="Corrective Action Plan", required=False, widget=forms.Textarea
    )
    plan_accepted_on = forms.DateField(label="Plan Accepted by the Authority", required=False)
    extension_agreed_on = forms.DateField(label="Extension Agreed by the Authority", required=False)
    extension_due_on = forms.DateField(label="Extended Authority Deadline", required=False)
    extension_reference = forms.CharField(
        label="Authority Extension Reference", max_length=200, required=False
    )
    submitted_on = forms.DateField(label="Action Evidence Submitted", required=False)
    verified_on = forms.DateField(label="Verification and Closure Date", required=False)
    verified_by = forms.ModelChoiceField(
        label="Verified By", queryset=Person.objects.none(), required=False
    )
    closure_reference = forms.CharField(
        label="Authority Closure Reference", max_length=200, required=False
    )
