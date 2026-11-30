"""Enquiries and the commercial settings (REQ-620 to REQ-626)."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from airworthiness_plus.commercial import sql as own_sql
from airworthiness_plus.history import sql


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("aircraft", "0003_owned_by_a_customer"),
        ("contracts", "0002_management_approval"),
        ("customers", "0001_initial"),
        ("organisations", "0012_approval_periods"),
        ("history", "0005_certification_evidence_in_exports"),
    ]

    operations = [
        migrations.CreateModel(
            name="Enquiry",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("year", models.PositiveSmallIntegerField()),
                ("number", models.PositiveIntegerField()),
                ("name", models.CharField(max_length=200, verbose_name="From")),
                (
                    "registration",
                    models.CharField(
                        blank=True, max_length=20, verbose_name="Aircraft Registration"
                    ),
                ),
                (
                    "asked_for",
                    models.CharField(max_length=200, verbose_name="Asked For"),
                ),
                (
                    "detail",
                    models.CharField(blank=True, max_length=200, verbose_name="Detail"),
                ),
                ("received_on", models.DateField(verbose_name="Received")),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("Existing Customer", "Existing Customer"),
                            ("Marketplace", "Marketplace"),
                            ("Referral", "Referral"),
                            ("Other", "Other"),
                        ],
                        max_length=20,
                        verbose_name="Source",
                    ),
                ),
                ("reply_by", models.DateField(verbose_name="Reply By")),
                (
                    "replied_on",
                    models.DateField(blank=True, null=True, verbose_name="Replied"),
                ),
                (
                    "closed_on",
                    models.DateField(blank=True, null=True, verbose_name="Closed"),
                ),
                (
                    "outcome",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("Accepted", "Accepted"),
                            ("Contract Signed", "Contract Signed"),
                            ("Declined", "Declined"),
                            ("Withdrawn", "Withdrawn"),
                        ],
                        max_length=20,
                        verbose_name="Outcome",
                    ),
                ),
                (
                    "reason",
                    models.CharField(blank=True, max_length=200, verbose_name="Reason"),
                ),
                (
                    "aircraft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="enquiries",
                        to="aircraft.aircraft",
                    ),
                ),
                (
                    "contract",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="contracts.contract",
                    ),
                ),
                (
                    "customer",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="enquiries",
                        to="customers.customer",
                    ),
                ),
                (
                    "organisation",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="organisations.organisation",
                    ),
                ),
            ],
            options={
                "ordering": ["-year", "-number"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("organisation", "year", "number"),
                        name="enquiry_number_once_a_year",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(("name", ""), _negated=True),
                            models.Q(("asked_for", ""), _negated=True),
                            (
                                "source__in",
                                [
                                    "Existing Customer",
                                    "Marketplace",
                                    "Referral",
                                    "Other",
                                ],
                            ),
                            ("number__gte", 1),
                            ("number__lte", 999999),
                            ("reply_by__gt", models.F("received_on")),
                            models.Q(
                                ("replied_on__isnull", True),
                                ("replied_on__gte", models.F("received_on")),
                                _connector="OR",
                            ),
                        ),
                        name="enquiry_says_who_asked_what_and_when",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(
                                ("closed_on__isnull", True),
                                ("contract__isnull", True),
                                ("outcome", ""),
                                ("reason", ""),
                            ),
                            models.Q(
                                ("closed_on__gte", models.F("received_on")),
                                ("closed_on__isnull", False),
                                models.Q(
                                    models.Q(
                                        ("contract__isnull", True),
                                        ("outcome", "Accepted"),
                                    ),
                                    models.Q(
                                        ("contract__isnull", True),
                                        ("outcome", "Withdrawn"),
                                    ),
                                    models.Q(
                                        ("contract__isnull", True),
                                        ("outcome", "Declined"),
                                        models.Q(("reason", ""), _negated=True),
                                    ),
                                    models.Q(
                                        ("contract__isnull", False),
                                        ("outcome", "Contract Signed"),
                                    ),
                                    _connector="OR",
                                ),
                            ),
                            _connector="OR",
                        ),
                        name="enquiry_closed_has_an_outcome",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Settings",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "reply_working_days",
                    models.PositiveSmallIntegerField(
                        default=2,
                        verbose_name="Reply to Enquiries Within, Working Days",
                    ),
                ),
                (
                    "quote_valid_days",
                    models.PositiveSmallIntegerField(
                        default=30, verbose_name="Quotes Valid For, Days"
                    ),
                ),
                (
                    "payment_terms_days",
                    models.PositiveSmallIntegerField(
                        default=30, verbose_name="Payment Terms, Days"
                    ),
                ),
                (
                    "value_added_tax_rate",
                    models.PositiveIntegerField(default=2000, verbose_name="Value Added Tax Rate"),
                ),
                (
                    "invoice_on_release",
                    models.BooleanField(
                        default=True,
                        verbose_name="Invoice Released Work When the Certificate Is Issued",
                    ),
                ),
                (
                    "organisation",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="organisations.organisation",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("reply_working_days__gte", 1),
                            ("reply_working_days__lte", 20),
                            ("quote_valid_days__gte", 1),
                            ("quote_valid_days__lte", 365),
                            ("payment_terms_days__gte", 0),
                            ("payment_terms_days__lte", 365),
                            ("value_added_tax_rate__gte", 0),
                            ("value_added_tax_rate__lte", 10000),
                        ),
                        name="commercial_settings_within_their_bounds",
                    )
                ],
            },
        ),
        migrations.RunSQL(*sql.protect_record_table("commercial_settings")),
        migrations.RunSQL(
            *sql.protect_record_table(
                "commercial_enquiry",
                parents=(
                    ("customer_id", "customers_customer"),
                    ("aircraft_id", "aircraft_aircraft"),
                    ("contract_id", "contracts_contract"),
                ),
            )
        ),
        migrations.RunSQL(own_sql.CREATE_ENQUIRY_RULES, own_sql.DROP_ENQUIRY_RULES),
    ]
