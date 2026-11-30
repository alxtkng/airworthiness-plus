"""Enquiries and the commercial settings (REQ-620 to REQ-626).

None of this is required by the regulation. Each number the boards give
with no reference is a setting the organisation keeps, with the canvas value
as its default (prompts/canvas-build.md, decision 6), and is shown as the
organisation's.
"""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.contracts.models import Contract
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation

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
