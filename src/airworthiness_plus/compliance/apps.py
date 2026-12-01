from django.apps import AppConfig


class ComplianceConfig(AppConfig):
    """Configuration for the Compliance Monitoring application."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "airworthiness_plus.compliance"
    verbose_name = "Compliance Monitoring"
