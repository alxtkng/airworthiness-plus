"""Forms for the commercial records. Labels follow design-system/Writing.md."""

from typing import Any
from uuid import uuid4

from django import forms

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial.models import (
    REPLY_DAYS,
    TERMS_DAYS,
    VALID_DAYS,
    Enquiry,
    InvoiceKind,
    Method,
    Outcome,
    Source,
)
from airworthiness_plus.commercial.quotes import MOST_LINES, Line
from airworthiness_plus.contracts.models import Contract, WorkOrder
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.interface.formatting import long_date
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.releases.models import Release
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
        field = self.fields["contract"]
        field.queryset = contracts  # type: ignore[attr-defined]
        field.label_from_instance = lambda contract: (  # type: ignore[attr-defined]
            f"{contract.registration}, Signed {long_date(contract.signed_on)}"
        )


def _priced_lines(form: Form, cleaned: dict[str, Any], document: str) -> dict[str, Any]:
    lines = []
    for number in range(1, MOST_LINES + 1):
        description = (cleaned.get(f"line_{number}_description") or "").strip()
        amount = cleaned.get(f"line_{number}_amount")
        basis = cleaned.get(f"line_{number}_basis") or ""
        quantity = cleaned.get(f"line_{number}_quantity") or ""
        if not description:
            if amount is not None or basis.strip() or quantity.strip():
                form.add_error(f"line_{number}_description", "Say What This Line Is")
            continue
        if amount is None:
            form.add_error(f"line_{number}_amount", "Give the Amount of This Line")
            continue
        lines.append(Line(description, amount, basis, quantity))
    if not lines and not form.errors:
        form.add_error("line_1_description", f"{document} Has at Least One Line")
    cleaned["lines"] = lines
    return cleaned


class QuoteForm(Form):
    """Write a priced quote for work on an aircraft of the records (REQ-627).

    Up to 6 lines, each with what it is, its basis, its quantity and its
    amount in pounds. A line left with no description is not a line.
    """

    aircraft = forms.ModelChoiceField(
        label="Aircraft Registration", queryset=Aircraft.objects.none()
    )
    enquiry = forms.ModelChoiceField(
        label="Enquiry", queryset=Enquiry.objects.none(), required=False, empty_label="None"
    )
    work = forms.CharField(label="Work", max_length=200)
    sent_on = forms.DateField(label="Sent")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["aircraft"].queryset = Aircraft.objects.all()  # type: ignore[attr-defined]
        self.fields["enquiry"].queryset = Enquiry.objects.filter(  # type: ignore[attr-defined]
            closed_on__isnull=True
        )

    def clean(self) -> dict[str, Any]:
        return _priced_lines(self, super().clean() or {}, "A Quote")

    def values(self) -> dict[str, Any]:
        """Return what the service takes: the quote and its lines."""
        return {
            key: self.cleaned_data[key]
            for key in ("aircraft", "enquiry", "work", "sent_on", "lines")
        }


for _number in range(1, MOST_LINES + 1):
    QuoteForm.base_fields[f"line_{_number}_description"] = forms.CharField(
        label=f"Line {_number}", max_length=200, required=False
    )
    QuoteForm.base_fields[f"line_{_number}_basis"] = forms.CharField(
        label=f"Line {_number}, Basis", max_length=200, required=False
    )
    QuoteForm.base_fields[f"line_{_number}_quantity"] = forms.CharField(
        label=f"Line {_number}, Quantity", max_length=40, required=False
    )
    QuoteForm.base_fields[f"line_{_number}_amount"] = AmountField(
        label=f"Line {_number}, Amount in Pounds", required=False
    )


class AcceptQuoteForm(Form):
    """Record that the customer accepted a quote (REQ-629)."""

    accepted_on = forms.DateField(label="Accepted")
    work_order = forms.ModelChoiceField(
        label="Work Order Already Recorded",
        queryset=WorkOrder.objects.none(),
        required=False,
        empty_label="None, Make the Work Order From the Quote",
    )

    def __init__(self, *args: Any, aircraft: Aircraft | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        orders = WorkOrder.objects.filter(closed_on__isnull=True, quote__isnull=True)
        if aircraft is not None:
            orders = orders.filter(aircraft=aircraft)
        field = self.fields["work_order"]
        field.queryset = orders  # type: ignore[attr-defined]
        field.label_from_instance = lambda order: (  # type: ignore[attr-defined]
            f"{order.work}, Agreed {long_date(order.agreed_on)}"
        )


class DeclineQuoteForm(Form):
    """Record that the customer declined a quote (REQ-628)."""

    declined_on = forms.DateField(label="Declined")


class InvoiceForm(Form):
    submission = forms.UUIDField(
        label="Submission Reference", widget=forms.HiddenInput, initial=uuid4
    )
    kind = forms.ChoiceField(label="For", choices=InvoiceKind.choices)
    release = forms.ModelChoiceField(
        label="Certificate for Released Work", queryset=Release.objects.all(), required=False
    )
    contract = forms.ModelChoiceField(
        label="Contract for a Fee", queryset=Contract.objects.all(), required=False
    )
    customer = forms.ModelChoiceField(
        label="Customer for Other Work", queryset=Customer.objects.all(), required=False
    )
    other_aircraft = forms.ModelChoiceField(
        label="Aircraft for Other Work", queryset=Aircraft.objects.all(), required=False
    )
    work = forms.CharField(label="Work", max_length=200)
    raised_on = forms.DateField(label="Raised")

    def clean(self) -> dict[str, Any]:
        return _priced_lines(self, super().clean() or {}, "An Invoice")

    def values(self) -> dict[str, Any]:
        return {
            key: self.cleaned_data[key]
            for key in (
                "submission",
                "kind",
                "release",
                "contract",
                "customer",
                "other_aircraft",
                "work",
                "raised_on",
                "lines",
            )
        }


InvoiceForm.base_fields.update(
    {key: field for key, field in QuoteForm.base_fields.items() if key.startswith("line_")}
)


class ReceiptForm(Form):
    submission = forms.UUIDField(
        label="Submission Reference", widget=forms.HiddenInput, initial=uuid4
    )
    received_on = forms.DateField(label="Received")
    amount = AmountField(label="Amount in Pounds")
    method = forms.ChoiceField(label="Payment Method", choices=Method.choices)
    reference = forms.CharField(label="Payment Reference", max_length=100, required=False)


class CorrectionForm(Form):
    on = forms.DateField(label="Date")
    reason = forms.CharField(label="Reason", max_length=200)


class OutgoingForm(Form):
    submission = forms.UUIDField(
        label="Submission Reference", widget=forms.HiddenInput, initial=uuid4
    )
    aircraft = forms.ModelChoiceField(
        label="Aircraft Registration", queryset=Aircraft.objects.all(), required=False
    )
    subject = forms.CharField(label="Subject", max_length=160)
    message = forms.CharField(label="Message", max_length=2000, widget=forms.Textarea)


class SentForm(Form):
    sent_on = forms.DateField(label="Sent")
    reference = forms.CharField(label="Correspondence Reference", max_length=160)
