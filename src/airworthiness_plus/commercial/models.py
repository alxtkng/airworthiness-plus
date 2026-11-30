"""Enquiries, quotes, invoices, payments and the commercial settings (REQ-620 to REQ-636).

None of this is required by the regulation. Each number the boards give
with no reference is a setting the organisation keeps, with the canvas value
as its default (prompts/canvas-build.md, decision 6), and is shown as the
organisation's.
"""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.contracts.models import Contract, WorkOrder
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.releases.models import Release
from airworthiness_rules.money import MOST_PENCE

# The bounds of each setting. Ours, held by the form, the service and the database.
REPLY_DAYS = (1, 20)
VALID_DAYS = (1, 365)
TERMS_DAYS = (0, 365)
RATE = (0, 10_000)


class Settings(Record):
    """What the organisation has set for its enquiries, quotes and invoices (REQ-620)."""

    organisation = models.OneToOneField(Organisation, on_delete=models.PROTECT, related_name="+")
    reply_working_days = models.PositiveSmallIntegerField(
        "Reply to Enquiries Within, Working Days", default=2
    )
    quote_valid_days = models.PositiveSmallIntegerField("Quotes Valid For, Days", default=30)
    payment_terms_days = models.PositiveSmallIntegerField("Payment Terms, Days", default=30)
    # In hundredths of a percent: 2,000 is 20%.
    value_added_tax_rate = models.PositiveIntegerField("Value Added Tax Rate", default=2_000)
    invoice_on_release = models.BooleanField(
        "Invoice Released Work When the Certificate Is Issued", default=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    reply_working_days__gte=REPLY_DAYS[0], reply_working_days__lte=REPLY_DAYS[1]
                )
                & Q(quote_valid_days__gte=VALID_DAYS[0], quote_valid_days__lte=VALID_DAYS[1])
                & Q(payment_terms_days__gte=TERMS_DAYS[0], payment_terms_days__lte=TERMS_DAYS[1])
                & Q(value_added_tax_rate__gte=RATE[0], value_added_tax_rate__lte=RATE[1]),
                name="commercial_settings_within_their_bounds",
            ),
        ]


class Source(models.TextChoices):
    """How an enquiry reached the organisation (Enquiries board)."""

    EXISTING_CUSTOMER = "Existing Customer", "Existing Customer"
    MARKETPLACE = "Marketplace", "Marketplace"
    REFERRAL = "Referral", "Referral"
    OTHER = "Other", "Other"


class Outcome(models.TextChoices):
    """What became of an enquiry (Enquiries board, Closed)."""

    ACCEPTED = "Accepted", "Accepted"
    CONTRACT_SIGNED = "Contract Signed", "Contract Signed"
    DECLINED = "Declined", "Declined"
    WITHDRAWN = "Withdrawn", "Withdrawn"


class Enquiry(Record):
    """A request for work, with the day a reply is due and what became of it (REQ-622).

    From a customer of the organisation, or from someone who is not yet one,
    by name. The reference is E-, the year it was received and its number in
    that year (Writing.md, Reference prefixes). The day a reply is due is
    worked out when it is recorded and kept, so that a later change of the
    setting does not move it. What it says is never altered; the reply and
    the outcome are each recorded once.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    year = models.PositiveSmallIntegerField()
    number = models.PositiveIntegerField()
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, null=True, blank=True, related_name="enquiries"
    )
    name = models.CharField("From", max_length=200)
    aircraft = models.ForeignKey(
        Aircraft, on_delete=models.PROTECT, null=True, blank=True, related_name="enquiries"
    )
    registration = models.CharField("Aircraft Registration", max_length=20, blank=True)
    asked_for = models.CharField("Asked For", max_length=200)
    detail = models.CharField("Detail", max_length=200, blank=True)
    received_on = models.DateField("Received")
    source = models.CharField("Source", max_length=20, choices=Source.choices)
    reply_by = models.DateField("Reply By")

    replied_on = models.DateField("Replied", null=True, blank=True)
    closed_on = models.DateField("Closed", null=True, blank=True)
    outcome = models.CharField("Outcome", max_length=20, choices=Outcome.choices, blank=True)
    reason = models.CharField("Reason", max_length=200, blank=True)
    contract = models.ForeignKey(
        Contract, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-year", "-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "year", "number"], name="enquiry_number_once_a_year"
            ),
            models.CheckConstraint(
                condition=~Q(name="")
                & ~Q(asked_for="")
                & Q(source__in=Source.values)
                & Q(number__gte=1, number__lte=999_999)
                & Q(reply_by__gt=F("received_on"))
                & (Q(replied_on__isnull=True) | Q(replied_on__gte=F("received_on"))),
                name="enquiry_says_who_asked_what_and_when",
            ),
            models.CheckConstraint(
                condition=Q(closed_on__isnull=True, outcome="", reason="", contract__isnull=True)
                | (
                    Q(closed_on__isnull=False, closed_on__gte=F("received_on"))
                    & (
                        Q(outcome=Outcome.ACCEPTED, contract__isnull=True)
                        | Q(outcome=Outcome.WITHDRAWN, contract__isnull=True)
                        | (Q(outcome=Outcome.DECLINED, contract__isnull=True) & ~Q(reason=""))
                        | Q(outcome=Outcome.CONTRACT_SIGNED, contract__isnull=False)
                    )
                ),
                name="enquiry_closed_has_an_outcome",
            ),
        ]

    def __str__(self) -> str:
        return self.reference

    @property
    def reference(self) -> str:
        """Return the reference as the Enquiries board writes it: E-2026-036."""
        return f"E-{self.year}-{self.number:03d}"


class Quote(Record):
    """A priced quote for work on one aircraft of the records (REQ-627).

    The reference is Q-, the year it was sent and its number in that year.
    It is valid for the organisation's quote validity from the day it was
    sent, worked out when it is recorded and kept. The customer is the
    aircraft's owner, and their name and the registration are kept as they
    stood, written by the database. What it says and its lines are never
    altered. Accepting it makes the written work order agreed before work
    starts (CAO.A.055(b)); accepting and declining are each recorded once.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    year = models.PositiveSmallIntegerField()
    number = models.PositiveIntegerField()
    enquiry = models.ForeignKey(
        Enquiry, on_delete=models.PROTECT, null=True, blank=True, related_name="quotes"
    )
    aircraft = models.ForeignKey(Aircraft, on_delete=models.PROTECT, related_name="quotes")
    # As they stood when the quote was recorded, written by the database.
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, null=True, blank=True, related_name="quotes"
    )
    customer_name = models.CharField(max_length=200, blank=True)
    registration = models.CharField(max_length=10, blank=True)
    work = models.CharField("Work", max_length=200)
    sent_on = models.DateField("Sent")
    valid_to = models.DateField("Valid To")

    accepted_on = models.DateField("Accepted", null=True, blank=True)
    work_order = models.OneToOneField(
        WorkOrder, on_delete=models.PROTECT, null=True, blank=True, related_name="quote"
    )
    declined_on = models.DateField("Declined", null=True, blank=True)

    class Meta:
        ordering = ["-year", "-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "year", "number"], name="quote_number_once_a_year"
            ),
            models.CheckConstraint(
                condition=~Q(work="")
                & Q(number__gte=1, number__lte=999_999)
                & Q(valid_to__gte=F("sent_on")),
                name="quote_says_its_work_and_validity",
            ),
            models.CheckConstraint(
                condition=Q(accepted_on__isnull=True, work_order__isnull=True)
                | Q(
                    accepted_on__isnull=False,
                    work_order__isnull=False,
                    accepted_on__gte=F("sent_on"),
                    accepted_on__lte=F("valid_to"),
                ),
                name="quote_accepted_within_its_validity_with_its_order",
            ),
            models.CheckConstraint(
                condition=Q(declined_on__isnull=True)
                | Q(accepted_on__isnull=True, declined_on__gte=F("sent_on")),
                name="quote_declined_once_and_not_accepted",
            ),
        ]

    def __str__(self) -> str:
        return self.reference

    @property
    def reference(self) -> str:
        """Return the reference as the Quotes board writes it: Q-2026-023."""
        return f"Q-{self.year}-{self.number:03d}"


class QuoteLine(Record):
    """One priced line of a quote, its amount in whole pence (REQ-627, REQ-631)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    quote = models.ForeignKey(Quote, on_delete=models.PROTECT, related_name="lines")
    position = models.PositiveSmallIntegerField()
    description = models.CharField("Line", max_length=200)
    basis = models.CharField("Basis", max_length=200, blank=True)
    quantity = models.CharField("Quantity", max_length=40, blank=True)
    amount = models.BigIntegerField("Amount")

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["quote", "position"], name="quote_line_once"),
            models.CheckConstraint(
                condition=~Q(description="")
                & Q(position__gte=1)
                & Q(amount__gte=0, amount__lte=MOST_PENCE),
                name="quote_line_says_what_and_how_much",
            ),
        ]


class InvoiceKind(models.TextChoices):
    """What an invoice is for (Invoices board)."""

    RELEASED_WORK = "Released Work", "Released Work"
    CONTRACT_FEE = "Contract Fee", "Contract Fee"
    OTHER_WORK = "Other Work", "Other Work"


class Invoice(Record):
    """An invoice to a customer, recorded only (REQ-632; decision 7).

    The system takes no payment and connects to no payment service. The
    reference is INV-, the year raised and its number in that year in four
    figures. The Value Added Tax rate is the organisation's on the day it
    was raised, and kept. The customer's name and the registration are
    written by the database as they stood. What it says and its lines are
    never altered; it is made void once, with the reason, and its number is
    not given again.
    """

    submission = models.UUIDField(null=True, editable=False)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    year = models.PositiveSmallIntegerField()
    number = models.PositiveIntegerField()
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="invoices")
    customer_name = models.CharField(max_length=200, blank=True)
    aircraft = models.ForeignKey(
        Aircraft, on_delete=models.PROTECT, null=True, blank=True, related_name="invoices"
    )
    registration = models.CharField(max_length=10, blank=True)
    kind = models.CharField("For", max_length=20, choices=InvoiceKind.choices)
    work = models.CharField("Work", max_length=200)
    detail = models.CharField("Detail", max_length=200, blank=True)
    quote = models.ForeignKey(
        Quote, on_delete=models.PROTECT, null=True, blank=True, related_name="invoices"
    )
    contract = models.ForeignKey(
        Contract, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    raised_on = models.DateField("Raised")
    due_on = models.DateField("Due")
    value_added_tax_rate = models.PositiveIntegerField("Value Added Tax Rate")
    sealed = models.BooleanField(default=False)
    voided_on = models.DateField("Made Void", null=True, blank=True)
    void_reason = models.CharField("Reason", max_length=200, blank=True)

    class Meta:
        ordering = ["-year", "-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "submission"], name="invoice_one_submission"
            ),
            models.UniqueConstraint(
                fields=["organisation", "year", "number"], name="invoice_number_once_a_year"
            ),
            models.CheckConstraint(
                condition=~Q(work="")
                & Q(kind__in=InvoiceKind.values)
                & Q(number__gte=1, number__lte=9_999)
                & Q(due_on__gte=F("raised_on"))
                & Q(value_added_tax_rate__gte=RATE[0], value_added_tax_rate__lte=RATE[1])
                & (~Q(kind=InvoiceKind.CONTRACT_FEE) | Q(contract__isnull=False)),
                name="invoice_says_what_for_when_and_at_what_rate",
            ),
            models.CheckConstraint(
                condition=Q(voided_on__isnull=True, void_reason="")
                | (Q(voided_on__isnull=False, voided_on__gte=F("raised_on")) & ~Q(void_reason="")),
                name="invoice_made_void_has_a_reason",
            ),
        ]

    def __str__(self) -> str:
        return self.reference

    @property
    def reference(self) -> str:
        """Return the reference as the Invoices board writes it: INV-2026-0141."""
        return f"INV-{self.year}-{self.number:04d}"


class InvoiceLine(Record):
    """One line of an invoice, its amount in whole pence excluding tax (REQ-632)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="lines")
    position = models.PositiveSmallIntegerField()
    description = models.CharField("Line", max_length=200)
    basis = models.CharField("Basis", max_length=200, blank=True)
    quantity = models.CharField("Quantity", max_length=40, blank=True)
    amount = models.BigIntegerField("Amount")

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["invoice", "position"], name="invoice_line_once"),
            models.CheckConstraint(
                condition=~Q(description="")
                & Q(position__gte=1)
                & Q(amount__gte=0, amount__lte=MOST_PENCE),
                name="invoice_line_says_what_and_how_much",
            ),
        ]


class InvoicedRelease(Record):
    """That a certificate of release to service is invoiced by an invoice (REQ-633)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="releases")
    release = models.ForeignKey(Release, on_delete=models.PROTECT, related_name="invoiced")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["invoice", "release"], name="invoiced_release_once"),
        ]


class Method(models.TextChoices):
    """How a payment was made. Recorded only: the system takes no payment (decision 7)."""

    BANK_TRANSFER = "Bank Transfer", "Bank Transfer"
    CARD = "Card", "Card"
    CHEQUE = "Cheque", "Cheque"
    CASH = "Cash", "Cash"
    OTHER = "Other", "Other"


class Payment(Record):
    """A payment received against an invoice, recorded only (REQ-634; decision 7).

    Never more than what is owed. Never altered: one recorded in error is
    withdrawn once, with the reason, and no longer counts.
    """

    submission = models.UUIDField(null=True, editable=False)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    received_on = models.DateField("Received")
    amount = models.BigIntegerField("Amount")
    method = models.CharField("Method", max_length=20, choices=Method.choices)
    reference = models.CharField("Payment Reference", max_length=100, blank=True)
    withdrawn_on = models.DateField("Withdrawn", null=True, blank=True)
    withdrawal_reason = models.CharField("Reason", max_length=200, blank=True)

    class Meta:
        ordering = ["received_on", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["invoice", "submission"], name="payment_one_submission"
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0, amount__lte=MOST_PENCE) & Q(method__in=Method.values),
                name="payment_has_an_amount_and_a_method",
            ),
            models.CheckConstraint(
                condition=Q(withdrawn_on__isnull=True, withdrawal_reason="")
                | (
                    Q(withdrawn_on__isnull=False, withdrawn_on__gte=F("received_on"))
                    & ~Q(withdrawal_reason="")
                ),
                name="payment_withdrawn_has_a_reason",
            ),
        ]


class DirectoryEnquiry(Record):
    """An outgoing enquiry prepared for an organisation in the dated CAA directory."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    entity_key = models.UUIDField()
    recipient = models.CharField(max_length=250)
    source_date = models.CharField(max_length=50)
    aircraft = models.ForeignKey(Aircraft, on_delete=models.PROTECT, null=True, related_name="+")
    registration = models.CharField(max_length=10, blank=True)
    subject = models.CharField(max_length=160)
    message = models.CharField(max_length=2000)
    sent_on = models.DateField(null=True)
    reference = models.CharField(max_length=160, blank=True)
    submission = models.UUIDField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "submission"], name="outgoing_enquiry_once"
            ),
            models.CheckConstraint(
                condition=~Q(recipient="")
                & ~Q(subject="")
                & ~Q(message="")
                & (
                    Q(sent_on__isnull=True, reference="")
                    | (Q(sent_on__isnull=False) & ~Q(reference=""))
                ),
                name="outgoing_enquiry_has_recipient_and_correspondence",
            ),
        ]
