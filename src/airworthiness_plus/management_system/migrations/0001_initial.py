"""Hazards, actions and compliance monitoring (REQ-511 to REQ-532)."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from airworthiness_plus.history import sql


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("organisations", "0012_approval_periods"),
        ("people", "0009_maintenance_authorisation_withdrawal"),
        ("history", "0005_certification_evidence_in_exports"),
    ]

    operations = [
        migrations.CreateModel(
            name="AuditCycle",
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
                ("starts_on", models.DateField(verbose_name="First Day")),
                ("ends_on", models.DateField(verbose_name="Last Day")),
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
                "ordering": ["-starts_on"],
            },
        ),
        migrations.CreateModel(
            name="Audit",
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
                ("area", models.CharField(max_length=200, verbose_name="Area")),
                ("planned_on", models.DateField(verbose_name="Planned")),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("Planned", "Planned"),
                            ("Unannounced", "Unannounced"),
                        ],
                        max_length=20,
                        verbose_name="Audit Type",
                    ),
                ),
                (
                    "completed_on",
                    models.DateField(blank=True, null=True, verbose_name="Completed"),
                ),
                (
                    "report",
                    models.TextField(blank=True, verbose_name="What Was Checked"),
                ),
                (
                    "auditor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Auditor",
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
                    "responsible",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Responsible for the Area",
                    ),
                ),
                (
                    "cycle",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="audits",
                        to="management_system.auditcycle",
                    ),
                ),
            ],
            options={
                "ordering": ["planned_on", "area"],
            },
        ),
        migrations.CreateModel(
            name="Finding",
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
                    "reference",
                    models.CharField(max_length=20, verbose_name="Reference"),
                ),
                ("title", models.CharField(max_length=300, verbose_name="Finding")),
                (
                    "level",
                    models.CharField(
                        choices=[("Level 1", "Level 1"), ("Level 2", "Level 2")],
                        max_length=10,
                        verbose_name="Level",
                    ),
                ),
                ("raised_on", models.DateField(verbose_name="Raised")),
                ("due_on", models.DateField(verbose_name="Corrective Action Due")),
                ("root_cause", models.TextField(blank=True, verbose_name="Root Cause")),
                ("correction", models.TextField(blank=True, verbose_name="Correction")),
                (
                    "corrective_action_plan",
                    models.TextField(blank=True, verbose_name="Corrective Action Plan"),
                ),
                (
                    "plan_accepted_on",
                    models.DateField(blank=True, null=True, verbose_name="Plan Accepted"),
                ),
                (
                    "submitted_on",
                    models.DateField(blank=True, null=True, verbose_name="Corrective Action Done"),
                ),
                (
                    "verified_on",
                    models.DateField(blank=True, null=True, verbose_name="Verified"),
                ),
                (
                    "audit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="findings",
                        to="management_system.audit",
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
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Owner",
                    ),
                ),
                (
                    "verified_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Verified By",
                    ),
                ),
            ],
            options={
                "ordering": ["-raised_on", "-reference"],
                "abstract": False,
            },
        ),
        migrations.CreateModel(
            name="Hazard",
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
                    "reference",
                    models.CharField(max_length=20, verbose_name="Reference"),
                ),
                ("title", models.CharField(max_length=300, verbose_name="Hazard")),
                ("source", models.CharField(max_length=200, verbose_name="Source")),
                ("raised_on", models.DateField(verbose_name="Raised")),
                (
                    "existing_controls",
                    models.TextField(verbose_name="Controls in Place"),
                ),
                (
                    "severity_now",
                    models.PositiveSmallIntegerField(verbose_name="Severity Now"),
                ),
                (
                    "likelihood_now",
                    models.PositiveSmallIntegerField(verbose_name="Likelihood Now"),
                ),
                (
                    "further_mitigation",
                    models.TextField(verbose_name="Further Mitigation"),
                ),
                (
                    "severity_after",
                    models.PositiveSmallIntegerField(verbose_name="Severity After Mitigation"),
                ),
                (
                    "likelihood_after",
                    models.PositiveSmallIntegerField(verbose_name="Likelihood After Mitigation"),
                ),
                ("due_on", models.DateField(verbose_name="Mitigation Due")),
                (
                    "second_assessed_on",
                    models.DateField(blank=True, null=True, verbose_name="Second Assessment Made"),
                ),
                (
                    "endorsed_on",
                    models.DateField(blank=True, null=True, verbose_name="Endorsed"),
                ),
                ("last_review_on", models.DateField(verbose_name="Last Review")),
                ("next_review_on", models.DateField(verbose_name="Next Review")),
                (
                    "mitigated_on",
                    models.DateField(blank=True, null=True, verbose_name="Mitigation in Place"),
                ),
                (
                    "assessed_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Assessed By",
                    ),
                ),
                (
                    "endorsed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Endorsed By",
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
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Owner",
                    ),
                ),
                (
                    "second_assessor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Second Assessment",
                    ),
                ),
            ],
            options={
                "ordering": ["-raised_on", "-reference"],
            },
        ),
        migrations.CreateModel(
            name="Action",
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
                ("text", models.CharField(max_length=300, verbose_name="Action")),
                ("due_on", models.DateField(verbose_name="Due")),
                (
                    "done_on",
                    models.DateField(blank=True, null=True, verbose_name="Done"),
                ),
                (
                    "done_note",
                    models.TextField(blank=True, verbose_name="What Was Done"),
                ),
                (
                    "verified_on",
                    models.DateField(blank=True, null=True, verbose_name="Verified"),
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
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Owner",
                    ),
                ),
                (
                    "verified_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="people.person",
                        verbose_name="Verified By",
                    ),
                ),
                (
                    "finding",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="actions",
                        to="management_system.finding",
                    ),
                ),
                (
                    "hazard",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="actions",
                        to="management_system.hazard",
                    ),
                ),
            ],
            options={
                "ordering": ["due_on", "text"],
            },
        ),
        migrations.AddConstraint(
            model_name="auditcycle",
            constraint=models.CheckConstraint(
                condition=models.Q(("ends_on__gt", models.F("starts_on"))),
                name="audit_cycle_ends_after_it_starts",
            ),
        ),
        migrations.AddConstraint(
            model_name="audit",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("auditor", models.F("responsible")), _negated=True),
                    models.Q(("area", ""), _negated=True),
                    ("kind__in", ["Planned", "Unannounced"]),
                ),
                name="audit_auditor_is_independent_of_the_area",
            ),
        ),
        migrations.AddConstraint(
            model_name="finding",
            constraint=models.UniqueConstraint(
                fields=("organisation", "reference"), name="finding_reference_once"
            ),
        ),
        migrations.AddConstraint(
            model_name="finding",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("level__in", ["Level 1", "Level 2"]),
                    models.Q(("reference", ""), _negated=True),
                    models.Q(("title", ""), _negated=True),
                    ("due_on__gt", models.F("raised_on")),
                ),
                name="finding_level_reference_and_due_after_raised",
            ),
        ),
        migrations.AddConstraint(
            model_name="finding",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("verified_by__isnull", True), ("verified_on__isnull", True)),
                    models.Q(
                        ("verified_by__isnull", False),
                        ("verified_on__isnull", False),
                        models.Q(("verified_by", models.F("owner")), _negated=True),
                        ("verified_on__gte", models.F("raised_on")),
                    ),
                    _connector="OR",
                ),
                name="finding_verified_by_another_with_a_day",
            ),
        ),
        migrations.AddConstraint(
            model_name="finding",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("plan_accepted_on__isnull", True),
                    models.Q(("corrective_action_plan", ""), _negated=True),
                    _connector="OR",
                ),
                name="finding_plan_accepted_has_a_plan",
            ),
        ),
        migrations.AddConstraint(
            model_name="hazard",
            constraint=models.UniqueConstraint(
                fields=("organisation", "reference"), name="hazard_reference_once"
            ),
        ),
        migrations.AddConstraint(
            model_name="hazard",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("likelihood_now__gte", 1),
                    ("likelihood_now__lte", 5),
                    ("severity_now__gte", 1),
                    ("severity_now__lte", 5),
                    ("likelihood_after__gte", 1),
                    ("likelihood_after__lte", 5),
                    ("severity_after__gte", 1),
                    ("severity_after__lte", 5),
                    models.Q(("reference", ""), _negated=True),
                    models.Q(("title", ""), _negated=True),
                ),
                name="hazard_risk_is_on_the_scales_of_cap_795",
            ),
        ),
        migrations.AddConstraint(
            model_name="hazard",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("second_assessed_on__isnull", True),
                        ("second_assessor__isnull", True),
                    ),
                    models.Q(
                        ("second_assessed_on__isnull", False),
                        ("second_assessor__isnull", False),
                        models.Q(("second_assessor", models.F("assessed_by")), _negated=True),
                    ),
                    _connector="OR",
                ),
                name="hazard_second_assessment_is_by_another",
            ),
        ),
        migrations.AddConstraint(
            model_name="hazard",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("endorsed_by__isnull", True), ("endorsed_on__isnull", True)),
                    models.Q(("endorsed_by__isnull", False), ("endorsed_on__isnull", False)),
                    _connector="OR",
                ),
                name="hazard_endorsement_has_its_day",
            ),
        ),
        migrations.AddConstraint(
            model_name="hazard",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("next_review_on__gt", models.F("last_review_on")),
                    ("last_review_on__gte", models.F("raised_on")),
                ),
                name="hazard_reviews_follow_one_another",
            ),
        ),
        migrations.AddConstraint(
            model_name="action",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("hazard__isnull", False),
                        ("finding__isnull", False),
                        _connector="OR",
                    ),
                    models.Q(("text", ""), _negated=True),
                ),
                name="action_comes_from_a_hazard_or_a_finding",
            ),
        ),
        migrations.AddConstraint(
            model_name="action",
            constraint=models.CheckConstraint(
                condition=models.Q(("done_on__isnull", False), ("done_note", ""), _connector="OR"),
                name="action_note_is_of_a_done_action",
            ),
        ),
        migrations.AddConstraint(
            model_name="action",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("verified_by__isnull", True), ("verified_on__isnull", True)),
                    models.Q(
                        ("done_on__isnull", False),
                        ("verified_by__isnull", False),
                        ("verified_on__isnull", False),
                        models.Q(("verified_by", models.F("owner")), _negated=True),
                        ("verified_on__gte", models.F("done_on")),
                    ),
                    _connector="OR",
                ),
                name="action_verified_after_done_by_another",
            ),
        ),
        migrations.RunSQL(*sql.protect_record_table("management_system_auditcycle")),
        migrations.RunSQL(
            *sql.protect_record_table(
                "management_system_audit",
                parents=(
                    ("cycle_id", "management_system_auditcycle"),
                    ("auditor_id", "people_person"),
                    ("responsible_id", "people_person"),
                ),
            )
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "management_system_finding",
                parents=(
                    ("audit_id", "management_system_audit"),
                    ("owner_id", "people_person"),
                    ("verified_by_id", "people_person"),
                ),
            )
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "management_system_hazard",
                parents=(
                    ("owner_id", "people_person"),
                    ("assessed_by_id", "people_person"),
                    ("second_assessor_id", "people_person"),
                    ("endorsed_by_id", "people_person"),
                ),
            )
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "management_system_action",
                parents=(
                    ("hazard_id", "management_system_hazard"),
                    ("finding_id", "management_system_finding"),
                    ("owner_id", "people_person"),
                    ("verified_by_id", "people_person"),
                ),
            )
        ),
    ]
