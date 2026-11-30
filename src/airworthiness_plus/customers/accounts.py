"""Read each customer's open work and invoice balances from the underlying records."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from uuid import UUID

from django.db.models import F, Q
from django.db.models.functions import Coalesce
from django.urls import reverse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.commercial import invoices
from airworthiness_plus.contracts.models import WorkOrder
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.planning.models import WorkPackage


@dataclass(frozen=True)
class WorkLink:
    text: str
    href: str


@dataclass
class Account:
    work: list[WorkLink] = field(default_factory=list)
    unpaid: list[invoices.Summary] = field(default_factory=list)
    balance: int = 0
    overdue: int = 0


def for_customers(customers: Iterable[Customer]) -> dict[UUID, Account]:
    accounts = {customer.pk: Account() for customer in customers}
    date = aircraft_services.today()
    for invoice in invoices.register().filter(customer_id__in=accounts):
        line = invoices.summary(invoice, date)
        if line.amounts.balance:
            accounts[invoice.customer_id].unpaid.append(line)
    for account in accounts.values():
        account.balance, account.overdue = invoices.outstanding(
            (row.amounts.balance, row.status == "Overdue") for row in account.unpaid
        )
    # A quote or contract keeps the customer at agreement even if the aircraft changes owner.
    orders = (
        WorkOrder.objects.filter(closed_on__isnull=True)
        .annotate(
            account_id=Coalesce(
                F("quote__customer_id"), F("contract__customer_id"), F("aircraft__customer_id")
            )
        )
        .filter(account_id__in=accounts)
    )
    for order in orders:
        accounts[order.account_id].work.append(
            WorkLink(order.work, f"{reverse('contracts')}#order-{order.pk}")
        )
    packages = (
        WorkPackage.objects.filter(released_on__isnull=True)
        .filter(Q(order__isnull=True) | Q(order__closed_on__isnull=True))
        .annotate(
            account_id=Coalesce(
                F("order__quote__customer_id"),
                F("order__contract__customer_id"),
                F("aircraft__customer_id"),
            )
        )
        .filter(account_id__in=accounts)
    )
    for package in packages:
        accounts[package.account_id].work.append(
            WorkLink(package.reference, reverse("work_package", args=[package.pk]))
        )
    return accounts
