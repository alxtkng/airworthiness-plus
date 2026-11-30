"""Quotes and their lines (REQ-627 to REQ-631)."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from airworthiness_plus.commercial import sql as own_sql
from airworthiness_plus.history import sql


class Migration(migrations.Migration):
    dependencies = [
        ("aircraft", "0003_owned_by_a_customer"),
        ("commercial", "0001_enquiries"),
        ("contracts", "0002_management_approval"),
        ("customers", "0001_initial"),
        ("organisations", "0012_approval_periods"),
    ]

    operations = [
        migrations.CreateModel(
            name="Quote",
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
                ("customer_name", models.CharField(blank=True, max_length=200)),
                ("registration", models.CharField(blank=True, max_length=10)),
                ("work", models.CharField(max_length=200, verbose_name="Work")),
                ("sent_on", models.DateField(verbose_name="Sent")),
                ("valid_to", models.DateField(verbose_name="Valid To")),
                (
                    "accepted_on",
                    models.DateField(blank=True, null=True, verbose_name="Accepted"),
                ),
                (
                    "declined_on",
                    models.DateField(blank=True, null=True, verbose_name="Declined"),
                ),
                (
                    "aircraft",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="quotes",
                        to="aircraft.aircraft",
                    ),
                ),
                (
                    "customer",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="quotes",
                        to="customers.customer",
                    ),
                ),
                (
                    "enquiry",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="quotes",
                        to="commercial.enquiry",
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
                (
                    "work_order",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="quote",
                        to="contracts.workorder",
                    ),
                ),
            ],
            options={
                "ordering": ["-year", "-number"],
            },
        ),
        migrations.CreateModel(
            name="QuoteLine",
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
                ("position", models.PositiveSmallIntegerField()),
                ("description", models.CharField(max_length=200, verbose_name="Line")),
                (
                    "basis",
                    models.CharField(blank=True, max_length=200, verbose_name="Basis"),
                ),
                (
                    "quantity",
                    models.CharField(blank=True, max_length=40, verbose_name="Quantity"),
                ),
                ("amount", models.BigIntegerField(verbose_name="Amount")),
                (
                    "organisation",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="organisations.organisation",
                    ),
                ),
                (
                    "quote",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="lines",
                        to="commercial.quote",
                    ),
                ),
            ],
            options={
                "ordering": ["position"],
            },
        ),
        migrations.AddConstraint(
            model_name="quote",
            constraint=models.UniqueConstraint(
                fields=("organisation", "year", "number"),
                name="quote_number_once_a_year",
            ),
        ),
        migrations.AddConstraint(
            model_name="quote",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("work", ""), _negated=True),
                    ("number__gte", 1),
                    ("number__lte", 999999),
                    ("valid_to__gte", models.F("sent_on")),
                ),
                name="quote_says_its_work_and_validity",
            ),
        ),
        migrations.AddConstraint(
            model_name="quote",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("accepted_on__isnull", True), ("work_order__isnull", True)),
                    models.Q(
                        ("accepted_on__gte", models.F("sent_on")),
                        ("accepted_on__isnull", False),
                        ("accepted_on__lte", models.F("valid_to")),
                        ("work_order__isnull", False),
                    ),
                    _connector="OR",
                ),
                name="quote_accepted_within_its_validity_with_its_order",
            ),
        ),
        migrations.AddConstraint(
            model_name="quote",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("declined_on__isnull", True),
                    models.Q(
                        ("accepted_on__isnull", True),
                        ("declined_on__gte", models.F("sent_on")),
                    ),
                    _connector="OR",
                ),
                name="quote_declined_once_and_not_accepted",
            ),
        ),
        migrations.AddConstraint(
            model_name="quoteline",
            constraint=models.UniqueConstraint(
                fields=("quote", "position"), name="quote_line_once"
            ),
        ),
        migrations.AddConstraint(
            model_name="quoteline",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("description", ""), _negated=True),
                    ("position__gte", 1),
                    ("amount__gte", 0),
                    ("amount__lte", 1000000000),
                ),
                name="quote_line_says_what_and_how_much",
            ),
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "commercial_quote",
                parents=(
                    ("enquiry_id", "commercial_enquiry"),
                    ("aircraft_id", "aircraft_aircraft"),
                    ("customer_id", "customers_customer"),
                    ("work_order_id", "contracts_workorder"),
                ),
            )
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "commercial_quoteline", parents=(("quote_id", "commercial_quote"),)
            )
        ),
        migrations.RunSQL(own_sql.CREATE_QUOTE_RULES, own_sql.DROP_QUOTE_RULES),
    ]
