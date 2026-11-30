"""Flight conditions and permits to fly, worked by hand (REQ-468 to REQ-474).

CAO.A.095(d): a Part-CAO with the airworthiness review privilege may be approved to issue
a permit to fly under 21.A.711(d) when it attests conformity with approved flight
conditions. 21.A.708 says what the conditions hold; 21.A.710 who approves them.
21.A.711(e), (f), (g): the permit states its purpose and conditions, a copy goes to the
Civil Aviation Authority within 3 days, and it is revoked and the authority told when
its conditions are not met. 21.A.723(a): at most 12 months; (c) returned on revocation.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from django.db import DatabaseError, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations.models import Organisation, Privilege
from airworthiness_plus.people.models import Person
from airworthiness_plus.permits import services
from airworthiness_plus.permits.models import Attestation, FlightConditions, Permit
from airworthiness_plus.sample import phase1
from tests.conftest import as_owner
from tests.support import Sample, add_sample_fleet, add_sample_reviews, get, post, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def fleet(sample: Sample) -> Iterator[dict[str, Aircraft]]:
    fleet = add_sample_fleet(sample)
    add_sample_reviews(sample, fleet)
    with working_for(sample.ours.id, sample.lucy.id):
        yield fleet


def lucy(sample: Sample) -> str:
    return str(Person.objects.get(user=sample.lucy).id)


FERRY = {
    "purpose": "Flying to a Location for Maintenance, Review or Storage",
    "approved_by": "Civil Aviation Authority",
    "approval_reference": "[Form 18b Approval Reference]",
    "approved_on": "2026-11-16",
    "valid_to": "2026-11-30",
    "configuration": "Stabilator Trim Cable Secured, Trim Fixed Neutral",
    "restrictions": "Day, Visual Conditions, Flight Crew Only, Direct to [Maintenance Base]",
    "substantiation": "[Substantiation Reference]",
    "configuration_control": "Placard and Logbook Entry",
}


def conditions(sample: Sample, aircraft: Aircraft, **values: str) -> FlightConditions:
    response = post(
        signed_in(sample.lucy),
        "/permits/conditions/add/",
        **(FERRY | {"aircraft": str(aircraft.id)} | values),
    )
    assert response.status_code == 302, response.content
    return FlightConditions.objects.get(pk=response["Location"].split("/")[-2])


def attest(sample: Sample, found: FlightConditions, **values: str) -> HttpResponse:
    values = {
        "attested_on": "2026-11-18",
        "attested_by": lucy(sample),
        "inspection": "Aircraft Inspected, Fit for the Intended Flight",
        "compliance": "Configuration and Placard Checked Against the Conditions",
        "briefing": "[Pilot-in-Command] Briefed on the Conditions",
    } | values
    return post(signed_in(sample.lucy), f"/permits/conditions/{found.id}/attest/", **values)


def issue(sample: Sample, attestation: Attestation, **values: str) -> HttpResponse:
    values = {"issued_on": "2026-11-18", "valid_to": "2026-11-30", "issued_by": lucy(sample)}
    return post(signed_in(sample.lucy), f"/permits/attestations/{attestation.id}/issue/", **values)


def test_a_ferry_permit_is_issued_on_conformity_and_its_copy_is_due_in_3_days(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-468 to REQ-472. G-DGHI ferry, 21.A.701(a)(11): issued 18 November 2026, so the
    copy goes to the authority by 21 November, 3 days; Due Soon from the day of issue."""
    found = conditions(sample, fleet["G-DGHI"])
    assert found.point == "21.A.701(a)(11)"
    assert attest(sample, found).status_code == 302
    attestation = Attestation.objects.get(conditions=found)
    assert attestation.attested_by_name == "Lucy Grant"
    response = issue(sample, attestation)
    assert response.status_code == 302, response.content
    permit = Permit.objects.get()
    assert permit.reference == "UK.CAO.[Number]-PTF-0001"
    assert (permit.registration, permit.conditions_reference) == (
        "G-DGHI",
        "[Form 18b Approval Reference]",
    )
    copy = services.copy(permit, TODAY, 30)
    assert (copy.due_on, copy.days, copy.flag) == (date(2026, 11, 21), 3, "Due Soon")
    assert services.copy(permit, date(2026, 11, 22), 30).flag == "Overdue"
    assert services.status(permit, TODAY) == "In Force"
    assert services.status(permit, date(2026, 12, 1)) == "Expired"
    page = get(signed_in(sample.reader), f"/permits/{permit.id}/").content.decode()
    assert "CAA Form 20b" in page and "21 November 2026" in page
    assert "Record What Followed" not in page
    listed = get(signed_in(sample.reader), "/permits/").content.decode()
    assert "UK.CAO.[Number]-PTF-0001" in listed
    assert b"Already Been Issued" in issue(sample, attestation).content


@pytest.mark.parametrize(
    ("valid_to", "conditions_end", "allowed"),
    [
        ("2026-11-30", "2026-11-30", True),
        ("2026-12-01", "2026-11-30", False),  # not after the flight conditions (ours)
        ("2027-11-18", "", True),  # 21.A.723(a): the anniversary is the last day (ours)
        ("2027-11-19", "", False),
    ],
)
def test_a_permit_lasts_at_most_12_months_and_not_after_its_conditions(
    sample: Sample, fleet: dict[str, Aircraft], valid_to: str, conditions_end: str, allowed: bool
) -> None:
    """REQ-471. 21.A.723(a): a permit to fly is issued for a maximum of 12 months."""
    found = conditions(sample, fleet["G-DGHI"], valid_to=conditions_end)
    attest(sample, found)
    attestation = Attestation.objects.get(conditions=found)
    response = post(
        signed_in(sample.lucy),
        f"/permits/attestations/{attestation.id}/issue/",
        issued_on="2026-11-18",
        valid_to=valid_to,
        issued_by=lucy(sample),
    )
    assert (response.status_code == 302) is allowed
    if not allowed:
        assert b"21.A.723(a) and the Flight Conditions" in response.content


def test_the_database_refuses_more_than_12_months_and_keeps_what_the_permit_said(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-470, REQ-471. Held by the database too, whoever asks."""
    found = conditions(sample, fleet["G-DGHI"], valid_to="")
    attest(sample, found)
    attestation = Attestation.objects.get(conditions=found)
    person = Person.objects.get(user=sample.lucy)
    with pytest.raises(DatabaseError), transaction.atomic():
        Permit.objects.create(
            organisation=sample.ours,
            aircraft=fleet["G-DGHI"],
            attestation=attestation,
            serial=1,
            reference="Direct",
            purpose=found.purpose,
            issued_on=TODAY,
            valid_to=date(2027, 11, 19),
            issued_by=person,
        )
    made = Permit.objects.create(
        organisation=sample.ours,
        aircraft=fleet["G-DGHI"],
        attestation=attestation,
        serial=1,
        reference="Direct",
        purpose=found.purpose,
        issued_on=TODAY,
        valid_to=date(2027, 11, 18),
        issued_by=person,
        registration="G-XXXX",
    )
    made.refresh_from_db()
    assert (made.registration, made.issued_by_name) == ("G-DGHI", "Lucy Grant")
    with pytest.raises(DatabaseError), transaction.atomic():
        Permit.objects.filter(pk=made.pk).update(valid_to=date(2027, 1, 1))


def test_flight_conditions_are_approved_as_21_a_710_says(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-468. A design organisation approves only conditions related to the safety of the
    design (21.A.710(a)(2)); the Part-CAO approves none (CAO.A.095(d) is to attest)."""
    lucy_client = signed_in(sample.lucy)
    aircraft = str(fleet["G-DGHI"].id)
    design = FERRY | {
        "aircraft": aircraft,
        "approved_by": "Design Organisation",
        "design_organisation": "[Design Organisation]",
    }
    refused = post(lucy_client, "/permits/conditions/add/", **design)
    assert b"Only Flight Conditions Related to the Safety of the Design" in refused.content
    accepted = post(lucy_client, "/permits/conditions/add/", **design, design_related="on")
    assert accepted.status_code == 302
    Aircraft.objects.filter(pk=fleet["G-EJKL"].pk).update(regime="Non-Part 21")
    national = services.record_conditions
    with pytest.raises(services.RefusedError, match="Part 21 Aircraft"):
        national(
            sample.ours,
            aircraft=Aircraft.objects.get(pk=fleet["G-EJKL"].pk),
            purpose=FERRY["purpose"],
            design_related=False,
            approved_by="Civil Aviation Authority",
            design_organisation="",
            approval_reference="[Reference]",
            approved_on=TODAY,
            valid_to=None,
            configuration="Standard",
            restrictions="Day",
            maintenance_before_flight="",
            substantiation="[Reference]",
            configuration_control="Placard",
        )


def test_conformity_is_attested_by_review_staff_with_maintenance_released(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-469. B.11; CAO.A.025(a)(8), CAO.A.045(a). G-CDEF check flight, 21.A.701(a)(16),
    after the spinner replaced on WP-2026-043 and released on 4 November 2026."""
    releases = phase1.add_releases(sample.ours, sample.planner, fleet)
    found = conditions(
        sample,
        fleet["G-CDEF"],
        purpose="Troubleshooting or Checking Systems After Maintenance",
        maintenance_before_flight="Propeller Spinner Replaced and Released",
        approved_on="2026-11-10",
    )
    planner = str(Person.objects.get(user=sample.planner).id)
    assert (
        b"Is Not Airworthiness Review Staff" in attest(sample, found, attested_by=planner).content
    )
    assert b"Choose Its Certificate of Release to Service" in attest(sample, found).content
    assert attest(sample, found, release=str(releases[1].id)).status_code == 302
    early = attest(sample, found, attested_on="2026-11-09", release=str(releases[1].id))
    assert b"Before the Conditions Were Approved" in early.content


def test_revocation_is_recorded_then_told_and_returned(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-473. 21.A.711(g) revoke and inform without delay; 21.A.723(c) return."""
    found = conditions(sample, fleet["G-DGHI"])
    attest(sample, found)
    issue(sample, Attestation.objects.get(conditions=found))
    permit = Permit.objects.get()
    notice = f"/permits/{permit.id}/notice/"
    manager = signed_in(sample.lucy)
    told = {
        "kind": "Civil Aviation Authority Told of the Revocation",
        "on": "2026-11-18",
        "detail": "[Email]",
    }
    assert b"Record the Revocation First" in post(manager, notice, **told).content
    copy = {
        "kind": "Copy Sent to the Civil Aviation Authority",
        "on": "2026-11-18",
        "detail": "[Email]",
    }
    assert post(manager, notice, **copy).status_code == 302
    assert services.copy(permit, date(2026, 11, 25), 30).sent_on == TODAY
    revoked = {"kind": "Revoked", "on": "2026-11-18", "detail": "Trim Cable No Longer Secured"}
    assert post(manager, notice, **revoked).status_code == 302
    assert post(manager, notice, **told).status_code == 302
    assert b"Already Recorded" in post(manager, notice, **told).content
    assert services.status(permit, TODAY) == "Revoked"
    assert post(signed_in(sample.reader), notice, **copy).status_code == 403


def test_permits_are_only_for_an_organisation_with_the_privilege(
    sample: Sample, fleet: dict[str, Aircraft]
) -> None:
    """REQ-474. CAO.A.095(d). Without the privilege the page says so and every write is
    refused and logged; another organisation sees nothing of ours."""
    found = conditions(sample, fleet["G-DGHI"])
    stranger = signed_in(sample.stranger)
    assert get(stranger, f"/permits/conditions/{found.id}/").status_code == 404
    assert "[Form 18b Approval Reference]" not in get(stranger, "/permits/").content.decode()
    with as_owner(), working_for(sample.ours.id):
        Organisation.objects.filter(pk=sample.ours.pk).update(
            privileges=[
                Privilege.MAINTENANCE,
                Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT,
                Privilege.AIRWORTHINESS_REVIEW,
            ]
        )
    page = get(signed_in(sample.lucy), "/permits/").content.decode()
    assert "Permit to Fly Privileges, CAO.A.095(d)" in page
    assert "Record Flight Conditions" not in page
    refused = attest(sample, found)
    assert refused.status_code == 403


def test_the_sample_permit_is_added_once(sample: Sample, fleet: dict[str, Aircraft]) -> None:
    """REQ-470, REQ-472. Ours: G-DGHI's ferry permit, issued 18 November 2026, copy sent."""
    from airworthiness_plus.sample import procedures

    assert procedures.add_permits(sample.ours, sample.administrator) == 1
    assert procedures.add_permits(sample.ours, sample.administrator) == 0
    permit = Permit.objects.get()
    assert (permit.reference, permit.valid_to) == ("UK.CAO.[Number]-PTF-0001", date(2026, 11, 30))
    copy = services.copy(permit, TODAY, 30)
    assert (copy.due_on, copy.sent_on) == (date(2026, 11, 21), TODAY)
    assert services.status(permit, date(2026, 11, 30)) == "In Force"
    assert services.status(permit, date(2026, 12, 1)) == "Expired"
