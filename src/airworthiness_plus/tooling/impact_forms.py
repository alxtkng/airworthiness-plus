"""Forms for technical reviews and the separate closure decision."""

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.programme.models import WorkDone
from airworthiness_plus.releases.models import Release
from airworthiness_plus.tooling.calibration_forms import date_field, evidence_field
from airworthiness_plus.tooling.calibration_models import CalibrationReinstatement
from airworthiness_plus.tooling.forms import submission_field
from airworthiness_plus.tooling.impact_models import CandidateKind, DispositionOutcome, FollowUpKind


class SearchForm(Form):
    request_id = submission_field()
    starts_on = date_field("Last Defensible In-Tolerance Date")
    ends_on = date_field("Search Through Removal From Use")
    known_good = evidence_field("Last Defensible In-Tolerance Evidence")
    removed = evidence_field("Removal Evidence and Conflicting Dates")
    sources = evidence_field("Sources and Coverage Checked")
    rationale = evidence_field("Inclusive Search Rationale")


class CandidateForm(Form):
    request_id = submission_field()
    kind = forms.ChoiceField(
        label="Candidate Kind",
        choices=[(entry, entry.label) for entry in (CandidateKind.GAP, CandidateKind.EXTERNAL)],
    )
    occurred_on = date_field("Date or Start of Gap")
    period_end = date_field("End of Gap", required=False)
    subject = forms.CharField(label="Affected Subject or Gap", max_length=200)
    source = evidence_field("Attributable Source")
    evidence = evidence_field("Evidence or Limits of Coverage")
    work = forms.ModelChoiceField(
        label="Original Work Done", queryset=WorkDone.objects.all(), required=False
    )


class ReferenceChoice(forms.ModelChoiceField):  # type: ignore[type-arg]
    def label_from_instance(self, obj: CalibrationReinstatement) -> str:
        order = obj.decision.certificate.order
        return (
            f"{order.tool.asset_id} · {obj.decision.certificate.number} · "
            f"{order.range_from:g} to {order.range_to:g} {order.unit}"
        )


class DispositionForm(Form):
    request_id = submission_field()
    outcome = forms.ChoiceField(label="Technical Disposition", choices=DispositionOutcome.choices)
    evidence = evidence_field("Signed Evidence and Decision Rationale")
    instruction = forms.CharField(
        label="Task Instruction and Revision", max_length=240, required=False
    )
    method = forms.CharField(label="Permitted Method", max_length=240, required=False)
    configuration = forms.CharField(
        label="Direction or Configuration", max_length=150, required=False
    )
    setting = forms.DecimalField(
        label="Task Setting", max_digits=16, decimal_places=6, required=False
    )
    rule = forms.CharField(
        label="Conformity Decision Rule and Coverage", max_length=240, required=False
    )
    measured_on = date_field("Independent Measurement Date", required=False)
    reference_tool = ReferenceChoice(
        label="Independent Tool Calibration",
        queryset=CalibrationReinstatement.objects.select_related(
            "decision__certificate__order__tool"
        ),
        required=False,
    )
    minimum = forms.DecimalField(
        label="Task Lower Limit", max_digits=16, decimal_places=6, required=False
    )
    maximum = forms.DecimalField(
        label="Task Upper Limit", max_digits=16, decimal_places=6, required=False
    )
    measured = forms.DecimalField(
        label="Measured Value", max_digits=16, decimal_places=6, required=False
    )
    uncertainty = forms.DecimalField(
        label="Expanded Uncertainty", max_digits=16, decimal_places=6, min_value=0, required=False
    )
    unit = forms.CharField(label="Unit", max_length=24, required=False)
    corrective_work = forms.ModelChoiceField(
        label="Corrective Work Done", queryset=WorkDone.objects.all(), required=False
    )


class FollowUpForm(Form):
    request_id = submission_field()
    kind = forms.ChoiceField(label="Required Follow-Up", choices=FollowUpKind.choices)
    requirement = evidence_field("Required Action and Evidence")


class VerifyFollowUpForm(Form):
    request_id = submission_field()
    evidence = evidence_field("Signed Verification and Outcome")
    work = forms.ModelChoiceField(
        label="Corrective Work Done", queryset=WorkDone.objects.all(), required=False
    )
    release = forms.ModelChoiceField(
        label="Subsequent Release", queryset=Release.objects.all(), required=False
    )


class TransitionForm(Form):
    request_id = submission_field()
    evidence = evidence_field("Signed Scope, Rationale and Evidence")
