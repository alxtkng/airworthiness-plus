"""What can be done with customer records. Views check the role first."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from django.db import transaction

from airworthiness_plus.customers.models import Customer, Kind
from airworthiness_plus.organisations.models import Organisation

if TYPE_CHECKING:
    from airworthiness_plus.customers import accounts


class RefusedError(ValueError):
    """What was asked for does not agree with the records."""


def _checked(name: str, kind: Kind | str, members: int | None) -> str:
    name = name.strip()
    if not name:
        raise RefusedError("A Customer Has a Name")
    if members is not None and kind != Kind.SYNDICATE:
        raise RefusedError("Only a Syndicate Has Members")
    if members is not None and members < 1:
        raise RefusedError("A Syndicate Has at Least 1 Member")
    return name


def add_customer(
    *,
    organisation: Organisation,
    name: str,
    kind: Kind | str = "",
    members: int | None = None,
    customer_since: date | None = None,
) -> Customer:
    """Add a customer (REQ-207)."""
    name = _checked(name, kind, members)
    return Customer.objects.create(
        organisation=organisation,
        name=name,
        kind=kind,
        members=members,
        customer_since=customer_since,
    )


def change_customer(
    customer: Customer,
    *,
    name: str,
    kind: Kind | str,
    members: int | None,
    customer_since: date | None,
) -> None:
    """Change what is recorded of a customer. Every change is in the history."""
    customer.name = _checked(name, kind, members)
    customer.kind = kind
    customer.members = members
    customer.customer_since = customer_since
    customer.save()


@transaction.atomic
def named(organisation: Organisation, name: str) -> Customer:
    """Return the customer of this name, making one if there is none (REQ-208).

    Used where an owner is given by name: the Add an Aircraft page and an
    import. A name that two customers share does not say which is meant,
    and is refused.

    One at a time for an organisation: a second submit of the same form
    waits for the first and is given the customer it made, so that one name
    typed twice at once does not make two customers (independent review of
    24 November 2026, finding 14).
    """
    name = name.strip()
    Organisation.objects.select_for_update().get(pk=organisation.pk)
    found = list(Customer.objects.filter(organisation=organisation, name=name)[:2])
    if len(found) > 1:
        raise RefusedError(f"More Than One Customer Is Named {name}")
    if found:
        return found[0]
    return add_customer(organisation=organisation, name=name)


@dataclass(frozen=True)
class CustomerLine:
    """One customer and the aircraft they own."""

    customer: Customer
    registrations: tuple[str, ...]
    contracts: tuple[str, ...]
    account: accounts.Account


def customer_lines() -> list[CustomerLine]:
    """Return every customer of the organisation with their aircraft (REQ-210)."""
    from airworthiness_plus.customers import accounts

    customers = list(Customer.objects.prefetch_related("aircraft", "contracts"))
    statements = accounts.for_customers(customers)
    return [
        CustomerLine(
            customer,
            tuple(aircraft.registration for aircraft in customer.aircraft.all()),
            tuple(
                contract.tasks_text
                for contract in customer.contracts.all()
                if contract.ended_on is None
            ),
            statements[customer.pk],
        )
        for customer in customers
    ]
