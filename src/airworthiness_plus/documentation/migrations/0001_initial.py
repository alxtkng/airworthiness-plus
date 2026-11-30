"""Controlled documents and their revisions (REQ-540 to REQ-548)."""

import uuid

import django.contrib.postgres.fields
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from airworthiness_plus.documentation import sql as own_sql
from airworthiness_plus.history import sql


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("history", "0005_certification_evidence_in_exports"),
        ("organisations", "0012_approval_periods"),
        ("people", "0009_maintenance_authorisation_withdrawal"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ControlledDocument",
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
                ("title", models.CharField(max_length=200, verbose_name="Document")),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("Exposition", "Exposition"),
                            ("Safety Policy", "Safety Policy"),
                            ("Forms", "Forms"),
                            ("Training", "Training"),
                            ("Local Procedure", "Local Procedure"),
                            ("Manual", "Manual"),
                        ],
                        max_length=40,
                        verbose_name="Type",
                    ),
                ),
                ("next_review_on", models.DateField(verbose_name="Next Review")),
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
                    ),
                ),
            ],
            options={
                "ordering": ["title"],
            },
        ),
        migrations.CreateModel(
            name="DocumentRevision",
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
                ("label", models.CharField(max_length=60, verbose_name="Revision")),
                ("changes", models.TextField(verbose_name="Changes")),
                (
                    "chapters",
                    django.contrib.postgres.fields.ArrayField(
                        base_field=models.CharField(max_length=6),
                        blank=True,
                        default=list,
                        size=None,
                    ),
                ),
                (
                    "route",
                    models.CharField(
                        choices=[
                            ("Prior Approval", "Prior Approval"),
                            ("Own Procedure", "Own Procedure"),
                            ("Internal", "Internal"),
                        ],
                        max_length=20,
                        verbose_name="Route",
                    ),
                ),
                (
                    "stage",
                    models.CharField(
                        choices=[
                            ("Draft", "Draft"),
                            ("In Review", "In Review"),
                            ("Issued", "Issued"),
                            ("Withdrawn", "Withdrawn"),
                        ],
                        default="Draft",
                        max_length=20,
                        verbose_name="Status",
                    ),
                ),
                ("started_on", models.DateField(verbose_name="Started")),
                (
                    "authority_approved_on",
                    models.DateField(
                        blank=True,
                        null=True,
                        verbose_name="Approved by the Civil Aviation Authority",
                    ),
                ),
                (
                    "issued_on",
                    models.DateField(blank=True, null=True, verbose_name="Effective"),
                ),
                (
                    "withdrawn_on",
                    models.DateField(blank=True, null=True, verbose_name="Withdrawn"),
                ),
                (
                    "submitted_on",
                    models.DateField(
                        blank=True,
                        null=True,
                        verbose_name="Sent to the Civil Aviation Authority",
                    ),
                ),
                (
                    "document",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="revisions",
                        to="documentation.controlleddocument",
                    ),
                ),
                (
                    "issued_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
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
                "ordering": ["started_on", "label"],
            },
        ),
        migrations.AddConstraint(
            model_name="controlleddocument",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "kind__in",
                        [
                            "Exposition",
                            "Safety Policy",
                            "Forms",
                            "Training",
                            "Local Procedure",
                            "Manual",
                        ],
                    ),
                    models.Q(("title", ""), _negated=True),
                ),
                name="document_has_a_title_and_a_known_type",
            ),
        ),
        migrations.AddConstraint(
            model_name="controlleddocument",
            constraint=models.UniqueConstraint(
                fields=("organisation", "title"), name="document_title_used_once"
            ),
        ),
        migrations.AddConstraint(
            model_name="controlleddocument",
            constraint=models.UniqueConstraint(
                condition=models.Q(("kind", "Exposition")),
                fields=("organisation",),
                name="document_one_exposition",
            ),
        ),
        migrations.AddConstraint(
            model_name="documentrevision",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("route__in", ["Prior Approval", "Own Procedure", "Internal"]),
                    ("stage__in", ["Draft", "In Review", "Issued", "Withdrawn"]),
                    models.Q(("label", ""), _negated=True),
                    models.Q(("changes", ""), _negated=True),
                ),
                name="revision_has_a_label_changes_route_and_stage",
            ),
        ),
        migrations.AddConstraint(
            model_name="documentrevision",
            constraint=models.UniqueConstraint(
                fields=("document", "label"), name="document_revision_label_used_once"
            ),
        ),
        migrations.AddConstraint(
            model_name="documentrevision",
            constraint=models.UniqueConstraint(
                condition=models.Q(("stage__in", ("Draft", "In Review"))),
                fields=("document",),
                name="document_revision_one_open",
            ),
        ),
        migrations.AddConstraint(
            model_name="documentrevision",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("issued_on__isnull", False),
                        ("stage", "Issued"),
                        ("withdrawn_on__isnull", True),
                        ("issued_on__gte", models.F("started_on")),
                    ),
                    models.Q(
                        ("issued_on__isnull", True),
                        ("stage", "Withdrawn"),
                        ("withdrawn_on__isnull", False),
                    ),
                    models.Q(
                        ("issued_on__isnull", True),
                        ("stage__in", ("Draft", "In Review")),
                        ("withdrawn_on__isnull", True),
                    ),
                    _connector="OR",
                ),
                name="revision_stage_has_its_dates",
            ),
        ),
        migrations.AddConstraint(
            model_name="documentrevision",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("authority_approved_on__isnull", True),
                    models.Q(
                        ("authority_approved_on__gte", models.F("started_on")),
                        ("route", "Prior Approval"),
                    ),
                    _connector="OR",
                ),
                name="revision_approval_only_for_prior_approval",
            ),
        ),
        migrations.AddConstraint(
            model_name="documentrevision",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("route", "Prior Approval"), ("stage", "Issued"), _negated=True),
                    models.Q(
                        ("authority_approved_on__isnull", False),
                        ("issued_on__gte", models.F("authority_approved_on")),
                    ),
                    _connector="OR",
                ),
                name="revision_prior_approval_issued_after_approval",
            ),
        ),
        migrations.AddConstraint(
            model_name="documentrevision",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("submitted_on__isnull", True),
                    models.Q(
                        ("route", "Own Procedure"),
                        ("stage", "Issued"),
                        ("submitted_on__gte", models.F("started_on")),
                    ),
                    _connector="OR",
                ),
                name="revision_sent_only_under_own_procedure",
            ),
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "documentation_controlleddocument", parents=(("owner_id", "people_person"),)
            )
        ),
        migrations.RunSQL(
            *sql.protect_record_table(
                "documentation_documentrevision",
                parents=(
                    ("document_id", "documentation_controlleddocument"),
                    ("issued_by_id", "accounts_user"),
                ),
            )
        ),
        migrations.RunSQL(own_sql.CREATE_DOCUMENT_RULES, own_sql.DROP_DOCUMENT_RULES),
    ]
