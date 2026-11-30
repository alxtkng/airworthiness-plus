"""Forms for the commercial records. Labels follow design-system/Writing.md."""

from typing import Any

from django import forms

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial.models import (
    REPLY_DAYS,
    TERMS_DAYS,
    VALID_DAYS,
    Outcome,
    Source,
)
from airworthiness_plus.contracts.models import Contract
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.interface.forms import Form
from airworthiness_rules import money


class RateField(forms.Field):
    """A rate typed as a percentage, held in hundredths of a percent (REQ-620)."""

    widget = forms.TextInput

    def to_python(self, value: Any) -> int | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return money.parse_rate(text)
        except money.NotAnAmountError as error:
            raise forms.ValidationError(str(error)) from error

    def prepare_value(self, value: Any) -> Any:
        if isinstance(value, int):
            return money.rate(value).rstrip("%")
        return value


class AmountField(forms.Field):
    """An amount typed in pounds, held in whole pence (REQ-631)."""

    widget = forms.TextInput

    def to_python(self, value: Any) -> int | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return money.parse_pounds(text)
        except money.NotAnAmountError as error:
            raise forms.ValidationError(str(error)) from error

    def prepare_value(self, value: Any) -> Any:
        if isinstance(value, int):
            return money.pounds(value).lstrip("£")
        return value


class SettingsForm(Form):
    """What the organisation keeps for its enquiries, quotes and invoices (REQ-620)."""

    reply_working_days = forms.IntegerField(
        label="Reply to Enquiries Within, Working Days",
        min_value=REPLY_DAYS[0],
        max_value=REPLY_DAYS[1],
    )
    quote_valid_days = forms.IntegerField(
        label="Quotes Valid For, Days", min_value=VALID_DAYS[0], max_value=VALID_DAYS[1]
    )
    payment_terms_days = forms.IntegerField(
        label="Payment Terms, Days", min_value=TERMS_DAYS[0], max_value=TERMS_DAYS[1]
    )
    value_added_tax_rate = RateField(label="Value Added Tax Rate, Percent")
    invoice_on_release = forms.BooleanField(
        label="Invoice Released Work When the Certificate Is Issued", required=False
    )


class EnquiryForm(Form):
    """Record a request for work."""

    customer = forms.ModelChoiceField(
        label="Customer",
        queryset=Customer.objects.none(),
        required=False,
        empty_label="Not Yet a Customer",
    )
    name = forms.CharField(label="From, If Not Yet a Customer", max_length=200, required=False)
    aircraft = forms.ModelChoiceField(
        label="Aircraft Registration",
        queryset=Aircraft.objects.none(),
        required=False,
        empty_label="Not in the Records",
    )
    registration = forms.CharField(
        label="Aircraft Registration, If Not in the Records", max_length=20, required=False
    )
    asked_for = forms.CharField(label="Asked For", max_length=200)
    detail = forms.CharField(label="Detail", max_length=200, required=False)
    received_on = forms.DateField(label="Received")
    source = forms.ChoiceField(label="Source", choices=Source.choices)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.all()  # type: ignore[attr-defined]
        self.fields["aircraft"].queryset = Aircraft.objects.all()  # type: ignore[attr-defined]


class ReplyForm(Form):
    """Record the day an enquiry was answered."""

    replied_on = forms.DateField(label="Replied")


class CloseEnquiryForm(Form):
    """Record what became of an enquiry."""

    outcome = forms.ChoiceField(label="Outcome", choices=Outcome.choices)
    closed_on = forms.DateField(label="Closed")
    reason = forms.CharField(label="Reason, If Declined", max_length=200, required=False)
    contract = forms.ModelChoiceField(
        label="Contract, If Signed",
        queryset=Contract.objects.none(),
        required=False,
        empty_label="None",
    )

    def __init__(self, *args: Any, aircraft: Aircraft | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        contracts = Contract.objects.all()
        if aircraft is not None:
            contracts = contracts.filter(aircraft=aircraft)
        self.fields["contract"].queryset = contracts  # type: ignore[attr-defined]
