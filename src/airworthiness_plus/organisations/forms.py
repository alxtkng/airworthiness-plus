"""Forms for the Settings page. Labels follow design-system/Writing.md."""

from decimal import Decimal
from typing import Any

from django import forms

from airworthiness_plus.interface.forms import Form
from airworthiness_plus.organisations.configuration import MOST_CYCLES, MOST_DAYS, MOST_HOURS
from airworthiness_plus.organisations.models import ApprovalType, ChangeCategory


class DetailsForm(Form):
    """The name and address of the organisation."""

    name = forms.CharField(label="Organisation Name", max_length=200)
    address = forms.CharField(label="Address", max_length=300, required=False)


class ApprovalHeldForm(Form):
    """Record an approval the organisation holds."""

    approval = forms.ChoiceField(label="Approval", choices=ApprovalType.choices)
    reference = forms.CharField(label="Approval Reference", max_length=40)


class EndApprovalForm(Form):
    """Record that an approval is no longer held."""

    on = forms.DateField(label="No Longer Held From")


class LeadTimesForm(Form):
    """How close a limit must be to show as Due Soon (REQ-212, REQ-213)."""

    due_soon_days = forms.IntegerField(
        label="Calendar Checks and Programme Reviews, Days", min_value=0, max_value=MOST_DAYS
    )
    due_soon_hours = forms.DecimalField(
        label="Hour-Based Checks and Life Limits, Hours",
        min_value=0,
        max_value=MOST_HOURS,
        max_digits=5,
        decimal_places=1,
    )
    due_soon_cycles = forms.IntegerField(
        label="Cycle-Based Checks and Life Limits, Cycles", min_value=0, max_value=MOST_CYCLES
    )
    review_alert = forms.BooleanField(
        label="Earlier Alert for Airworthiness Review Certificates", required=False
    )
    review_alert_days = forms.IntegerField(
        label="Earlier Alert, Days Before Expiry", min_value=1, max_value=MOST_DAYS, required=False
    )

    def clean(self) -> dict[str, Any]:
        """An earlier alert has its days, and they are more than the calendar lead time."""
        data = super().clean() or {}
        if not data.get("review_alert"):
            data["review_alert_days"] = None
            return data
        alert, days = data.get("review_alert_days"), data.get("due_soon_days")
        if "review_alert_days" in self.errors:
            return data
        if alert is None:
            raise forms.ValidationError("Give the Days of the Earlier Alert")
        if days is not None and alert <= days:
            raise forms.ValidationError(
                "The Earlier Alert Is More Days Than the Calendar Lead Time"
            )
        return data


class ReweighThresholdForm(Form):
    """The net mass change over which an aircraft is marked for a reweigh (REQ-257)."""

    threshold = forms.DecimalField(
        label="Reweigh Threshold, Kilograms, Empty for None",
        min_value=Decimal("0.1"),
        max_value=Decimal("999.9"),
        max_digits=4,
        decimal_places=1,
        required=False,
    )


class DeferralLimitsForm(Form):
    """The organisation's default limits for a deferred defect, in days (REQ-214)."""

    deferral_days_non_required = forms.IntegerField(
        label="Pilot-in-Command, Defects on Non-Required Equipment, Days",
        min_value=1,
        max_value=MOST_DAYS,
    )
    deferral_days_with_agreement = forms.IntegerField(
        label="Pilot-in-Command, With Agreement, Other Defects, Days",
        min_value=1,
        max_value=MOST_DAYS,
    )
    deferral_days_certifying_staff = forms.IntegerField(
        label="Certifying Staff, Other Defects, Days", min_value=1, max_value=MOST_DAYS
    )


# Approval and Scope (REQ-682 to REQ-684)

_WORDS = (("Yes", "Yes"), ("No", "No"), ("Not Applicable", "Not Applicable"))


class PrivilegesForm(Form):
    """The privileges of a Part-CAMO or a Part-145 that need specific approval."""

    privileges = forms.MultipleChoiceField(
        label="Privileges Held",
        choices=(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    def __init__(self, *args: Any, choices: list[tuple[str, str]], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["privileges"].choices = choices  # type: ignore[attr-defined]


class ScopeLineForm(Form):
    """Add a line to the scope of work of an approval held."""

    approval = forms.ChoiceField(label="Approval", choices=())
    scope_class = forms.ChoiceField(label="Class", choices=())
    rating = forms.CharField(label="Rating", max_length=200)
    limitation = forms.CharField(label="Limitation", max_length=300, required=False)
    maintenance = forms.ChoiceField(label="Maintenance", choices=_WORDS)
    management = forms.ChoiceField(label="Management", choices=_WORDS)
    review = forms.ChoiceField(label="Review", choices=_WORDS)
    in_scope_from = forms.DateField(label="In Scope From", required=False)

    def __init__(
        self, *args: Any, approvals: list[tuple[str, str]], classes: list[str], **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.fields["approval"].choices = approvals  # type: ignore[attr-defined]
        self.fields["scope_class"].choices = [(one, one) for one in classes]  # type: ignore[attr-defined]


class RemoveScopeLineForm(Form):
    """Record that a line was taken out of the scope of work."""

    on = forms.DateField(label="Removed From Scope")


class ChangeEvidenceForm(Form):
    applied_on = forms.DateField(label="Application Sent", required=False)
    approved_on = forms.DateField(label="Formal Approval Received", required=False)
    approval_reference = forms.CharField(
        label="Formal Approval Reference", required=False, max_length=200
    )
    made_on = forms.DateField(label="Change Made", required=False)
    procedure_due_on = forms.DateField(label="Deadline Under Approved Procedure", required=False)
    notified_on = forms.DateField(label="Description and Amendments Submitted", required=False)
    notification_reference = forms.CharField(
        label="Submission Evidence Reference", required=False, max_length=250
    )


class OrganisationChangeForm(ChangeEvidenceForm):
    approval = forms.ChoiceField(label="Approval", choices=())
    title = forms.CharField(label="Change", max_length=200)
    category = forms.ChoiceField(label="Change Category", choices=ChangeCategory.choices)
    basis = forms.CharField(label="Regulation or Exposition Procedure", max_length=250)
    field_order = ["approval", "title", "category", "basis"]

    def __init__(
        self, *args: Any, approvals: list[tuple[str, str]] | None = None, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.fields["approval"].choices = approvals or []  # type: ignore[attr-defined]
