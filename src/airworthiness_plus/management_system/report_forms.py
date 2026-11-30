"""Forms for external occurrence reporting."""

from datetime import datetime
from typing import Any

from django import forms
from django.utils import timezone

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.management_system.forms import PersonChoice
from airworthiness_plus.management_system.models import Hazard, Recipient, SafetyKind
from airworthiness_plus.management_system.occurrences import UK


class UnitedKingdomTime(forms.DateTimeField):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(widget=forms.DateTimeInput(attrs={"type": "datetime-local"}), **kwargs)

    def to_python(self, value: Any) -> datetime | None:
        with timezone.override(UK):
            return super().to_python(value)


class OccurrenceForm(Form):
    description = forms.CharField(label="What Was Found", widget=forms.Textarea)
    aircraft = forms.ModelChoiceField(
        label="Aircraft", queryset=Aircraft.objects.all(), required=False
    )
    identified_at = UnitedKingdomTime(label="When Identified (United Kingdom Time)")
    identified_by = PersonChoice("Identified By")
    reporter_notified_at = UnitedKingdomTime(
        label="Reporter Notification (if Different From Identification)", required=False
    )
    exceptional_circumstances = forms.CharField(
        label="Exceptional Circumstances", widget=forms.Textarea, required=False
    )


class SendingForm(Form):
    recipient = forms.ChoiceField(label="Recipient", choices=Recipient.choices)
    sent_at = UnitedKingdomTime(label="When Sent (United Kingdom Time)")
    reference = forms.CharField(label="Sending Reference", max_length=100)
    exceptional_circumstances = forms.CharField(
        label="Reason for Late Sending", widget=forms.Textarea, required=False
    )


class FollowUpForm(Form):
    followed_on = forms.DateField(label="Follow-Up Sent", required=False)
    preventive_action = forms.CharField(
        label="Preventive Action", widget=forms.Textarea, required=False
    )
    no_follow_up_reason = forms.CharField(
        label="Why No Follow-Up Is Needed",
        widget=forms.Textarea,
        required=False,
        help_text=(
            "Record why the initial report was closed on issue. If the decision was made "
            "after submission, send the updated status to the Civil Aviation Authority."
        ),
    )


class SafetyIssueForm(Form):
    event_at = UnitedKingdomTime(label="When It Happened (United Kingdom Time)")
    aircraft = forms.ModelChoiceField(
        label="Aircraft", queryset=Aircraft.objects.all(), required=False
    )
    location = forms.CharField(label="Where It Happened", max_length=300)
    kind = forms.ChoiceField(label="Type of Report", choices=SafetyKind.choices)
    description = forms.CharField(label="What Happened", widget=forms.Textarea)
    prevention = forms.CharField(
        label="How It Could Be Prevented", widget=forms.Textarea, required=False
    )
    likelihood = forms.ChoiceField(
        label="Chance of It Happening Again",
        choices=[(v, v) for v in ("Unlikely", "Probable", "Likely")],
    )
    outcome = forms.ChoiceField(
        label="Worst Credible Outcome",
        choices=[(v, v) for v in ("Negligible", "Serious Incident", "Fatal Accident")],
    )
    section = forms.CharField(label="Your Section", max_length=200)


class SafetyAssessmentForm(Form):
    assessed_on = forms.DateField(label="Day Assessed")
    title = forms.CharField(label="Title with Names Removed", max_length=300)
    summary = forms.CharField(label="Summary with Names Removed", widget=forms.Textarea)
    assessment = forms.CharField(
        label="Assessment and Outcome with Names Removed", widget=forms.Textarea
    )
    hazard = forms.ModelChoiceField(
        label="Related Hazard", queryset=Hazard.objects.all(), required=False
    )


class SafetyFeedbackForm(Form):
    feedback_on = forms.DateField(label="Day Feedback Was Given")
    feedback = forms.CharField(label="Feedback for the Reporter", widget=forms.Textarea)
