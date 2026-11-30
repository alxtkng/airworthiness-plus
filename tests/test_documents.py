"""Manuals and Procedures, Revisions and the exposition (REQ-540 to REQ-548, REQ-560 to REQ-565).

The Manuals and Procedures, Revisions and Exposition boards, with the
sample of design-system/SampleData.md, Documentation. Today in the sample
is 18 November 2026. AMC1 CAO.A.025, AMC2 CAO.A.025, CAO.A.025 and
CAO.A.105 were read in the UK text on 29 November 2026 (Decisions.md,
Regulation Facts in Use).

By hand: Hangar Rules and Fire Precautions is next reviewed by 12 December
2026, 24 days from 18 November, inside the 30-day lead time, so it is the
one review due. Revision 8 of the exposition and Issue 13 of Company Forms
are the two revisions in progress. Of the 59 chapters, 49 are done by
modules, 4 in the exposition text (A.1, C.6, C.14, D.6) and 6 not yet
(B.11, B.12, C.8, D.2, D.13, E.4).
"""

from datetime import date

import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.urls import get_resolver

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.documentation import exposition, safety_policy, services
from airworthiness_plus.documentation.models import (
    ControlledDocument,
    DocumentRevision,
    Kind,
    Route,
    Stage,
)
from airworthiness_plus.history.models import Event
from airworthiness_plus.history.session import working_for
from airworthiness_plus.interface import navigation
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample import documentation
from tests.support import TODAY, Sample, get, make_sample, page, post, signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def sample(monkeypatch: pytest.MonkeyPatch) -> Sample:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)
    made = make_sample()
    assert documentation.add(made.ours, made.administrator) == 5
    return made


def _document(sample: Sample, title: str) -> ControlledDocument:
    with working_for(sample.ours.id, sample.lucy.id):
        return ControlledDocument.objects.get(title=title)


def cells(body: str) -> list[list[str]]:
    """The rows of every table, as plain text, cell by cell."""
    import re

    rows = []
    for row in re.findall(r"<tr>(.*?)</tr>", body, flags=re.S):
        found = re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)
        if found:
            rows.append([re.sub(r"<[^>]+>", "", cell).strip() for cell in found])
    return rows


# The register


REGISTER = [
    ["Combined Airworthiness Exposition", "Exposition", "Revision 7", "30 October 2026",
     "[Compliance Monitoring Manager]", "30 October 2027", "", "Revision 8, Draft"],
    ["Company Forms", "Forms", "Issue 12", "30 October 2026", "[Compliance Monitoring Manager]",
     "30 October 2027", "", "Issue 13, In Review"],
    ["Hangar Rules and Fire Precautions", "Local Procedure", "Issue 4", "12 March 2026",
     "[Maintenance Manager]", "12 December 2026, 24 Days", "Due Soon", ""],
    ["Human Factors Training Syllabus", "Training", "Issue 2", "6 January 2026",
     "[Compliance Monitoring Manager]", "6 January 2027", "", ""],
    ["Safety Policy and Objectives", "Safety Policy", "Issue 3", "1 June 2026",
     "[Accountable Manager]", "1 June 2027", "", ""],
]  # fmt: skip


def test_the_register_is_the_board(sample: Sample) -> None:
    """REQ-540, REQ-541. Document, type, revision, effective, owner and next review."""
    body = page(signed_in(sample.reader), "/documents/")
    assert cells(body) == REGISTER
    assert "<strong>5</strong> Controlled Documents" in body
    assert "<strong>2</strong> Revisions in Progress" in body
    assert "<strong>1</strong> Review Due in 30 Days" in body
    # Read Only sees no way to add a document; the Continuing Airworthiness Manager does.
    assert "Add a Document" not in body
    assert "Add a Document" in page(signed_in(sample.lucy), "/documents/")


def test_a_review_past_its_day_is_overdue_and_counted(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-541. 12 December 2026 is 5 Days Overdue on 17 December."""
    monkeypatch.setattr(aircraft_services, "today", lambda: date(2026, 12, 17))
    body = page(signed_in(sample.reader), "/documents/")
    assert "12 December 2026, 5 Days Overdue" in body
    assert '<span class="status status-stop">Overdue</span>' in body


def test_a_document_is_entered_with_the_revision_in_force(sample: Sample) -> None:
    """REQ-540. Entered from the page, by the Continuing Airworthiness Manager."""
    client = signed_in(sample.lucy)
    with working_for(sample.ours.id, sample.lucy.id):
        owner = Person.objects.get(full_name="[Maintenance Manager]")
    response = post(
        client,
        "/documents/add/",
        title="Tooling Procedures",
        kind="Local Procedure",
        owner=str(owner.id),
        revision="Issue 1",
        effective_on="2026-11-02",
        route="Internal",
        next_review_on="2027-11-02",
    )
    assert response.status_code == 302
    document = _document(sample, "Tooling Procedures")
    body = page(client, f"/documents/{document.id}/")
    assert "In Force When Entered in the Register" in body
    # The same title twice, and a second exposition, are refused with the reason.
    again = post(
        client,
        "/documents/add/",
        title="tooling procedures",
        kind="Local Procedure",
        owner=str(owner.id),
        revision="Issue 1",
        effective_on="2026-11-02",
        route="Internal",
        next_review_on="2027-11-02",
    )
    assert "A Document of This Title Is Already in the Register" in again.content.decode()
    second = post(
        client,
        "/documents/add/",
        title="Another Exposition",
        kind="Exposition",
        owner=str(owner.id),
        revision="Revision 1",
        effective_on="2026-11-02",
        route="Own Procedure",
        next_review_on="2027-11-02",
    )
    assert "The Organisation Already Has an Exposition" in second.content.decode()


def test_who_may_record_documents(sample: Sample) -> None:
    """REQ-547, REQ-006. Planning and Records and Read Only may not; another organisation
    sees nothing."""
    document = _document(sample, "Company Forms")
    for user in (sample.planner, sample.reader, sample.reviewer):
        assert get(signed_in(user), "/documents/add/").status_code == 403
        assert post(signed_in(user), f"/documents/{document.id}/change/").status_code == 403
    assert get(signed_in(sample.stranger), f"/documents/{document.id}/").status_code == 404
    with working_for(sample.other.id, sample.stranger.id):
        assert not ControlledDocument.objects.exists()
        assert not DocumentRevision.objects.exists()


# Revisions


REVISIONS = [
    ["Combined Airworthiness Exposition", "Revision 8", "A.4 Scope of Work", "Own Procedure",
     "Draft", "16 November 2026", "", ""],
    ["Company Forms", "Issue 13", "Receiving Inspection Record", "Internal", "In Review",
     "10 November 2026", "", ""],
    ["Combined Airworthiness Exposition", "Revision 7",
     "A.10 List of Certifying Staff, A.12 List of Airworthiness Review Staff", "Own Procedure",
     "Issued 30 October 2026", "12 October 2026", "", "6 November 2026"],
    ["Company Forms", "Issue 12", "Work Package Cover Sheet", "Internal",
     "Issued 30 October 2026", "30 October 2026", "", ""],
    ["Safety Policy and Objectives", "Issue 3", "In Force When Entered in the Register",
     "Internal", "Issued 1 June 2026", "1 June 2026", "", ""],
    ["Combined Airworthiness Exposition", "Revision 6",
     "C.3 Components, Equipment, Tools and Material: Supply, Acceptance, Segregation, Storage "
     "and Calibration", "Own Procedure", "Issued 12 March 2026", "12 March 2026", "",
     "20 March 2026"],
    ["Hangar Rules and Fire Precautions", "Issue 4", "Fire Extinguisher Locations", "Internal",
     "Issued 12 March 2026", "12 March 2026", "", ""],
    ["Human Factors Training Syllabus", "Issue 2", "In Force When Entered in the Register",
     "Internal", "Issued 6 January 2026", "6 January 2026", "", ""],
]  # fmt: skip


def test_the_revisions_page_lists_those_in_progress_first(sample: Sample) -> None:
    """REQ-565, REQ-545. Document, revision, changes, route and status."""
    assert cells(page(signed_in(sample.reader), "/revisions/")) == REVISIONS


def test_a_revision_is_drafted_reviewed_and_issued(sample: Sample) -> None:
    """REQ-542, REQ-548. The revision before stays, superseded; the next review moves."""
    document = _document(sample, "Hangar Rules and Fire Precautions")
    client = signed_in(sample.lucy)
    path = f"/documents/{document.id}/"
    assert (
        post(
            client,
            path + "revise/",
            label="Issue 5",
            changes="Hot Work Permit",
            started_on="2026-11-17",
        ).status_code
        == 302
    )
    with working_for(sample.ours.id, sample.lucy.id):
        fifth = DocumentRevision.objects.get(document=document, label="Issue 5")
    # Not issued from a draft.
    refused = post(client, f"/revisions/{fifth.id}/issue/", issued_on="2026-11-18",
                   next_review_on="2027-11-18")  # fmt: skip
    assert "A Revision Is Reviewed Before It Is Issued" in refused.content.decode()
    # A second revision is not started while one is open.
    second = post(client, path + "revise/", label="Issue 6", changes="X", started_on="2026-11-18")
    assert "This Document Already Has a Revision in Progress" in second.content.decode()
    assert post(client, f"/revisions/{fifth.id}/review/").status_code == 302
    # The next review must come after the day it takes effect.
    early = post(client, f"/revisions/{fifth.id}/issue/", issued_on="2026-11-18",
                 next_review_on="2026-11-18")  # fmt: skip
    assert "The Next Review Is After the Day the Revision Takes Effect" in early.content.decode()
    issued = post(client, f"/revisions/{fifth.id}/issue/", issued_on="2026-11-18",
                  next_review_on="2027-11-18")  # fmt: skip
    assert issued.status_code == 302
    with working_for(sample.ours.id, sample.lucy.id):
        document.refresh_from_db()
        assert document.next_review_on == date(2027, 11, 18)
        current = services.current_revision(document)
        assert current is not None and current.label == "Issue 5"
        assert DocumentRevision.objects.get(document=document, label="Issue 4").stage == (
            Stage.ISSUED
        )
    body = page(client, "/documents/")
    assert "Issue 5" in body and "18 November 2026" in body


def test_an_issued_revision_is_never_changed(sample: Sample) -> None:
    """REQ-542. The database refuses, whatever the application sends."""
    document = _document(sample, "Company Forms")
    with working_for(sample.ours.id, sample.lucy.id):
        issued = DocumentRevision.objects.get(document=document, label="Issue 12")
        for change in (
            {"changes": "Something Else"},
            {"stage": Stage.DRAFT, "issued_on": None},
            {"issued_on": date(2026, 10, 31)},
            {"label": "Issue 12A"},
        ):
            with pytest.raises(IntegrityError), transaction.atomic():
                DocumentRevision.objects.filter(pk=issued.pk).update(**change)
        with pytest.raises(IntegrityError), transaction.atomic():
            ControlledDocument.objects.filter(pk=document.pk).update(kind=Kind.EXPOSITION)
        # Two revisions open at once are refused by the database too.
        with pytest.raises(IntegrityError), transaction.atomic():
            DocumentRevision.objects.create(
                organisation=sample.ours,
                document=document,
                label="Issue 14",
                changes="X",
                route=Route.INTERNAL,
                started_on=TODAY,
            )
        with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM documentation_documentrevision WHERE id = %s", [str(issued.pk)]
            )
        entries = Event.of(issued)
        assert entries.count() == 1


def test_the_route_follows_the_document(sample: Sample) -> None:
    """REQ-543, CAO.A.105. The exposition is amended with prior approval or under its own
    procedure; anything else internally."""
    cae = _document(sample, "Combined Airworthiness Exposition")
    forms = _document(sample, "Company Forms")
    with working_for(sample.ours.id, sample.lucy.id):
        services.withdraw_revision(services.open_revision(cae), TODAY)  # type: ignore[arg-type]
        with pytest.raises(services.RefusedError, match="Prior Approval or Under Its Own"):
            services.start_revision(
                cae, label="Revision 9", changes="", route=Route.INTERNAL, started_on=TODAY,
                chapters=["A.4"],
            )  # fmt: skip
        with pytest.raises(services.RefusedError, match="Revised Internally"):
            services.start_revision(
                forms, label="Issue 14", changes="X", route=Route.OWN_PROCEDURE, started_on=TODAY
            )
        with pytest.raises(services.RefusedError, match="Names the Chapters It Changes"):
            services.start_revision(
                cae, label="Revision 9", changes="", route=Route.PRIOR_APPROVAL, started_on=TODAY
            )
        with pytest.raises(services.RefusedError, match=r"Only Chapters of AMC1 CAO\.A\.025"):
            services.start_revision(
                cae, label="Revision 9", changes="", route=Route.PRIOR_APPROVAL,
                started_on=TODAY, chapters=["F.1"],
            )  # fmt: skip
        ninth = services.start_revision(
            cae, label="Revision 9", changes="", route=Route.PRIOR_APPROVAL,
            started_on=date(2026, 11, 17), chapters=["A.7", "A.4"],
        )  # fmt: skip
        assert ninth.chapters == ["A.4", "A.7"]
        assert ninth.changes == "A.4 Scope of Work, A.7 Management Personnel"
        services.put_in_review(ninth)
        with pytest.raises(services.RefusedError, match=r"Needs the Approval .* CAO.A.105\(a\)"):
            services.issue_revision(
                ninth, issued_on=TODAY, next_review_on=date(2027, 11, 18), by=sample.lucy
            )
        with pytest.raises(services.RefusedError, match="Not Approved Before It Was Started"):
            services.record_authority_approval(ninth, date(2026, 11, 16))
        services.record_authority_approval(ninth, TODAY)
        with pytest.raises(services.RefusedError, match="Already Recorded"):
            services.record_authority_approval(ninth, TODAY)
        services.issue_revision(
            ninth, issued_on=TODAY, next_review_on=date(2027, 11, 18), by=sample.lucy
        )
        # A revision with prior approval is not sent afterwards: it was approved before.
        with pytest.raises(services.RefusedError, match="Own Procedure Is Sent"):
            services.record_submission(ninth, TODAY)


def test_an_own_procedure_amendment_is_due_at_the_authority_in_15_days(
    sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-544, CAO.A.105(b). Revision 8 issued 18 November 2026 is sent by 3 December."""
    cae = _document(sample, "Combined Airworthiness Exposition")
    with working_for(sample.ours.id, sample.lucy.id):
        eighth = services.open_revision(cae)
        assert eighth is not None
        services.put_in_review(eighth)
        services.issue_revision(
            eighth, issued_on=TODAY, next_review_on=date(2027, 11, 18), by=sample.lucy
        )
    client = signed_in(sample.lucy)
    body = page(client, "/revisions/")
    assert 'By 3 December 2026 <span class="status status-due">Due Soon</span>' in body
    monkeypatch.setattr(aircraft_services, "today", lambda: date(2026, 12, 4))
    assert '<span class="status status-stop">Overdue</span>' in page(client, "/revisions/")
    assert post(client, f"/revisions/{eighth.id}/sent/", submitted_on="2026-12-04").status_code == (
        302
    )
    again = post(client, f"/revisions/{eighth.id}/sent/", submitted_on="2026-12-04")
    assert "Already Recorded" in again.content.decode()
    assert "4 December 2026" in page(client, "/revisions/")


def test_a_revision_is_withdrawn_and_kept(sample: Sample) -> None:
    """REQ-542. Withdrawn, kept and shown; nothing is deleted."""
    forms = _document(sample, "Company Forms")
    with working_for(sample.ours.id, sample.lucy.id):
        thirteenth = services.open_revision(forms)
        assert thirteenth is not None
    client = signed_in(sample.lucy)
    assert (
        post(client, f"/revisions/{thirteenth.id}/withdraw/", withdrawn_on="2026-11-18").status_code
        == 302
    )
    assert "Withdrawn 18 November 2026" in page(client, "/revisions/")
    with working_for(sample.ours.id, sample.lucy.id):
        assert services.open_revision(forms) is None


def test_the_safety_policy_shows_its_layout(sample: Sample) -> None:
    """REQ-546. The layout of AMC1 145.A.200(a)(2) and AMC1 CAMO.A.200(a)(2), in order."""
    policy = _document(sample, "Safety Policy and Objectives")
    body = page(signed_in(sample.reader), f"/documents/{policy.id}/")
    headings = [section.heading for section in safety_policy.LAYOUT]
    assert headings == [
        "1. Safety Policy Statement",
        "2. Commitments",
        "3. Safety Objectives",
        "4. Endorsement, Communication and Review",
        "5. Signature",
    ]
    for heading in headings:
        assert f"<h3>{heading}</h3>" in body
    references = [point.reference for section in safety_policy.LAYOUT for point in section.points]
    for point in ("(a)(1)", "(a)(2)", "(a)(3)", "(a)(4)", "(b)(1)", "(b)(2)", "(b)(3)",
                  "(b)(4)", "(b)(5)", "(c)", "(d)(1)", "(d)(2)", "(d)(3)", "(d)(4)"):  # fmt: skip
        assert any(point in reference for reference in references), point
    assert "Endorsed by the Accountable Manager" in body
    # Another document shows no layout.
    forms = _document(sample, "Company Forms")
    assert "Safety Policy Layout" not in page(signed_in(sample.reader), f"/documents/{forms.id}/")


# The exposition


def test_the_exposition_has_the_59_chapters_of_amc1_cao_a_025() -> None:
    """REQ-560, REQ-561. 13, 12, 15, 13 and 6 chapters; 49 by module, 4 text, 6 not yet."""
    codes = [chapter.code for chapter in exposition.CHAPTERS]
    expected = (
        [f"A.{n}" for n in range(1, 14)]
        + [f"B.{n}" for n in range(1, 13)]
        + [f"C.{n}" for n in range(1, 16)]
        + [f"D.{n}" for n in range(1, 14)]
        + [f"E.{n}" for n in range(1, 7)]
    )
    assert codes == expected
    totals = exposition.totals()
    installed = sum(
        key in get_resolver().reverse_dict
        for key in (
            "permits",
            "permits",
            "fabricated_parts",
            "equipment_lists",
            "check_flights",
            "record_technical_log_system",
        )
    )
    assert (totals.chapters, totals.by_module, totals.exposition_text, totals.not_yet) == (
        59,
        49 + installed,
        4,
        6 - installed,
    )
    text = [
        chapter.code
        for chapter in exposition.CHAPTERS
        if chapter.done_by == exposition.EXPOSITION_TEXT
    ]
    not_yet = [
        chapter.code for chapter in exposition.CHAPTERS if chapter.done_by == exposition.NOT_YET
    ]
    assert text == ["A.1", "C.6", "C.14", "D.6"]
    assert not_yet == ["B.11", "B.12", "C.8", "D.2", "D.13", "E.4"]
    # As the UK text gives them.
    assert exposition.BY_CODE["A.12"].rules == "CAO.A.025(a)(7); CAO.A.045(d)"
    assert exposition.BY_CODE["B.8"].title == (
        "Maintenance Data and Continuing Airworthiness Management Data"
    )


def test_every_module_named_is_on_the_board() -> None:
    """REQ-561. A chapter names only items or tabs of the sidebar, so a link can be found."""
    known = exposition.known_labels()
    for chapter in exposition.CHAPTERS:
        if chapter.by_module:
            assert set(chapter.done_by) <= known, chapter.code


def test_a_module_becomes_a_link_once_built(monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-561. One line changes for a chapter; the page follows the sidebar."""
    chapter = exposition.Chapter("B.11", "Conformity", "CAO.A.095(d)", ("Maintenance Data",))
    assert exposition.modules(chapter) == [
        exposition.Module("Maintenance Data", "/maintenance-data/")
    ]
    assert exposition.modules(exposition.BY_CODE["B.1"])[0].label == "Compliance Monitoring"
    if "permits" not in get_resolver().reverse_dict:
        assert exposition.modules(exposition.BY_CODE["B.11"]) == []
    assert navigation  # the board is where the address comes from


def test_the_exposition_page_is_the_board(sample: Sample) -> None:
    """REQ-560 to REQ-563. Each part, each chapter, and the revisions of the exposition."""
    body = page(signed_in(sample.reader), "/documents/exposition/")
    rows = cells(body)
    assert rows[0] == ["A.1", "Statement by the Accountable Manager", "Exposition Text",
                       "CAO.A.025(a)(1); CAO.A.035(a)"]  # fmt: skip
    assert ["B.8", "Maintenance Data and Continuing Airworthiness Management Data",
            "Maintenance Data", "CAO.A.055(a); CAO.A.080"] in rows  # fmt: skip
    expected_permits = (
        "Permits to Fly"
        if "permits" in get_resolver().reverse_dict
        else "Not Yet in Airworthiness+"
    )
    assert ["B.11", "Conformity with Approved Flight Conditions", expected_permits,
            "CAO.A.095(d)"] in rows  # fmt: skip
    assert [
        "B.1",
        "Quality or Organisational Review System",
        "Compliance Monitoring"
        if exposition.modules(exposition.BY_CODE["B.1"])[0].url
        else "Compliance Monitoring, Page Not Yet Built",
        "CAO.A.100(a)/(b)/(d)/(e)/(f)",
    ] in rows
    log_label = (
        "Aircraft Technical Log, Select an Aircraft"
        if "record_technical_log_system" in get_resolver().reverse_dict
        else "Not Yet in Airworthiness+"
    )
    assert ["E.4", "Aircraft Technical Log System, If Applicable", log_label,
            "None Given"] in rows  # fmt: skip
    assert '<a href="/maintenance-data/">Maintenance Data</a>' in body
    assert "<strong>59</strong> Procedures" in body
    assert f"<strong>{exposition.totals().not_yet}</strong> Not Yet in Airworthiness+" in body
    assert "Revision 7, Current From 30 October 2026" in body
    for heading in exposition.PARTS.values():
        assert f"<h2>{heading}</h2>" in body
    history = rows[59:]
    assert [row[0] for row in history] == ["Revision 8", "Revision 7", "Revision 6"]


def test_an_organisation_without_part_cao_is_told_the_layout_is_part_caos(sample: Sample) -> None:
    """REQ-564. The second sample holds Part-CAMO and Part-145, and no exposition is entered."""
    from airworthiness_plus.sample import second
    from tests.conftest import as_owner
    from tests.test_second_organisation import PASSWORD, user_named

    with as_owner():
        second.seed(PASSWORD)
    # Its Administrator has a first password still to change: read as its Read Only user.
    reader = user_named("reader@second-organisation.example")
    body = page(signed_in(reader), "/documents/exposition/")
    assert "The Layouts for a Part-CAMO, CAP 2153, and a Part-145, CAP 2375" in body
    assert "The Exposition Is Not in the Register of Controlled Documents" in body
    # The first organisation, a Part-CAO, is not told so.
    assert "CAP 2153" not in page(signed_in(sample.reader), "/documents/exposition/")


def test_review_forms_offer_unique_controls_and_the_next_review(sample: Sample) -> None:
    from html.parser import HTMLParser

    class Identifiers(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.ids: list[str] = []

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            value = dict(attrs).get("id")
            if value:
                self.ids.append(value)

    document = _document(sample, "Company Forms")
    body = page(signed_in(sample.lucy), f"/documents/{document.id}/")
    parsed = Identifiers()
    parsed.feed(body)
    assert len(parsed.ids) == len(set(parsed.ids))
    assert "2027-11-18" in body


def test_repeated_transition_shows_its_reason(sample: Sample) -> None:
    with working_for(sample.ours.id, sample.lucy.id):
        revision = DocumentRevision.objects.get(label="Revision 8")
    client = signed_in(sample.lucy)
    address = f"/revisions/{revision.id}/review/"
    assert post(client, address).status_code == 302
    assert post(client, address).status_code == 200


def test_exposition_links_current_non_cao_approval_procedures_when_available(
    sample: Sample,
) -> None:
    from django.test import override_settings
    from django.urls import path

    from airworthiness_plus import urls
    from airworthiness_plus.documentation import views
    from airworthiness_plus.sample import second
    from tests.conftest import as_owner
    from tests.test_second_organisation import PASSWORD, user_named

    with as_owner():
        second.seed(PASSWORD)
    reader = signed_in(user_named("reader@second-organisation.example"))
    target = "/documentation/procedures-by-approval/"
    assert target not in page(reader, "/documents/exposition/")

    class Integrated:
        urlpatterns = (
            *urls.urlpatterns,
            path(target[1:], views.exposition_page, name="procedures_by_approval"),
        )

    with override_settings(ROOT_URLCONF=Integrated):
        assert f'href="{target}"' in page(reader, "/documents/exposition/")
        assert target not in page(signed_in(sample.reader), "/documents/exposition/")


def test_exposition_reveals_only_installed_phase_four_procedures(sample: Sample) -> None:
    from django.test import override_settings
    from django.urls import path

    from airworthiness_plus import urls
    from airworthiness_plus.documentation import views

    names = (
        "permits",
        "fabricated_parts",
        "equipment_lists",
        "check_flights",
        "record_technical_log_system",
    )

    class Integrated:
        urlpatterns = (
            *urls.urlpatterns,
            *(path(f"procedures/{name}/", views.exposition_page, name=name) for name in names),
        )

    with override_settings(ROOT_URLCONF=Integrated):
        content = page(signed_in(sample.reader), "/documents/exposition/")
        assert content.count('href="/procedures/permits/"') == 2
        for name in names[1:4]:
            assert f'href="/procedures/{name}/"' in content
        assert 'href="/">Aircraft Technical Log, Select an Aircraft' in content
        assert "<strong>55</strong> Done by Modules" in content
        assert "<strong>0</strong> Not Yet in Airworthiness+" in content
