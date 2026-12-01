"""Hazard Log services: CAP 795 risk matrix and hazard lifecycle (REQ-426 to REQ-430)."""

from dataclasses import dataclass
from datetime import date

from django.db import IntegrityError, transaction

from airworthiness_plus.compliance.models import Control
from airworthiness_plus.hazards.models import (
    Hazard,
    HazardControlLink,
    HazardStatus,
    TreatmentStrategy,
)
from airworthiness_plus.organisations.models import Organisation
from airworthiness_rules.dates import uk_today, utc_now

SEVERITY_LABELS: dict[int, str] = {
    5: "Catastrophic",
    4: "Hazardous",
    3: "Major",
    2: "Minor",
    1: "Negligible",
}

LIKELIHOOD_LABELS: dict[int, str] = {
    5: "Frequent",
    4: "Occasional",
    3: "Remote",
    2: "Improbable",
    1: "Extremely Improbable",
}

RISK_GRID: dict[int, tuple[str, str, str, str, str]] = {
    5: ("Review", "Unacceptable", "Unacceptable", "Unacceptable", "Unacceptable"),
    4: ("Acceptable", "Review", "Unacceptable", "Unacceptable", "Unacceptable"),
    3: ("Acceptable", "Review", "Review", "Unacceptable", "Unacceptable"),
    2: ("Acceptable", "Acceptable", "Review", "Review", "Unacceptable"),
    1: ("Acceptable", "Acceptable", "Acceptable", "Acceptable", "Review"),
}

RISK_CLASS_DETAILS: tuple[tuple[str, str, str], ...] = (
    ("Unacceptable", "Intolerable", "Major Mitigation Before the Activity Continues"),
    (
        "Review",
        "Tolerable With Mitigation",
        "Reduce to as Low as Reasonably Practicable, "
        "Accepted Only With the Accountable Manager's Endorsement",
    ),
    (
        "Acceptable",
        "Not Likely or Severe Enough to Be of Concern",
        "Consider Further Reduction",
    ),
)


class RefusedError(Exception):
    """Raised when a hazard action violates a regulatory or data rule."""


def today() -> date:
    """Return today's date in the United Kingdom; monkeypatched in tests."""
    return uk_today(utc_now())


@dataclass(frozen=True)
class RiskRating:
    """One CAP 795 risk rating computed from severity and likelihood."""

    severity: int
    likelihood: int
    index: int
    risk_class: str
    label: str
    detail: str


def risk_assessment(severity: int, likelihood: int) -> RiskRating:
    """Calculate CAP 795 risk index and class from severity (1-5) and likelihood (1-5)."""
    if severity not in SEVERITY_LABELS or likelihood not in LIKELIHOOD_LABELS:
        raise RefusedError("Severity and likelihood must each be between 1 and 5.")
    risk_class = RISK_GRID[severity][likelihood - 1]
    index = severity * likelihood
    sev_label = SEVERITY_LABELS[severity]
    lik_label = LIKELIHOOD_LABELS[likelihood]
    return RiskRating(
        severity=severity,
        likelihood=likelihood,
        index=index,
        risk_class=risk_class,
        label=f"{index} {risk_class}",
        detail=f"{sev_label} {severity}, {lik_label} {likelihood}",
    )


def _validate_pair(
    severity: int | None, likelihood: int | None, label: str
) -> tuple[int, int] | None:
    if (severity is None) != (likelihood is None):
        raise RefusedError(f"Enter both {label} severity and {label} likelihood, or neither.")
    if severity is not None and likelihood is not None:
        risk_assessment(severity, likelihood)
        return (severity, likelihood)
    return None


def _sync_risk_pairs(
    primary_sev: int | None,
    primary_lik: int | None,
    secondary_sev: int | None,
    secondary_lik: int | None,
    primary_label: str,
    secondary_label: str,
) -> tuple[tuple[int, int] | None, tuple[int, int] | None]:
    primary = _validate_pair(primary_sev, primary_lik, primary_label)
    secondary = _validate_pair(secondary_sev, secondary_lik, secondary_label)
    if primary is None and secondary is not None:
        primary = secondary
    elif secondary is None and primary is not None:
        secondary = primary
    return primary, secondary


@transaction.atomic
def add_hazard(
    organisation: Organisation,
    *,
    reference: str,
    title: str,
    source: str,
    raised_on: date,
    existing_mitigation: str = "",
    current_severity: int | None = None,
    current_likelihood: int | None = None,
    further_mitigation: str = "",
    revised_severity: int | None = None,
    revised_likelihood: int | None = None,
    owner: str,
    action_due_on: date | None = None,
    next_review_on: date | None = None,
    scope_context: str = "",
    inherent_severity: int | None = None,
    inherent_likelihood: int | None = None,
    residual_severity: int | None = None,
    residual_likelihood: int | None = None,
    treatment_strategy: str = TreatmentStrategy.TREAT,
    toleration_endorsed_by: str = "",
    toleration_endorsed_on: date | None = None,
    bowtie_causes: str = "",
    bowtie_top_event: str = "",
    bowtie_consequences: str = "",
) -> Hazard:
    """Add a hazard to the organisation's Hazard Log (REQ-426 to REQ-428, REQ-437)."""
    clean_ref = reference.strip()
    clean_title = title.strip()
    clean_source = source.strip()
    clean_owner = owner.strip()
    clean_further = further_mitigation.strip()
    if not clean_ref:
        raise RefusedError("Enter a hazard reference.")
    if not clean_title:
        raise RefusedError("Enter a hazard description.")
    if not clean_source:
        raise RefusedError("Enter a hazard source.")
    if not clean_owner:
        raise RefusedError("Enter a hazard owner.")
    if treatment_strategy not in TreatmentStrategy.values:
        raise RefusedError("Choose a valid treatment strategy.")

    current_pair, inherent_pair = _sync_risk_pairs(
        current_severity,
        current_likelihood,
        inherent_severity,
        inherent_likelihood,
        "current",
        "inherent",
    )
    if current_pair is None or inherent_pair is None:
        raise RefusedError("Enter current severity and likelihood.")
    current = risk_assessment(current_pair[0], current_pair[1])

    revised_pair, residual_pair = _sync_risk_pairs(
        revised_severity,
        revised_likelihood,
        residual_severity,
        residual_likelihood,
        "revised",
        "residual",
    )

    if current.risk_class == "Unacceptable" and (not clean_further or action_due_on is None):
        raise RefusedError(
            "An Unacceptable hazard requires further mitigation and an action due date."
        )

    return Hazard.objects.create(
        organisation=organisation,
        reference=clean_ref,
        title=clean_title,
        source=clean_source,
        scope_context=scope_context.strip(),
        raised_on=raised_on,
        existing_mitigation=existing_mitigation.strip(),
        inherent_severity=inherent_pair[0],
        inherent_likelihood=inherent_pair[1],
        current_severity=current_pair[0],
        current_likelihood=current_pair[1],
        further_mitigation=clean_further,
        revised_severity=revised_pair[0] if revised_pair else None,
        revised_likelihood=revised_pair[1] if revised_pair else None,
        residual_severity=residual_pair[0] if residual_pair else None,
        residual_likelihood=residual_pair[1] if residual_pair else None,
        treatment_strategy=treatment_strategy,
        toleration_endorsed_by=toleration_endorsed_by.strip(),
        toleration_endorsed_on=toleration_endorsed_on,
        bowtie_causes=bowtie_causes.strip(),
        bowtie_top_event=bowtie_top_event.strip(),
        bowtie_consequences=bowtie_consequences.strip(),
        owner=clean_owner,
        action_due_on=action_due_on,
        last_reviewed_on=raised_on,
        next_review_on=next_review_on,
        status=HazardStatus.AWAITING_SECOND_ASSESSMENT,
    )


@transaction.atomic
def record_second_assessment(
    hazard: Hazard,
    *,
    second_assessor: str,
    further_mitigation: str = "",
    revised_severity: int | None = None,
    revised_likelihood: int | None = None,
    action_due_on: date | None = None,
    endorsed_by: str = "",
    endorsed_on: date | None = None,
    next_review_on: date | None = None,
    scope_context: str = "",
    inherent_severity: int | None = None,
    inherent_likelihood: int | None = None,
    residual_severity: int | None = None,
    residual_likelihood: int | None = None,
    treatment_strategy: str | None = None,
    toleration_endorsed_by: str = "",
    toleration_endorsed_on: date | None = None,
    bowtie_causes: str = "",
    bowtie_top_event: str = "",
    bowtie_consequences: str = "",
) -> Hazard:
    """Record independent second assessment and optional endorsement (REQ-428, REQ-429)."""
    if hazard.status == HazardStatus.CLOSED:
        raise RefusedError("Closed hazards cannot be altered.")
    clean_assessor = second_assessor.strip()
    if not clean_assessor:
        raise RefusedError("Enter the second assessor.")
    if clean_assessor.lower() == hazard.owner.strip().lower():
        raise RefusedError("Second assessor must be independent of the hazard owner.")
    if treatment_strategy is not None and treatment_strategy not in TreatmentStrategy.values:
        raise RefusedError("Choose a valid treatment strategy.")

    inherent_pair = _validate_pair(inherent_severity, inherent_likelihood, "inherent")
    revised_pair, residual_pair = _sync_risk_pairs(
        revised_severity,
        revised_likelihood,
        residual_severity,
        residual_likelihood,
        "revised",
        "residual",
    )

    if further_mitigation.strip():
        hazard.further_mitigation = further_mitigation.strip()
    if inherent_pair is not None:
        hazard.inherent_severity, hazard.inherent_likelihood = inherent_pair
    if revised_pair is not None:
        hazard.revised_severity, hazard.revised_likelihood = revised_pair
    if residual_pair is not None:
        hazard.residual_severity, hazard.residual_likelihood = residual_pair
    if action_due_on is not None:
        hazard.action_due_on = action_due_on
    if endorsed_by.strip():
        hazard.endorsed_by = endorsed_by.strip()
    if endorsed_on is not None:
        hazard.endorsed_on = endorsed_on
    if next_review_on is not None:
        hazard.next_review_on = next_review_on
    if scope_context.strip():
        hazard.scope_context = scope_context.strip()
    if treatment_strategy is not None:
        hazard.treatment_strategy = treatment_strategy
    if toleration_endorsed_by.strip():
        hazard.toleration_endorsed_by = toleration_endorsed_by.strip()
    if toleration_endorsed_on is not None:
        hazard.toleration_endorsed_on = toleration_endorsed_on
    if bowtie_causes.strip():
        hazard.bowtie_causes = bowtie_causes.strip()
    if bowtie_top_event.strip():
        hazard.bowtie_top_event = bowtie_top_event.strip()
    if bowtie_consequences.strip():
        hazard.bowtie_consequences = bowtie_consequences.strip()

    hazard.second_assessor = clean_assessor
    hazard.last_reviewed_on = today()
    hazard.status = HazardStatus.MITIGATION_IN_PROGRESS
    hazard.save()
    return hazard


@transaction.atomic
def close_hazard(hazard: Hazard, *, closed_on: date) -> Hazard:
    """Close a hazard after second assessment and required endorsement (REQ-429, REQ-437)."""
    if hazard.status == HazardStatus.CLOSED:
        raise RefusedError("Closed hazards cannot be altered.")
    if not hazard.second_assessor:
        raise RefusedError("A second assessment is required before closing a hazard.")

    if hazard.residual_severity is not None and hazard.residual_likelihood is not None:
        effective_sev, effective_lik = hazard.residual_severity, hazard.residual_likelihood
    elif hazard.revised_severity is not None and hazard.revised_likelihood is not None:
        effective_sev, effective_lik = hazard.revised_severity, hazard.revised_likelihood
    else:
        effective_sev, effective_lik = hazard.current_severity, hazard.current_likelihood
    effective = risk_assessment(effective_sev, effective_lik)
    if effective.risk_class == "Unacceptable":
        raise RefusedError("An Unacceptable hazard cannot be closed without further mitigation.")
    if effective.risk_class == "Review" and (not hazard.endorsed_by or hazard.endorsed_on is None):
        raise RefusedError(
            "A Review-class hazard requires Accountable Manager endorsement before closing."
        )
    if (
        hazard.treatment_strategy == TreatmentStrategy.TOLERATE
        and effective.index > hazard.organisation.risk_appetite_max
        and (not hazard.toleration_endorsed_by.strip() or hazard.toleration_endorsed_on is None)
    ):
        raise RefusedError(
            "Tolerating a risk above the organisation's risk appetite requires formal "
            "toleration endorsement and date before closing."
        )

    hazard.status = HazardStatus.CLOSED
    hazard.closed_on = closed_on
    hazard.last_reviewed_on = closed_on
    hazard.save()
    return hazard


def appetite_status(organisation: Organisation, index: int) -> str:
    """Classify a 1-25 risk index against the organisation's appetite and tolerance (REQ-436)."""
    if index < 1 or index > 25:
        raise RefusedError("Risk index must be between 1 and 25.")
    if index <= organisation.risk_appetite_max:
        return "Within Appetite"
    if index <= organisation.risk_tolerance_max:
        return "Within Tolerance"
    return "Exceeds Tolerance"


@transaction.atomic
def link_hazard_control(
    hazard: Hazard, control: Control, *, barrier_role: str = ""
) -> HazardControlLink:
    """Link a mitigating Control to a Hazard within the same organisation (REQ-437)."""
    if hazard.organisation_id != control.organisation_id:
        raise RefusedError("Hazard and control must belong to the same organisation.")
    try:
        return HazardControlLink.objects.create(
            organisation=hazard.organisation,
            hazard=hazard,
            control=control,
            barrier_role=barrier_role.strip(),
        )
    except IntegrityError as exc:
        raise RefusedError("This control is already linked to the hazard.") from exc


@transaction.atomic
def supersede_hazard(hazard: Hazard, replacement: Hazard) -> Hazard:
    """Mark a hazard as superseded by a replacement hazard (REQ-435)."""
    if hazard.pk == replacement.pk:
        raise RefusedError("A hazard cannot supersede itself.")
    if hazard.organisation_id != replacement.organisation_id:
        raise RefusedError("Replacement hazard must belong to the same organisation.")
    if hazard.superseded_by_id is not None:
        raise RefusedError("This hazard has already been superseded.")
    hazard.superseded_by = replacement
    hazard.save(update_fields=["superseded_by"])
    return hazard


@dataclass(frozen=True)
class HazardLine:
    """One hazard prepared for display on the Hazard Log."""

    hazard: Hazard
    current: RiskRating
    revised: RiskRating | None
    status_text: str


def hazard_lines(organisation: Organisation, *, risk_filter: str = "all") -> list[HazardLine]:
    """Return hazards for an organisation sorted highest current risk first (REQ-426)."""
    rows: list[HazardLine] = []
    for hazard in Hazard.objects.filter(organisation=organisation):
        current = risk_assessment(hazard.current_severity, hazard.current_likelihood)
        if risk_filter != "all" and current.risk_class != risk_filter:
            continue
        revised = (
            risk_assessment(hazard.revised_severity, hazard.revised_likelihood)
            if hazard.revised_severity is not None and hazard.revised_likelihood is not None
            else None
        )
        rows.append(
            HazardLine(
                hazard=hazard,
                current=current,
                revised=revised,
                status_text=hazard.status,
            )
        )
    rows.sort(key=lambda line: (-line.current.index, -line.current.severity, line.hazard.reference))
    return rows


@dataclass(frozen=True)
class MatrixCell:
    """One cell of the 5x5 CAP 795 risk tolerability matrix."""

    severity: int
    likelihood: int
    index: int
    risk_class: str
    count: int


@dataclass(frozen=True)
class MatrixRow:
    """One severity row of the 5x5 risk matrix."""

    severity: int
    label: str
    cells: list[MatrixCell]


def risk_matrix(organisation: Organisation, *, view: str = "now") -> list[MatrixRow]:
    """Build the 5x5 CAP 795 risk matrix for current or revised risk (REQ-427)."""
    counts: dict[tuple[int, int], int] = {}
    for hazard in Hazard.objects.filter(organisation=organisation).exclude(
        status=HazardStatus.CLOSED
    ):
        if (
            view == "after"
            and hazard.revised_severity is not None
            and hazard.revised_likelihood is not None
        ):
            key = (hazard.revised_severity, hazard.revised_likelihood)
        else:
            key = (hazard.current_severity, hazard.current_likelihood)
        counts[key] = counts.get(key, 0) + 1

    matrix: list[MatrixRow] = []
    for sev in (5, 4, 3, 2, 1):
        cells = []
        for lik in (1, 2, 3, 4, 5):
            rating = risk_assessment(sev, lik)
            cells.append(
                MatrixCell(
                    severity=sev,
                    likelihood=lik,
                    index=rating.index,
                    risk_class=rating.risk_class,
                    count=counts.get((sev, lik), 0),
                )
            )
        matrix.append(MatrixRow(severity=sev, label=SEVERITY_LABELS[sev], cells=cells))
    return matrix
