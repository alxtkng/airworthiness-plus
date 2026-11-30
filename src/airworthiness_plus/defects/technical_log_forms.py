"""Forms of the technical log system and the flight details (REQ-489 to REQ-494)."""

from django import forms

from airworthiness_plus.defects.models import LogBasis
from airworthiness_plus.interface.forms import Form


class SystemForm(Form):
    basis = forms.ChoiceField(label="Why There Is a Technical Log", choices=LogBasis.choices)
    operator = forms.CharField(label="Operator Name and Address", max_length=300)
    reference = forms.CharField(label="Technical Log System Reference", max_length=150)
    approval_reference = forms.CharField(
        label="Civil Aviation Authority Approval of the Initial Issue",
        max_length=150,
        required=False,
        help_text="Needed for commercial air transport, specialised operations and training.",
    )
    approved_on = forms.DateField(label="Approved On", required=False)
    amendment_procedure = forms.CharField(
        label="Exposition Procedure for Amendments", max_length=200, required=False
    )
    support = forms.CharField(
        label="Maintenance Support Information",
        max_length=600,
        help_text="Whom to contact if a problem arises while operating, AMC M.A.306(a) Section 5.",
    )
    effective_on = forms.DateField(label="Effective From")


class DetailForm(Form):
    took_off_at = forms.TimeField(label="Take-Off Time")
    landed_at = forms.TimeField(label="Landing Time")
    flight_hours = forms.DecimalField(
        label="Flight Time in Hours", max_digits=5, decimal_places=1, min_value=0.1, max_value=24
    )
    landings = forms.IntegerField(label="Landings", min_value=1, max_value=999)
    total_hours = forms.DecimalField(
        label="Running Total of Flying Hours", max_digits=8, decimal_places=1, min_value=0.1
    )
    fuel = forms.CharField(label="Fuel Uplifted and on Board", max_length=200)
    oil = forms.CharField(label="Oil Uplifted", max_length=100)
    pre_flight_by = forms.CharField(label="Pre-Flight Inspection Signed By", max_length=200)
    commander = forms.CharField(label="Commander", max_length=200)
    nil_defects = forms.BooleanField(label="Commander Signed for No Defects", required=False)
    source_reference = forms.CharField(label="Technical Log Page", max_length=150)
