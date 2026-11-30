"""The Commercial boards' sample: enquiries, quotes, invoices (Phase 8 of the canvas build).

From design-system/SampleData.md, Commercial. Each part is added once: an
organisation that already holds a record of the part is given nothing of
it again, and records are never deleted, so a record of the part is the
sign that it was added (Decisions.md, Phase 8). Everything is written
through the services the pages use.
"""

from datetime import date

from django.db import transaction

from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.commercial import services
from airworthiness_plus.commercial.models import Enquiry, Outcome, Source
from airworthiness_plus.contracts.models import Contract
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation

# Reference number, from, registration, asked for, detail, received, source,
# replied. The registrations of the sample fleet are given as aircraft of the
# records; the others are a prospective customer's.
ENQUIRIES: tuple[tuple[int, str, str, str, str, date, Source, date | None], ...] = (
    (29, "[Prospective Customer]", "[Registration]", "Engine Overhaul, Turbine", "",
     date(2026, 10, 27), Source.MARKETPLACE, None),
    (31, "", "G-HKLM", "Continuing Airworthiness Management", "",
     date(2026, 11, 2), Source.REFERRAL, date(2026, 11, 3)),
    (32, "", "G-ABCD", "Landing Light Replacement", "",
     date(2026, 11, 11), Source.EXISTING_CUSTOMER, date(2026, 11, 12)),
    (33, "", "G-DGHI", "Stabilator Trim Cable Rectification", "",
     date(2026, 11, 14), Source.EXISTING_CUSTOMER, date(2026, 11, 14)),
    (34, "", "G-FMNO", "50-Hour Check", "",
     date(2026, 11, 13), Source.EXISTING_CUSTOMER, date(2026, 11, 16)),
    (35, "", "G-EJKL", "Annual Check and Right Headset Socket", "",
     date(2026, 11, 10), Source.EXISTING_CUSTOMER, date(2026, 11, 11)),
    (36, "[Prospective Customer]", "[Registration]",
     "Annual Check, Robin DR 400 series (Lycoming)", "Wooden Structure",
     date(2026, 11, 17), Source.MARKETPLACE, None),
)  # fmt: skip


def _aircraft(registration: str) -> Aircraft | None:
    return Aircraft.objects.filter(registration=registration).first()


def add_enquiries(organisation: Organisation, actor: User) -> int:
    """Add the enquiries of the Enquiries board once (REQ-622 to REQ-624).

    E-2026-029 is declined as outside the scope of approval on the day
    after it came; E-2026-031 is closed by the contract for G-HKLM. The
    others are closed through their quotes, which are added with the quotes.
    """
    with working_for(organisation.id, actor.id), transaction.atomic():
        organisation = Organisation.objects.select_for_update().get(pk=organisation.pk)
        required = {entry[2] for entry in ENQUIRIES if not entry[1]}
        owned = Aircraft.objects.filter(
            organisation=organisation, registration__in=required, customer__isnull=False
        )
        if (
            Enquiry.objects.filter(organisation=organisation).exists()
            or set(owned.values_list("registration", flat=True)) != required
        ):
            return 0
        added = 0
        for (
            number,
            name,
            registration,
            asked_for,
            detail,
            received_on,
            source,
            replied_on,
        ) in ENQUIRIES:
            aircraft = _aircraft(registration)
            enquiry = services.record_enquiry(
                organisation,
                number=number,
                customer=aircraft.customer if aircraft else None,
                name=name,
                aircraft=aircraft,
                registration="" if aircraft else registration,
                asked_for=asked_for,
                detail=detail,
                received_on=received_on,
                source=source,
            )
            if replied_on is not None:
                services.record_reply(enquiry, replied_on)
            added += 1
        declined = Enquiry.objects.get(number=29)
        services.close_enquiry(
            declined,
            outcome=Outcome.DECLINED,
            closed_on=date(2026, 10, 28),
            reason="Outside Scope of Approval",
        )
        signed = Enquiry.objects.get(number=31)
        contract = Contract.objects.filter(registration="G-HKLM").first()
        if contract is not None:
            services.close_enquiry(
                signed,
                outcome=Outcome.CONTRACT_SIGNED,
                closed_on=contract.signed_on,
                contract=contract,
            )
        return added


def add(organisation: Organisation, actor: User) -> int:
    """Add every part of the Commercial sample that is not there yet."""
    return add_enquiries(organisation, actor)
