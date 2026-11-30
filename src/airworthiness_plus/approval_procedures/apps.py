"""The application of the Part-CAMO and Part-145 procedures."""

from django.apps import AppConfig


class ApprovalProceduresConfig(AppConfig):
    """Procedures of the exposition that only a Part-CAMO or a Part-145 holds."""

    name = "airworthiness_plus.approval_procedures"
