"""Record progress on the assigned assessment and retain its signed evidence."""

from datetime import date
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft import services as aircraft
from airworthiness_plus.people.models import Person
from airworthiness_plus.training.models import Assessment, AssessmentStandard
from airworthiness_rules.competency import CHECKS, OUTSIDE, QUESTIONS, SECTIONS, Summary, summarise

COMPETENT = "Competent"
SUPPORT = "Support Measures Before Authorisation"
EFFECTS = (
    "Full",
    "Work Under Supervision",
    "Reviews Under Supervision",
    "Not Yet Authorised",
    "Limited",
    "Suspended",
    "Lapsed",
)
MEASURES = ("Mentoring", "Formal Training", "Working Under Supervision")


class Refused(ValueError):
    """An assessment cannot take the requested change."""


def minimum_for(user: User) -> int:
    return (
        AssessmentStandard.objects.filter(organisation_id=user.organisation_id)
        .values_list("minimum", flat=True)
        .first()
        or 5
    )


def summary(record: Assessment) -> dict[str, Summary]:
    return {
        section: summarise(
            [record.answers.get(key, {}).get("rating") for key in keys], record.minimum
        )
        for section, keys in {
            **{section: [key for key, _, _ in items] for section, items in SECTIONS.items()},
            "On the Job": ["job"],
        }.items()
    }


def due_state(record: Assessment) -> str:
    if record.result:
        return record.result
    if record.scheduled_on > aircraft.today() and not record.answers and not record.checks:
        return "Booked"
    return "In Progress"


def _editable(record: Assessment, actor: User, revision: int) -> Assessment:
    current = Assessment.objects.select_for_update().get(
        pk=record.pk, organisation_id=actor.organisation_id
    )
    if current.assessor.user_id != actor.id:
        raise PermissionDenied
    if current.assessor_signed_on or current.evidence_reference:
        raise Refused("The Assessor Has Signed This Assessment")
    if current.revision != revision:
        raise Refused("Another Change Was Saved. Reopen the Assessment Before Saving")
    if current.scheduled_on > aircraft.today():
        raise Refused("The Assessment Is Booked for a Future Date")
    return current


def _save(current: Assessment, *fields: str) -> None:
    current.revision += 1
    current.save(update_fields=[*fields, "revision"])


@transaction.atomic
def save_checks(record: Assessment, actor: User, revision: int, checks: dict[str, str]) -> None:
    current = _editable(record, actor, revision)
    current.checks = {key: checks[key] for key in CHECKS if checks.get(key)}
    _save(current, "checks")


@transaction.atomic
def answer(
    record: Assessment,
    actor: User,
    revision: int,
    key: str,
    rating: str,
    feedback: str,
    *,
    observed_on: date | None = None,
    activity: str = "",
    development: str = "",
) -> None:
    current = _editable(record, actor, revision)
    if key not in QUESTIONS and key != "job":
        raise Refused("Choose a Question From This Assessment")
    value: Any = OUTSIDE if rating == OUTSIDE else int(rating) if rating.isdecimal() else None
    if value != OUTSIDE and (not isinstance(value, int) or not 1 <= value <= 10):
        raise Refused("Choose a Rating From 1 to 10 or Outside Scope")
    if key == "job":
        if (
            value == OUTSIDE
            or not observed_on
            or not activity.strip()
            or observed_on > aircraft.today()
        ):
            raise Refused("Record the Observed Activity, Its Date and Its Score")
        current.observed_on, current.activity, current.development = (
            observed_on,
            activity.strip(),
            development.strip(),
        )
    current.answers[key] = {"rating": value, "feedback": feedback.strip()}
    _save(current, "answers", "activity", "observed_on", "development")


@transaction.atomic
def finalise(
    record: Assessment,
    actor: User,
    revision: int,
    result: str,
    effect: str,
    statement: str,
    reassess_on: date | None,
) -> None:
    Person.objects.select_for_update().get(pk=record.person_id)
    current = _editable(record, actor, revision)
    sections = summary(current).values()
    if result == COMPETENT and any(section.below for section in sections):
        raise Refused("Scores Below the Minimum Require Support")
    if any(section.scored != section.applicable for section in sections) or set(
        current.checks
    ) != set(CHECKS):
        raise Refused("Complete the Pre-Interview Checks and All Applicable Scores")
    if result == COMPETENT and "No" in current.checks.values():
        raise Refused("Address Outstanding Pre-Interview Checks Before a Competent Decision")
    if result not in (COMPETENT, SUPPORT) or effect not in EFFECTS or not statement.strip():
        raise Refused("Record the Result, Its Effect and the Assessor Statement")
    if result == SUPPORT and (
        effect == "Full"
        or not current.measures.filter(completed_on__isnull=True).exists()
        or not reassess_on
    ):
        raise Refused(
            "Record an Open Support Measure, a Reassessment Date and an Authorisation Restriction"
        )
    if reassess_on is not None and reassess_on <= aircraft.today():
        raise Refused("Choose a Future Reassessment Date")
    current.result, current.effect, current.statement = result, effect, statement.strip()
    current.reassess_on, current.assessor_signed_on = reassess_on, aircraft.today()
    current.signed_at = timezone.now()
    _save(
        current, "result", "effect", "statement", "reassess_on", "assessor_signed_on", "signed_at"
    )


@transaction.atomic
def sign_candidate(record: Assessment, actor: User, feedback: str) -> None:
    current = Assessment.objects.select_for_update().get(
        pk=record.pk, organisation_id=actor.organisation_id
    )
    if current.person.user_id != actor.id:
        raise PermissionDenied
    if not current.assessor_signed_on or current.candidate_signed_on:
        raise Refused("The Candidate Can Sign Once After the Assessor")
    current.candidate_feedback, current.candidate_signed_on = feedback.strip(), aircraft.today()
    _save(current, "candidate_feedback", "candidate_signed_on")


def restriction(person_id: UUID, on: date, *, reviews: bool = True) -> str:
    """Each assessed scope retains its last decision. Reassessment can restore that scope."""
    records = (
        Assessment.objects.filter(person_id=person_id)
        .filter(
            Q(assessor_signed_on__lte=on) | (Q(scheduled_on__lte=on) & ~Q(evidence_reference=""))
        )
        .values_list("scope", "effect", "assessor_signed_on", "scheduled_on", "signed_at")
    )
    # An older imported entry has a day but no time. When the effective evidence
    # is tied, keep the more restrictive result for that scope.
    precedence = (
        "",
        "Full",
        "Reviews Under Supervision",
        "Work Under Supervision",
        "Limited",
        "Not Yet Authorised",
        "Lapsed",
        "Suspended",
    )
    latest: dict[str, tuple[date, str, int]] = {}
    for scope, effect, signed, scheduled, instant in records:
        scope_key = scope.strip().casefold()
        decision = (
            signed or scheduled,
            instant.isoformat() if instant else "",
            precedence.index(effect),
        )
        if scope_key not in latest or decision > latest[scope_key]:
            latest[scope_key] = decision
    effects = [
        rank
        for _, _, rank in latest.values()
        if reviews or precedence[rank] != "Reviews Under Supervision"
    ]
    result = precedence[max(effects, default=0)]
    return "" if result == "Full" else result
