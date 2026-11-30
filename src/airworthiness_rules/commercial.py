"""The dates and states of enquiries, quotes and invoices (REQ-620 to REQ-639).

None of these rules is the regulation's. Each number is a setting the
organisation keeps, with the canvas value as its default (prompts/
canvas-build.md, decision 6): the enquiry reply within 2 working days, quote
validity, and the payment terms of an invoice.

Ours: a working day is Monday to Friday and not a bank holiday the
organisation has recorded. The day an enquiry is received is not counted:
one received on Tuesday is answered within 2 working days by Thursday.
"""

from collections.abc import Collection
from datetime import date, timedelta

from airworthiness_rules.dates import add_days as add_days

SATURDAY = 5


def is_working_day(day: date, holidays: Collection[date] = ()) -> bool:
    """Return whether ``day`` is Monday to Friday and not a recorded bank holiday."""
    return day.weekday() < SATURDAY and day not in holidays


def add_working_days(start: date, count: int, holidays: Collection[date] = ()) -> date:
    """Return the working day that is ``count`` working days after ``start`` (REQ-621)."""
    if count < 1:
        raise ValueError("Count at least 1 working day")
    day, found = start, 0
    while found < count:
        day += timedelta(days=1)
        if is_working_day(day, holidays):
            found += 1
    return day


def invoice_state(
    total: int, paid: int, due_on: date, today: date, *, void: bool = False
) -> tuple[str, int | None]:
    """Return what an invoice is, and the days left to its due day (REQ-635).

    Paid when the payments recorded meet the total; Overdue from the day
    after the due day while anything is owed; otherwise Unpaid. The days
    are negative once the due day has passed. A void invoice is Void.
    """
    if paid > total:
        raise ValueError("Nothing is paid of an invoice more than its total")
    if void:
        return "Void", None
    if paid == total:
        return "Paid", None
    left = (due_on - today).days
    return ("Overdue" if left < 0 else "Unpaid"), left
