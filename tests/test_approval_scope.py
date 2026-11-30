"""Approval and Scope: the certificate, privileges and scope of work (REQ-680 to REQ-684).

The Approval and Scope board (``canvas/Approval.dc.html``), with the sample
of design-system/SampleData.md, Organisation and Second Organisation.
Read in the Civil Aviation Authority's text of UK Regulation (EU) No
1321/2014, fifth edition, amendment 2, September 2026, on 29 November 2026:

- CAO.A.020(b), CAO.B.050: the certificate of a Part-CAO is CAA Form 3-CAO;
  CAO.A.110(a): "An approval shall be issued for an unlimited duration".
- CAMO.B.310(e)(1), (g): CAA Form 14, "issued for an unlimited duration".
- 145.B.310(e)(1), (g): CAA Form 3-145, "issued for an unlimited duration".
- CAO.A.095(a) to (d); CAMO.A.125(d) to (f); 145.A.75(a) to (f): the
  privileges. CAMO.A.125(d)(3) "as listed on the certificate", (e) and (f)
  "may additionally be approved", and 145.A.75(f) "if specifically
  approved" are recorded; the rest come with the approval.

By hand, from the board: the sample Part-CAO holds all four privileges, 4 of
4. The second sample's Part-CAMO holds none of its three recorded
privileges, so 3 of its 6; its Part-145 holds 5 of 6.
"""

import uuid
from datetime import date

import pytest
from django.db import IntegrityError, ProgrammingError, transaction

from airworthiness_plus.accounts.models import AccessEntry, User
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.organisations import approvals, scope
from airworthiness_plus.organisations.models import (
    Approval,
    ApprovalPrivilege,
    ApprovalType,
    Organisation,
    Privilege,
    ScopeLine,
)
from airworthiness_plus.sample import organisation as organisation_sample
from airworthiness_plus.sample import second
from tests.conftest import as_owner
from tests.support import Sample, get, page, post, signed_in

pytestmark = pytest.mark.django_db

PASSWORD = "a second horse battery staple 2026"  # noqa: S105  # pragma: allowlist secret


@pytest.fixture
def scoped(sample: Sample) -> Sample:
    """The sample organisation with the scope of work of the board."""
    assert organisation_sample.add(sample.ours, sample.administrator) == 5
    return sample


@pytest.fixture
def second_organisation() -> Organisation:
    with as_owner():
        return second.seed(PASSWORD)


def second_administrator(organisation: Organisation) -> User:
    """The second sample's Administrator, with the first password already changed."""
    with as_owner(), working_for(organisation.id):
        found = User.objects.get(username=second.ADMINISTRATOR)
    with working_for(organisation.id, found.id):
        User.objects.filter(pk=found.pk).update(password_must_change=False)
        found.refresh_from_db()
    user: User = found
    return user


def administrator_of(organisation_id: object) -> uuid.UUID:
    """The Administrator of either sample organisation, to work as."""
    with as_owner(), working_for(organisation_id):  # type: ignore[arg-type]
        found = User.objects.filter(roles__contains=["Administrator"]).order_by("username").first()
    assert found is not None
    identifier: uuid.UUID = found.id
    return identifier


def approval_of(organisation: Organisation, kind: str) -> Approval:
    with working_for(organisation.id):
        return Approval.objects.get(approval=kind)


def row(*cells: str) -> str:
    return "".join(f"<td>{cell}</td>" for cell in cells)


# The certificate and its privileges (REQ-680, REQ-681)


def test_the_part_cao_certificate_is_as_the_board_gives_it(scoped: Sample) -> None:
    """REQ-680, REQ-681. CAA Form 3-CAO, unlimited duration, 4 of 4 privileges held."""
    body = page(signed_in(scoped.reader), "/organisation/")
    assert "<h2>Part-CAO, UK.CAO.[Number]</h2>" in body
    assert "<dt>Certificate</dt><dd>CAA Form 3-CAO</dd>" in body
    assert "<dt>Duration</dt><dd>Unlimited, CAO.A.110(a)</dd>" in body
    assert "<dt>Privileges Held</dt><dd>4 of 4</dd>" in body
    for name, point in (
        ("Maintenance", "CAO.A.095(a)"),
        ("Continuing Airworthiness Management", "CAO.A.095(b)"),
        ("Airworthiness Review", "CAO.A.095(c)"),
        ("Permit to Fly", "CAO.A.095(d)"),
    ):
        assert row(name, point, "Yes", "As Approved and Recorded") in body


def test_a_privilege_not_held_is_shown_as_not_held(scoped: Sample) -> None:
    """REQ-681. CAO.A.095(e): a Part-CAO may be approved for one or more privileges."""
    with working_for(scoped.ours.id, scoped.administrator.id):
        Organisation.objects.filter(pk=scoped.ours.pk).update(
            privileges=[Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT]
        )
    body = page(signed_in(scoped.reader), "/organisation/")
    assert "<dt>Privileges Held</dt><dd>1 of 4</dd>" in body
    assert row("Maintenance", "CAO.A.095(a)", "No", "As Approved and Recorded") in body


def test_the_scope_of_work_is_the_boards_table(scoped: Sample) -> None:
    """REQ-683. SampleData.md, Organisation: the five lines of the board, in its order."""
    body = page(signed_in(scoped.reader), "/organisation/")
    assert "Exact Limits in Exposition Chapter A.4, Appendix I to Part-CAO, AMC1 CAO.A.025" in body
    lines = [
        row(
            "Aircraft",
            "Aeroplanes, 2,730 Kilograms Maximum Take-Off Mass or Less",
            "Yes",
            "Yes",
            "Yes",
        ),
        row("Aircraft", "Sailplanes and Powered Sailplanes", "No", "Yes", "Yes"),
        row(
            "Engines",
            "Piston Engines, Lycoming and Continental",
            "Yes",
            "Not Applicable",
            "Not Applicable",
        ),
        row("Components", "C14 Landing Gear", "Yes", "Not Applicable", "Not Applicable"),
        row("Components", "C16 Propellers", "Yes", "Not Applicable", "Not Applicable"),
    ]
    places = [body.index(line) for line in lines]
    assert places == sorted(places)


def test_the_second_organisations_certificates_name_their_forms(
    second_organisation: Organisation,
) -> None:
    """REQ-680 to REQ-683. CAMO.B.310(e)(1), (g); 145.B.310(e)(1), (g); SampleData.md."""
    body = page(signed_in(second_administrator(second_organisation)), "/organisation/")
    assert "<h2>Part-CAMO, UK.CAMO.[Number]</h2>" in body
    assert "<dt>Certificate</dt><dd>CAA Form 14</dd>" in body
    assert "<dt>Duration</dt><dd>Unlimited, CAMO.B.310(g)</dd>" in body
    assert "<dt>Privileges Held</dt><dd>3 of 6</dd>" in body
    assert row("Continuing Airworthiness Management", "CAMO.A.125(d)(1)", "Yes") in body
    assert row("Airworthiness Review", "CAMO.A.125(e)", "No", "As Approved and Recorded") in body
    assert "<h2>Part-145, UK.145.[Number]</h2>" in body
    assert "<dt>Certificate</dt><dd>CAA Form 3-145</dd>" in body
    assert "<dt>Duration</dt><dd>Unlimited, 145.B.310(g)</dd>" in body
    assert "<dt>Privileges Held</dt><dd>5 of 6</dd>" in body
    assert (
        row("Certificates of Release to Service", "145.A.75(e)", "Yes", "With the Approval") in body
    )
    assert (
        row(
            "Aircraft",
            "Aeroplanes, 2,730 Kilograms Maximum Take-Off Mass or Less",
            "Not Applicable",
            "Yes",
            "No",
        )
        in body
    )
    assert (
        row(
            "Aircraft",
            "A2 Aeroplanes of 5,700 Kilograms Maximum Take-Off Mass and Below",
            "Yes",
            "Not Applicable",
            "No",
        )
        in body
    )


# Privileges of a Part-CAMO or a Part-145 (REQ-682)


def test_the_administrator_records_the_privileges_of_a_part_camo(
    second_organisation: Organisation,
) -> None:
    """REQ-682. CAMO.A.125(e), (f): may additionally be approved. In the history."""
    administrator = signed_in(second_administrator(second_organisation))
    camo = approval_of(second_organisation, ApprovalType.PART_CAMO)
    path = f"/organisation/approvals/{camo.id}/privileges/"
    sent = administrator.post(
        path,
        {"privileges": [ApprovalPrivilege.PERMIT_TO_FLY, ApprovalPrivilege.AIRWORTHINESS_REVIEW]},
        secure=True,
    )
    assert sent.status_code == 302
    camo = approval_of(second_organisation, ApprovalType.PART_CAMO)
    assert camo.privileges == [
        ApprovalPrivilege.AIRWORTHINESS_REVIEW,
        ApprovalPrivilege.PERMIT_TO_FLY,
    ]
    with working_for(second_organisation.id):
        entry = Event.of(camo).last()
    assert entry is not None
    assert entry.changed == ["privileges"]
    body = page(administrator, "/organisation/")
    assert "<dt>Privileges Held</dt><dd>5 of 6</dd>" in body

    refused = administrator.post(
        path, {"privileges": [ApprovalPrivilege.PERMIT_TO_FLY]}, secure=True
    )
    assert refused.status_code == 200
    assert "Permit to Fly Is for an Approval Holding Airworthiness Review, CAMO.A.125(f)" in (
        refused.content.decode()
    )


def test_the_database_holds_each_approval_to_its_own_privileges(
    sample: Sample, second_organisation: Organisation
) -> None:
    """REQ-682. Held below the service, for the application as for anyone."""
    camo = approval_of(second_organisation, ApprovalType.PART_CAMO)
    part_145 = approval_of(second_organisation, ApprovalType.PART_145)
    cao = approval_of(sample.ours, ApprovalType.PART_CAO)
    for approval, privileges, rule in (
        (camo, [ApprovalPrivilege.PERMIT_TO_FLY], "approval_permit_to_fly_needs_review"),
        (part_145, [ApprovalPrivilege.LIMITED_TASKS], "approval_privileges_are_those"),
        (cao, [ApprovalPrivilege.AIRWORTHINESS_REVIEW], "approval_privileges_are_those"),
    ):
        with (
            working_for(approval.organisation_id, administrator_of(approval.organisation_id)),
            pytest.raises(IntegrityError, match=rule),
            transaction.atomic(),
        ):
            Approval.objects.filter(pk=approval.pk).update(privileges=privileges)


def test_the_privileges_of_a_part_cao_are_not_changed_on_the_page(sample: Sample) -> None:
    """REQ-682. They are set when the organisation is set up (REQ-200)."""
    cao = approval_of(sample.ours, ApprovalType.PART_CAO)
    with working_for(sample.ours.id, sample.administrator.id), pytest.raises(scope.RefusedError):
        scope.set_privileges(cao, [])
    response = post(
        signed_in(sample.administrator), f"/organisation/approvals/{cao.id}/privileges/"
    )
    assert response.status_code == 200
    assert "The Privileges of a Part-CAO Are Set by Airworthiness Limited" in (
        response.content.decode()
    )


def test_a_privilege_a_line_relies_on_is_not_taken_away(
    second_organisation: Organisation,
) -> None:
    """REQ-682, REQ-683. Review within the scope needs the privilege, CAMO.A.125(e)."""
    camo = approval_of(second_organisation, ApprovalType.PART_CAMO)
    with working_for(second_organisation.id, second_administrator(second_organisation).id):
        with pytest.raises(scope.RefusedError, match="Only With the Airworthiness Review"):
            scope.add_line(
                camo,
                scope_class="Aircraft",
                rating="Sailplanes and Powered Sailplanes",
                maintenance="Not Applicable",
                management="Yes",
                review="Yes",
            )
        scope.set_privileges(camo, [ApprovalPrivilege.AIRWORTHINESS_REVIEW])
        line = scope.add_line(
            camo,
            scope_class="Aircraft",
            rating="Sailplanes and Powered Sailplanes",
            maintenance="Not Applicable",
            management="Yes",
            review="Yes",
        )
        with pytest.raises(scope.RefusedError, match="Remove the Line From the Scope First"):
            scope.set_privileges(camo, [])
        scope.remove_line(line, on=date(2026, 11, 18))
        assert scope.set_privileges(camo, []).privileges == []


# The scope of work (REQ-683, REQ-684)


def test_each_column_applies_as_the_approval_and_the_class_say(
    sample: Sample, second_organisation: Organisation
) -> None:
    """REQ-683. A Part-CAMO does not maintain, a Part-145 does not manage; review is of aircraft."""
    cao = approval_of(sample.ours, ApprovalType.PART_CAO)
    camo = approval_of(second_organisation, ApprovalType.PART_CAMO)
    part_145 = approval_of(second_organisation, ApprovalType.PART_145)
    refused = (
        (cao, "Engines", "Yes", "Yes", "Not Applicable", "Management Is Not Applicable"),
        (cao, "Aircraft", "Yes", "Not Applicable", "Yes", "Say Whether Management"),
        (camo, "Aircraft", "Yes", "Yes", "No", "Maintenance Is Not Applicable"),
        (camo, "Engines", "Not Applicable", "Not Applicable", "Not Applicable", "Not a Class"),
        (camo, "Aircraft", "Not Applicable", "No", "No", "Is of Aircraft It Manages"),
        (part_145, "Aircraft", "Yes", "No", "No", "Management Is Not Applicable"),
        (part_145, "Aircraft", "Yes", "Not Applicable", "Yes", "Only With the Airworthiness"),
    )
    for approval, kind, maintenance, management, review, reason in refused:
        with (
            working_for(approval.organisation_id, administrator_of(approval.organisation_id)),
            pytest.raises(scope.RefusedError, match=reason),
        ):
            scope.add_line(
                approval,
                scope_class=kind,
                rating="[Rating]",
                maintenance=maintenance,
                management=management,
                review=review,
            )


def test_the_database_holds_a_line_to_its_approval_and_privileges(
    sample: Sample, second_organisation: Organisation
) -> None:
    """REQ-683. A fault in the application cannot record a line the approval does not allow."""
    camo = approval_of(second_organisation, ApprovalType.PART_CAMO)
    cao = approval_of(sample.ours, ApprovalType.PART_CAO)
    with working_for(sample.ours.id, sample.administrator.id):
        Organisation.objects.filter(pk=sample.ours.pk).update(
            privileges=[Privilege.CONTINUING_AIRWORTHINESS_MANAGEMENT]
        )
    for approval, values, rule in (
        (camo, {"maintenance": True, "management": True, "review": False}, "Part-CAMO"),
        (camo, {"management": True, "review": True}, "airworthiness review privilege"),
        (cao, {"maintenance": True, "management": True, "review": False}, "CAO.A.095"),
        (cao, {"maintenance": False, "management": None, "review": None}, "Part-CAO scope"),
    ):
        with (
            working_for(approval.organisation_id, administrator_of(approval.organisation_id)),
            pytest.raises(IntegrityError, match=rule),
            transaction.atomic(),
        ):
            ScopeLine.objects.create(
                organisation_id=approval.organisation_id,
                approval=approval,
                scope_class="Aircraft",
                rating="[Rating]",
                **values,
            )
    with (
        working_for(cao.organisation_id, administrator_of(cao.organisation_id)),
        pytest.raises(IntegrityError, match="Part-CAO scope is of maintenance, management"),
        transaction.atomic(),
    ):
        ScopeLine.objects.create(
            organisation_id=cao.organisation_id,
            approval=cao,
            scope_class="Engines",
            rating="[Rating]",
            maintenance=False,
            management=False,
        )


def test_the_administrator_adds_a_line_and_removes_it_and_it_stays(scoped: Sample) -> None:
    """REQ-683, REQ-684. Nothing is deleted: a removed line is kept with its day."""
    administrator = signed_in(scoped.administrator)
    cao = approval_of(scoped.ours, ApprovalType.PART_CAO)
    added = post(
        administrator,
        "/organisation/scope/add/",
        approval=str(cao.id),
        scope_class="Components",
        rating="C3 Communications and Navigation",
        limitation="[Limitation]",
        maintenance="Yes",
        management="Not Applicable",
        review="Not Applicable",
        in_scope_from="2026-11-09",
    )
    assert added.status_code == 302
    with working_for(scoped.ours.id, scoped.reader.id):
        line = ScopeLine.objects.get(rating="C3 Communications and Navigation")
    body = page(administrator, "/organisation/")
    assert "<td>[Limitation]</td><td>9 November 2026</td>" in body

    removed = post(administrator, f"/organisation/scope/{line.id}/remove/", on="2026-11-18")
    assert removed.status_code == 302
    body = page(administrator, "/organisation/")
    assert "<h4>Removed From the Scope of Part-CAO</h4>" in body
    assert row("Components", "C3 Communications and Navigation", "18 November 2026") in body
    again = post(administrator, f"/organisation/scope/{line.id}/remove/", on="2026-11-18")
    assert "This Line Has Already Been Removed From the Scope" in again.content.decode()
    with working_for(scoped.ours.id, scoped.reader.id):
        assert ScopeLine.objects.filter(pk=line.pk).exists()
        assert [entry.action for entry in Event.of(line)] == ["Created", "Changed"]


def test_what_a_line_says_is_never_altered_and_it_is_removed_once(scoped: Sample) -> None:
    """REQ-684. Held by the database, for the application as for anyone."""
    with working_for(scoped.ours.id, scoped.administrator.id):
        line = ScopeLine.objects.filter(rating="C16 Propellers").get()
        with pytest.raises(IntegrityError, match="never altered"), transaction.atomic():
            ScopeLine.objects.filter(pk=line.pk).update(rating="C16 Propellers and Spinners")
        with pytest.raises(scope.RefusedError, match="Not After Today"):
            scope.remove_line(line, on=date(2999, 1, 1))
        ScopeLine.objects.filter(pk=line.pk).update(removed_on=date(2026, 11, 1))
        with (
            pytest.raises(IntegrityError, match="removed from the scope of work once"),
            transaction.atomic(),
        ):
            ScopeLine.objects.filter(pk=line.pk).update(removed_on=date(2026, 11, 2))


def test_a_line_that_does_not_agree_is_refused_on_the_page(scoped: Sample) -> None:
    """REQ-683. The reason is shown; nothing is recorded."""
    cao = approval_of(scoped.ours, ApprovalType.PART_CAO)
    refused = post(
        signed_in(scoped.administrator),
        "/organisation/scope/add/",
        approval=str(cao.id),
        scope_class="Engines",
        rating="Rotax 912 Series",
        maintenance="Yes",
        management="Yes",
        review="Not Applicable",
    )
    assert refused.status_code == 200
    assert "Management Is Not Applicable to This Line" in refused.content.decode()
    with working_for(scoped.ours.id, scoped.reader.id):
        assert not ScopeLine.objects.filter(rating="Rotax 912 Series").exists()


# Who may, and another organisation (REQ-006, REQ-003)


@pytest.mark.parametrize("role", ["lucy", "planner", "reviewer", "reader"])
def test_only_the_administrator_changes_the_approval_and_scope(scoped: Sample, role: str) -> None:
    """REQ-006. Change Organisation Record. Refused to the others, and logged; no form shown."""
    client = signed_in(getattr(scoped, role))
    cao = approval_of(scoped.ours, ApprovalType.PART_CAO)
    with working_for(scoped.ours.id, scoped.reader.id):
        line = ScopeLine.objects.first()
    assert line is not None
    paths = (
        f"/organisation/approvals/{cao.id}/privileges/",
        "/organisation/scope/add/",
        f"/organisation/scope/{line.id}/remove/",
    )
    for path in paths:
        assert post(client, path, on="2026-11-18").status_code == 403, path
    body = page(client, "/organisation/")
    assert "Add to the Scope of Work" not in body
    assert "Remove C16 Propellers From the Scope" not in body
    with as_owner():
        assert AccessEntry.objects.filter(
            kind="Action Refused", detail="Change Organisation Record"
        ).count() == len(paths)


def test_another_organisations_approval_and_scope_are_not_seen_or_changed(
    scoped: Sample,
) -> None:
    """REQ-003. Row-level security: another organisation's records are not found."""
    stranger = signed_in(scoped.stranger)
    cao = approval_of(scoped.ours, ApprovalType.PART_CAO)
    with working_for(scoped.ours.id, scoped.reader.id):
        line = ScopeLine.objects.first()
    assert line is not None
    assert "C16 Propellers" not in page(stranger, "/organisation/")
    assert (
        post(stranger, f"/organisation/scope/{line.id}/remove/", on="2026-11-18").status_code == 404
    )
    assert post(stranger, f"/organisation/approvals/{cao.id}/privileges/").status_code == 404
    with working_for(scoped.other.id, scoped.stranger.id):
        theirs = Approval.objects.get()
        with pytest.raises(ProgrammingError, match="its own organisation"), transaction.atomic():
            ScopeLine.objects.create(
                organisation_id=scoped.other.id,
                approval_id=cao.id,
                scope_class="Components",
                rating="[Rating]",
                maintenance=True,
            )
    assert theirs.organisation_id == scoped.other.id


def test_the_sample_is_added_once(scoped: Sample) -> None:
    """REQ-684. A line is never deleted, so an organisation holding one is taken as done."""
    assert organisation_sample.add(scoped.ours, scoped.administrator) == 0
    with working_for(scoped.ours.id, scoped.reader.id):
        assert ScopeLine.objects.count() == 5
        assert approvals.types_held(scoped.ours) == {"Part-CAO"}


def test_the_page_needs_sign_in(sample: Sample) -> None:
    """REQ-005. Not signed in, the page and its actions send the browser to sign in."""
    from django.test import Client

    assert get(Client(), "/organisation/").status_code == 302
    assert post(Client(), "/organisation/scope/add/").status_code in (302, 403)
