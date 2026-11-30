"""The Phase 10 sample of the second organisation (REQ-745).

design-system/SampleData.md, Second Organisation, Phase 10. Made through the services of
the pages, once, and given to a second organisation set up before Phase 10.
"""

import pytest

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.approval_procedures import services
from airworthiness_plus.approval_procedures.models import DataInaccuracy
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.sample import approval_procedures, second
from airworthiness_plus.sample.management.commands import prepare_test_site
from tests.conftest import as_owner
from tests.support import TODAY

pytestmark = pytest.mark.django_db

PASSWORD = "a first password for these tests 2026"  # noqa: S105  # pragma: allowlist secret


@pytest.fixture(autouse=True)
def sample_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


def test_the_second_organisation_holds_the_phase_10_sample() -> None:
    """REQ-745. The tension table found ambiguous on 10 November 2026, told to the author
    the next day, awaiting the author's reply."""
    with as_owner():
        organisation = second.seed(PASSWORD)
    with working_for(organisation.id):
        report = DataInaccuracy.objects.get(organisation=organisation)
        assert (report.reference, report.problem, report.safety_report) == (
            "DI-2026-001",
            "Ambiguous",
            "SR-2026-003",
        )
        assert report.found_by_name == "[Second Certifying Staff Name]"
        assert report.approval_reference == second.MAINTENANCE_REFERENCE
        assert services.inaccuracy_status(report) == "Awaiting the Author"


def test_an_earlier_second_organisation_is_given_it_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """REQ-745. A second organisation set up before Phase 10 is given the sample at the
    next start of the test site, and a start after that adds nothing."""
    with as_owner():
        with monkeypatch.context() as patch:
            patch.setattr(approval_procedures, "add", lambda organisation: 0)
            organisation = second.seed(PASSWORD)
        with working_for(organisation.id):
            assert not DataInaccuracy.objects.filter(organisation=organisation).exists()
        assert prepare_test_site.bring_approval_procedures() == (
            "Phase 10 Procedures of the Second Sample Added, 4 Records"
        )
        assert prepare_test_site.bring_approval_procedures() == ""
        with working_for(organisation.id):
            assert Organisation.objects.get(pk=organisation.pk).name == second.NAME
            assert DataInaccuracy.objects.filter(organisation=organisation).count() == 1
