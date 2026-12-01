"""Organisation-level GRC and configuration services (REQ-436)."""

from django.db import transaction

from airworthiness_plus.organisations.models import Organisation


class RefusedError(ValueError):
    """Raised when an organisation service action violates a business or regulatory rule."""


@transaction.atomic
def set_risk_appetite(
    organisation: Organisation,
    *,
    risk_appetite_max: int,
    risk_tolerance_max: int,
) -> Organisation:
    """Set the organisation's 1-25 risk appetite and tolerance thresholds (REQ-436)."""
    if risk_appetite_max < 1 or risk_tolerance_max > 25 or risk_appetite_max > risk_tolerance_max:
        raise RefusedError(
            "Risk appetite and tolerance must satisfy "
            "1 <= risk_appetite_max <= risk_tolerance_max <= 25."
        )
    organisation.risk_appetite_max = risk_appetite_max
    organisation.risk_tolerance_max = risk_tolerance_max
    organisation.save(update_fields=["risk_appetite_max", "risk_tolerance_max"])
    return organisation
