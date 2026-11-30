"""Controlled documents, revisions and required reading (REQ-544, REQ-548, REQ-556).

UK Regulation (EU) No 1321/2014, Civil Aviation Authority edition of
September 2026 (amendment 2), Annex Vd (Part-CAO), read 29 November 2026.

CAO.A.105(b): "Any other changes in locations, facilities, equipment, tools,
material, procedures, scope of work and staff shall be controlled by the CAO
through a control procedure provided for in the CAE. The CAO shall submit a
description of those changes and the corresponding CAE amendments to the CAA
within 15 days from the day on which the change took place."

Ours, not the regulation's: the day the change took place is taken as the
day the revision took effect, and 15 days are counted from it, so the last
day is the 15th day after. The next review proposed when a revision is
issued is the same day a year later; the regulation gives no period for
reviewing a controlled document (AMC1 145.A.200(a)(2) asks only that the
safety policy is "periodically reviewed"). Required reading has no period in
the regulation either: its due day is the organisation's.
"""

from datetime import date

from airworthiness_rules.dates import add_days, add_years, days_between
from airworthiness_rules.programme import Flag

AUTHORITY_SUBMISSION_DAYS = 15
"""CAO.A.105(b): within 15 days from the day on which the change took place."""


def authority_submission_deadline(changed_on: date) -> date:
    """Return the last day to send the amendment to the Civil Aviation Authority (REQ-544)."""
    return add_days(changed_on, AUTHORITY_SUBMISSION_DAYS)


def next_review_proposed(effective_on: date) -> date:
    """Return the next review proposed for a revision taking effect on ``effective_on`` (REQ-548).

    Ours: the same day a year later, 29 February landing on 28 February.
    """
    return add_years(effective_on, 1)


def days_left(today: date, due_on: date) -> int:
    """Return the days from ``today`` to ``due_on``, negative once it has passed."""
    return days_between(today, due_on)


def reading_flag(today: date, due_on: date | None, *, outstanding: int, lead_days: int) -> Flag:
    """Return the mark for an item of required reading (REQ-556).

    Nothing is marked once everyone has acknowledged, or where there is no
    day (a new starter's reading is due before their authorisation is
    issued). Otherwise Overdue after the day, Due on it, and Due Soon from
    ``lead_days`` before it, as every other calendar limit (REQ-055).
    """
    if outstanding <= 0 or due_on is None:
        return Flag.NONE
    return date_flag(today, due_on, lead_days)


def date_flag(today: date, due_on: date, lead_days: int) -> Flag:
    """Return Overdue after ``due_on``, Due on it, Due Soon from ``lead_days`` before it.

    Used for a document's next review and an amendment to send (REQ-541, REQ-544).
    """
    left = days_left(today, due_on)
    if left < 0:
        return Flag.OVERDUE
    if left == 0:
        return Flag.DUE
    if left <= lead_days:
        return Flag.DUE_SOON
    return Flag.NONE
