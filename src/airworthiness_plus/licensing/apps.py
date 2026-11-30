"""Application configuration."""

from django.apps import AppConfig


class LicensingConfig(AppConfig):
    """The Part-66 licence route (REQ-710 onward)."""

    name = "airworthiness_plus.licensing"
