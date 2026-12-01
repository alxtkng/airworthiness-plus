import uuid

import django.db.models.deletion
from django.db import migrations, models

from airworthiness_plus.history import sql


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("organisations", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="AuditItem",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("area", models.CharField(max_length=200, verbose_name="Area")),
                (
                    "audit_type",
                    models.CharField(
                        choices=[("Planned", "Planned"), ("Unannounced", "Unannounced")],
                        default="Planned",
                        max_length=20,
                        verbose_name="Audit Type",
                    ),
                ),
                ("planned_on", models.DateField(verbose_name="Planned")),
                ("auditor", models.CharField(max_length=200, verbose_name="Auditor")),
                ("completed_on", models.DateField(blank=True, null=True, verbose_name="Completed")),
                ("next_due_on", models.DateField(blank=True, null=True, verbose_name="Next Due")),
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
                "ordering": ["planned_on", "area", "id"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(("area", ""), _negated=True),
                            models.Q(("auditor", ""), _negated=True),
                        ),
                        name="audit_item_has_an_area_and_an_auditor",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("completed_on__isnull", True), ("next_due_on__isnull", True)
                        )
                        | models.Q(
                            ("completed_on__isnull", False),
                            ("next_due_on__gte", models.F("completed_on")),
                        ),
                        name="audit_item_next_due_not_before_completed",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Finding",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("reference", models.CharField(max_length=40, verbose_name="Reference")),
                ("title", models.CharField(max_length=200, verbose_name="Finding")),
                ("source", models.CharField(blank=True, max_length=200, verbose_name="From")),
                (
                    "level",
                    models.CharField(
                        choices=[("Level 1", "Level 1"), ("Level 2", "Level 2")],
                        max_length=20,
                        verbose_name="Level",
                    ),
                ),
                ("raised_on", models.DateField(verbose_name="Raised")),
                ("owner", models.CharField(max_length=200, verbose_name="Owner")),
                ("due_on", models.DateField(verbose_name="Corrective Action Due")),
                ("root_cause", models.TextField(blank=True, verbose_name="Root Cause")),
                ("immediate_action", models.TextField(blank=True, verbose_name="Immediate Action")),
                (
                    "corrective_action_plan",
                    models.TextField(blank=True, verbose_name="Corrective Action Plan"),
                ),
                (
                    "plan_accepted_on",
                    models.DateField(blank=True, null=True, verbose_name="Plan Accepted"),
                ),
                (
                    "action_submitted_on",
                    models.DateField(blank=True, null=True, verbose_name="Action Submitted"),
                ),
                ("verified_on", models.DateField(blank=True, null=True, verbose_name="Verified")),
                (
                    "verified_by",
                    models.CharField(blank=True, max_length=200, verbose_name="Verified By"),
                ),
                (
                    "verification_notes",
                    models.TextField(blank=True, verbose_name="Verification Notes"),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("Open", "Open"),
                            ("Awaiting Verification", "Awaiting Verification"),
                            ("Closed", "Closed"),
                        ],
                        default="Open",
                        max_length=30,
                        verbose_name="Status",
                    ),
                ),
                (
                    "audit_item",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="findings",
                        to="compliance.audititem",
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
                "ordering": ["-raised_on", "reference", "id"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("organisation", "reference"),
                        name="finding_reference_unique_per_organisation",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(("reference", ""), _negated=True),
                            models.Q(("title", ""), _negated=True),
                            models.Q(("owner", ""), _negated=True),
                            ("due_on__gte", models.F("raised_on")),
                        ),
                        name="finding_has_reference_title_owner_and_valid_due_date",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status", "Closed"), _negated=True)
                        | (
                            models.Q(("verified_on__isnull", False))
                            & models.Q(("verified_by", ""), _negated=True)
                        ),
                        name="closed_finding_has_verification",
                    ),
                ],
            },
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "compliance_audititem",
            )
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "compliance_finding",
                parents=(("audit_item_id", "compliance_audititem"),),
            )
        ),
    ]
