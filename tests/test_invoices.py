"""Commercial decision 7. Net £300, tax £60 and two receipts of £180 settle a fee."""

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from airworthiness_plus.commercial import invoices
from airworthiness_plus.commercial.models import Invoice, InvoiceKind, Method
from airworthiness_plus.commercial.quotes import Line
from airworthiness_plus.commercial.services import RefusedError
from airworthiness_plus.contracts.models import Contract
from airworthiness_plus.history.session import working_for
from airworthiness_plus.releases.models import Release
from airworthiness_plus.sample import build, phase1
from airworthiness_rules import money
from tests.support import Sample, get, make_sample, page, post, signed_in

DAY = date(2026, 11, 18)


@given(
    st.lists(st.integers(0, money.MOST_PENCE), min_size=1, max_size=6),
    st.integers(0, 10000),
    st.integers(0, 100),
)
def test_invoice_preserves_every_penny(amounts: list[int], rate: int, percent: int) -> None:
    """Sum net and floor tax once on the invoice, HMRC Notice 700 paragraph 17.5."""
    net = sum(amounts)
    gross = net + net * rate // 10000
    paid = gross * percent // 100
    result = invoices.amounts(amounts, rate, [paid // 2, paid - paid // 2])
    assert (result.net, result.tax, result.gross, result.paid, result.balance) == (
        net,
        gross - net,
        gross,
        paid,
        gross - paid,
    )


@pytest.fixture
def sample() -> Sample:
    sample = make_sample()
    fleet = build.add_fleet(sample)
    phase1.add_contracts(sample.ours, sample.lucy, fleet)
    phase1.add_releases(sample.ours, sample.planner, fleet)
    return sample


@pytest.mark.django_db
def test_contract_fee_receipts_and_void(sample: Sample) -> None:
    with working_for(sample.ours.id, sample.planner.id):
        contract = Contract.objects.get(registration="G-BXYZ")
        invoice = invoices.raise_invoice(
            sample.ours,
            kind=InvoiceKind.CONTRACT_FEE,
            contract=contract,
            work="Quarterly Management Fee",
            raised_on=DAY,
            lines=[Line("Quarterly Management Fee", 30_000)],
        )
        assert (invoice.customer_id, invoice.registration, invoice.due_on) == (
            contract.customer_id,
            "G-BXYZ",
            date(2026, 12, 18),
        )
        first = invoices.record_payment(
            invoice, received_on=DAY, amount=18_000, method=Method.BANK_TRANSFER
        )
        assert invoices.summary(invoice, DAY).amounts.balance == 18_000
        with pytest.raises(RefusedError):
            invoices.record_payment(
                invoice, received_on=DAY, amount=18_001, method=Method.BANK_TRANSFER
            )
        with pytest.raises(RefusedError):
            invoices.void_invoice(invoice, on=DAY, reason="Duplicate")
        second = invoices.record_payment(
            invoice, received_on=DAY, amount=18_000, method=Method.BANK_TRANSFER
        )
        assert invoices.summary(invoice, DAY).status == "Paid"
        for receipt in (first, second):
            invoices.withdraw_payment(receipt, on=DAY, reason="Duplicate receipt")
        invoice = invoices.void_invoice(invoice, on=DAY, reason="Duplicate invoice")
        assert invoices.summary(invoice, DAY).amounts.balance == 0
        assert invoices.summary(invoice, DAY).status == "Void"


@pytest.mark.django_db
def test_released_work_cannot_be_invoiced_twice(sample: Sample) -> None:
    with working_for(sample.ours.id, sample.planner.id):
        release = Release.objects.filter(work__aircraft__customer_id__isnull=False).first()
        assert release is not None

        def issue() -> Invoice:
            return invoices.raise_invoice(
                sample.ours,
                kind=InvoiceKind.RELEASED_WORK,
                release=release,
                work=release.maintenance,
                raised_on=DAY,
                lines=[Line("Labour", 18_500)],
            )

        invoice = issue()
        assert invoices.summary(invoice, DAY).amounts.gross == 22_200
        with pytest.raises(RefusedError):
            issue()
        invoices.void_invoice(invoice, on=DAY, reason="Correct amount")
        assert issue().number == invoice.number + 1


@pytest.mark.django_db
def test_invoice_permissions_and_pages(sample: Sample) -> None:
    planner = signed_in(sample.planner)
    reader = signed_in(sample.reader)
    with working_for(sample.ours.id, sample.planner.id):
        contract = Contract.objects.get(registration="G-BXYZ")
    result = post(
        planner,
        "/invoices/raise/",
        kind=InvoiceKind.CONTRACT_FEE,
        contract=str(contract.id),
        work="Quarterly Management Fee",
        raised_on=DAY.isoformat(),
        line_1_description="Management Fee",
        line_1_amount="300.00",
    )
    assert result.status_code == 302
    path = result.headers["Location"]
    assert "£360.00" in page(reader, path)
    assert get(reader, path + "payment/").status_code == 403
    assert (
        post(
            planner,
            path + "payment/",
            received_on=DAY.isoformat(),
            amount="180.00",
            method=Method.BANK_TRANSFER,
        ).status_code
        == 302
    )
    assert "£180.00" in page(reader, "/invoices/")
    assert get(signed_in(sample.stranger), path).status_code == 404


@given(st.lists(st.tuples(st.integers(0, money.MOST_PENCE), st.booleans())))
def test_register_balances_include_overdue_once(entries: list[tuple[int, bool]]) -> None:
    outstanding, overdue = invoices.outstanding(entries)
    assert outstanding == sum(balance for balance, _ in entries)
    assert overdue == sum(balance for balance, late in entries if late)
