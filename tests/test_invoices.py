"""Commercial decision 7. Net £300, tax £60 and two receipts of £180 settle a fee."""

from datetime import date
from typing import Any
from uuid import uuid4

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
        submission=str(uuid4()),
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
            submission=str(uuid4()),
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


@pytest.mark.django_db
@pytest.mark.parametrize("enabled", [True, False])
def test_a_released_accepted_order_is_invoiced_once(
    sample: Sample, django_capture_on_commit_callbacks: Any, enabled: bool
) -> None:
    from airworthiness_plus.commercial import quotes
    from airworthiness_plus.contracts.models import Outcome
    from airworthiness_plus.contracts.services import close_work_order

    with working_for(sample.ours.id, sample.planner.id):
        release = Release.objects.get(work__description="100-Hour Check")
        from airworthiness_plus.commercial.services import change_settings

        change_settings(
            sample.ours,
            reply_working_days=2,
            quote_valid_days=30,
            payment_terms_days=30,
            value_added_tax_rate=2000,
            invoice_on_release=enabled,
        )
        quote = quotes.write_quote(
            release.work.aircraft,
            work="100-Hour Check",
            sent_on=date(2026, 10, 20),
            lines=[Line("Labour", 214000)],
        )
        quote = quotes.accept_quote(quote, accepted_on=date(2026, 10, 21))
        assert quote.work_order
        with django_capture_on_commit_callbacks(execute=True):
            close_work_order(
                quote.work_order,
                closed_on=release.issued_on,
                outcome=Outcome.COMPLETED,
                work_done=release.work,
            )
        if not enabled:
            assert not Invoice.objects.filter(quote=quote).exists()
            return
        invoice = Invoice.objects.get(quote=quote)
        assert invoice.raised_on == release.issued_on
        assert invoice.due_on == date(2026, 12, 4)
        assert invoices.summary(invoice, DAY).amounts.gross == 256800
        assert invoice.releases.get().release_id == release.pk
        with django_capture_on_commit_callbacks(execute=True):
            invoices.after_release(release)
        assert Invoice.objects.filter(quote=quote).count() == 1


@pytest.mark.django_db
def test_sample_invoice_register_and_repeat_seed(sample: Sample) -> None:
    from airworthiness_plus.sample import commercial

    commercial.add_enquiries(sample.ours, sample.planner)
    commercial.add_quotes(sample.ours, sample.planner)
    assert commercial.add_invoices(sample.ours, sample.planner) == 4
    assert commercial.add_invoices(sample.ours, sample.planner) == 0
    with working_for(sample.ours.pk, sample.planner.pk):
        assert [
            (i.number, i.registration, invoices.summary(i, DAY).amounts.balance)
            for i in invoices.register()
        ] == [
            (141, "G-CDEF", 256800),
            (140, "G-BXYZ", 0),
            (139, "G-DGHI", 0),
            (137, "G-FMNO", 22200),
        ]


@pytest.mark.django_db
def test_retried_fee_and_partial_receipt_have_one_reference(sample: Sample) -> None:
    with working_for(sample.ours.id, sample.planner.id):
        contract = Contract.objects.get(registration="G-BXYZ")
        fee_key, payment_key = uuid4(), uuid4()

        def issue() -> Invoice:
            return invoices.raise_invoice(
                sample.ours,
                kind=InvoiceKind.CONTRACT_FEE,
                contract=contract,
                work="Quarterly Fee",
                raised_on=DAY,
                lines=[Line("Quarterly Fee", 30000)],
                submission=fee_key,
            )

        invoice = issue()
        assert issue().pk == invoice.pk
        for _ in range(2):
            invoices.record_payment(
                invoice,
                received_on=DAY,
                method=Method.BANK_TRANSFER,
                amount=1000,
                submission=payment_key,
            )
        with pytest.raises(RefusedError, match="Submission Reference"):
            invoices.record_payment(
                invoice,
                received_on=DAY,
                method=Method.BANK_TRANSFER,
                amount=1100,
                submission=payment_key,
            )
        assert invoice.payments.count() == 1
        assert invoices.summary(invoice, DAY).amounts.balance == 35000


@pytest.mark.django_db
def test_phase_8_independent_reference(sample: Sample) -> None:
    from airworthiness_plus.commercial import quotes
    from airworthiness_plus.commercial.models import Enquiry, Quote
    from airworthiness_plus.sample import commercial

    commercial.add(sample.ours, sample.planner)
    with working_for(sample.ours.id, sample.reader.id):
        assert [(q.number, quotes.total(q), q.valid_to) for q in Quote.objects.all()] == [
            (23, 186000, date(2026, 12, 17)),
            (22, 42000, date(2026, 12, 16)),
            (21, 98000, date(2026, 12, 14)),
            (20, 31500, date(2026, 12, 12)),
            (19, 214000, date(2026, 11, 19)),
        ]
        summaries = [invoices.summary(i, DAY) for i in invoices.register()]
        assert [
            (
                s.invoice.number,
                s.amounts.net,
                s.amounts.tax,
                s.amounts.gross,
                s.amounts.balance,
                s.invoice.due_on,
            )
            for s in summaries
        ] == [
            (141, 214000, 42800, 256800, 256800, date(2026, 12, 5)),
            (140, 36000, 7200, 43200, 0, date(2026, 10, 31)),
            (139, 36000, 7200, 43200, 0, date(2026, 10, 31)),
            (137, 18500, 3700, 22200, 22200, date(2026, 11, 4)),
        ]
        assert invoices.outstanding(
            (s.amounts.balance, s.status == "Overdue") for s in summaries
        ) == (279000, 22200)
        assert list(
            Enquiry.objects.filter(number__in=[34, 36]).values_list("number", "reply_by")
        ) == [(36, date(2026, 11, 19)), (34, date(2026, 11, 17))]
