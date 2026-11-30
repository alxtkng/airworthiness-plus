"""The privileges of a Part-CAMO and a Part-145, and the scope of work (REQ-682 to REQ-684)."""

import uuid

import django.contrib.postgres.fields
import django.db.models.deletion
from django.db import migrations, models

from airworthiness_plus.history import sql
from airworthiness_plus.organisations import sql as own_sql


class Migration(migrations.Migration):
    dependencies = [
        ("organisations", "0012_approval_periods"),
    ]

    operations = [
        migrations.CreateModel(
            name="ScopeLine",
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
                    "scope_class",
                    models.CharField(
                        choices=[
                            ("Aircraft", "Aircraft"),
                            ("Engines", "Engines"),
                            ("Components", "Components"),
                            ("Non-Destructive Testing", "Non-Destructive Testing"),
                        ],
                        max_length=30,
                        verbose_name="Class",
                    ),
                ),
                ("rating", models.CharField(max_length=200, verbose_name="Rating")),
                (
                    "limitation",
                    models.CharField(blank=True, max_length=300, verbose_name="Limitation"),
                ),
                (
                    "maintenance",
                    models.BooleanField(blank=True, null=True, verbose_name="Maintenance"),
                ),
                (
                    "management",
                    models.BooleanField(blank=True, null=True, verbose_name="Management"),
                ),
                (
                    "review",
                    models.BooleanField(blank=True, null=True, verbose_name="Review"),
                ),
                (
                    "in_scope_from",
                    models.DateField(blank=True, null=True, verbose_name="In Scope From"),
                ),
                (
                    "removed_on",
                    models.DateField(blank=True, null=True, verbose_name="Removed From Scope"),
                ),
            ],
            options={
                "ordering": ["id"],
            },
        ),
        migrations.AddField(
            model_name="approval",
            name="privileges",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(
                    choices=[
                        (
                            "Limited Continuing Airworthiness Tasks With Subcontracted Organisations",
                            "Limited Continuing Airworthiness Tasks With Subcontracted Organisations",
                        ),
                        ("Airworthiness Review", "Airworthiness Review"),
                        ("Permit to Fly", "Permit to Fly"),
                    ],
                    max_length=80,
                ),
                blank=True,
                db_default=models.Value(
                    [],
                    output_field=django.contrib.postgres.fields.ArrayField(
                        base_field=models.CharField(max_length=80), size=None
                    ),
                ),
                default=list,
                size=None,
            ),
        ),
        migrations.AddConstraint(
            model_name="approval",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("approval", "Part-CAO"), ("privileges", [])),
                    models.Q(
                        ("approval", "Part-CAMO"),
                        (
                            "privileges__contained_by",
                            [
                                "Limited Continuing Airworthiness Tasks With Subcontracted Organisations",
                                "Airworthiness Review",
                                "Permit to Fly",
                            ],
                        ),
                    ),
                    models.Q(
                        ("approval", "Part-145"),
                        ("privileges__contained_by", ["Airworthiness Review"]),
                    ),
                    _connector="OR",
                ),
                name="approval_privileges_are_those_of_the_approval",
            ),
        ),
        migrations.AddConstraint(
            model_name="approval",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("privileges__contains", ["Permit to Fly"]), _negated=True),
                    ("privileges__contains", ["Airworthiness Review"]),
                    _connector="OR",
                ),
                name="approval_permit_to_fly_needs_review",
            ),
        ),
        migrations.AddField(
            model_name="scopeline",
            name="approval",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="scope_lines",
                to="organisations.approval",
            ),
        ),
        migrations.AddField(
            model_name="scopeline",
            name="organisation",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="organisations.organisation",
            ),
        ),
        migrations.AddConstraint(
            model_name="scopeline",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "scope_class__in",
                        [
                            "Aircraft",
                            "Engines",
                            "Components",
                            "Non-Destructive Testing",
                        ],
                    ),
                    models.Q(("rating", ""), _negated=True),
                ),
                name="scope_line_has_its_class_and_rating",
            ),
        ),
        migrations.AddConstraint(
            model_name="scopeline",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("scope_class", "Aircraft"),
                    models.Q(("management__isnull", True), ("review__isnull", True)),
                    _connector="OR",
                ),
                name="scope_line_management_and_review_are_of_aircraft",
            ),
        ),
        migrations.AddConstraint(
            model_name="scopeline",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("removed_on__isnull", True),
                    ("in_scope_from__isnull", True),
                    ("removed_on__gte", models.F("in_scope_from")),
                    _connector="OR",
                ),
                name="scope_line_removed_on_or_after_it_came_in",
            ),
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "organisations_scopeline", parents=(("approval_id", "organisations_approval"),)
            )
        ),
        migrations.RunSQL(own_sql.CREATE_SCOPE_LINE_RULES, own_sql.DROP_SCOPE_LINE_RULES),
    ]
