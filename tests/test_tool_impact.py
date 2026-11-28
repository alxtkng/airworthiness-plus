"""Acceptance of evidence-led calibration lookback and signed case closure."""

from typing import Never
from uuid import uuid4

import pytest
from django.test import Client

from airworthiness_plus.history.session import working_for
from airworthiness_plus.people.models import Person
from airworthiness_plus.tooling.calibration_models import ToolImpactCase
from tests.support import Sample, get, post, signed_in
from tests.test_calibration import (
    certificate,
    complete_results,
    create_custody,
    order_for,
    point,
    records,  # noqa: F401
    submitted,
)
from tests.test_tool_custody import grant

pytestmark = pytest.mark.django_db
Investigation = tuple[Client, str, str, Person]


@pytest.fixture
def investigation(sample: Sample, records: tuple[Client, str, str]) -> Investigation:  # noqa: F811
    writer, tool, _ = records
    order = order_for(records)
    create_custody(writer, order)
    point(writer, certificate(writer, order))
    with working_for(sample.ours.pk, sample.lucy.pk):
        case = ToolImpactCase.objects.get()
        person = Person.objects.get(user=sample.lucy)
    grant(signed_in(sample.administrator), person, "ImpactReview")
    return writer, tool, f"/tools/impact/{case.pk}/", person


def search_fields() -> dict[str, str]:
    return {
        "starts_on": "2025-11-12",
        "ends_on": "2026-11-14",
        "known_good": "Fictitious signed measurement from the prior episode",
        "removed": "Despatched 12 November; review continues through discovery",
        "sources": "Issue record, work cards and workshop worksheets",
        "rationale": "Include the disputed claimed use after recorded despatch.",
    }


def test_lookback_keeps_boundary_claims_and_retries_without_duplicates(
    investigation: Investigation,
) -> None:
    writer, tool, case, _ = investigation
    for when, label in (
        ("2025-11-12", "Start boundary claim"),
        ("2026-11-14", "End boundary claim"),
        ("2026-11-15", "Outside the window"),
    ):
        submitted(
            writer,
            tool + "claim/",
            occurred_on=when,
            claim=label,
            attributed_to="Fictitious engineer",
            subject="Fictitious aircraft",
            source="Fictitious worksheet",
            gaps="The usage log is incomplete.",
        )
    token = str(uuid4())
    first = submitted(writer, case + "search/", request_id=token, **search_fields())
    assert first == submitted(writer, case + "search/", request_id=token, **search_fields())
    submitted(writer, case + "search/", **search_fields())
    page = get(writer, case).content
    assert page.count(b"Start boundary claim") == 1
    assert page.count(b"End boundary claim") == 1
    assert b"Outside the window" not in page
    assert b"14 November 2026" in page
    refused = post(
        writer,
        case + "search/",
        request_id=str(uuid4()),
        **{
            **search_fields(),
            "starts_on": "2026-01-01",
        },
    )
    assert b"must cover the previous search" in refused.content


def test_case_cannot_close_with_unresolved_coverage_or_without_closure_delegation(
    investigation: Investigation, sample: Sample
) -> None:
    writer, _, case, person = investigation
    submitted(writer, case + "search/", **search_fields())
    gap = submitted(
        writer,
        case + "candidate/",
        kind="Coverage gap",
        occurred_on="2026-11-12",
        period_end="2026-11-14",
        subject="Missing workshop ledger",
        source="Workshop index",
        evidence="No ledger entry reconciles late use.",
    )
    closure = dict(evidence="Scope and follow-up reviewed against the signed investigation")
    denied = post(writer, case + "close/", request_id=str(uuid4()), **closure)
    assert b"needs a current tooling delegation" in denied.content
    grant(signed_in(sample.administrator), person, "ImpactClose")
    denied = post(writer, case + "close/", request_id=str(uuid4()), **closure)
    assert b"unresolved candidate" in denied.content
    submitted(
        writer,
        gap + "disposition/",
        outcome="Gap resolved",
        evidence="Recovered the dated ledger with two non-overlapping custody entries",
    )
    token = str(uuid4())
    assert submitted(writer, case + "close/", request_id=token, **closure) == submitted(
        writer, case + "close/", request_id=token, **closure
    )
    assert b"Closed" in get(writer, case).content
    submitted(writer, case + "reopen/", evidence="Signed late claim needs examination")
    assert b"Reopened" in get(writer, case).content
    assert b"Closed" in get(writer, case).content


def test_no_effect_needs_independent_calibration_and_full_uncertainty_interval(
    investigation: Investigation, sample: Sample
) -> None:
    from decimal import Decimal

    from airworthiness_plus.tooling.calibration_models import CalibrationReinstatement
    from tests.test_tooling import basis, register

    writer, _, case, _ = investigation
    submitted(writer, case + "search/", **{**search_fields(), "ends_on": "2026-11-18"})
    candidate = submitted(
        writer,
        case + "candidate/",
        kind="External record",
        occurred_on="2026-11-18",
        subject="Fictitious axle nut",
        source="Signed work slip",
        evidence="Use reported at 30 Nm",
    )
    disposition = dict(
        outcome="No effect", evidence="Fictitious signed contemporaneous observation"
    )
    response = post(writer, candidate + "disposition/", request_id=str(uuid4()), **disposition)
    assert b"independently calibrated reference" in response.content

    with working_for(sample.ours.pk, sample.lucy.pk):
        provider_id = ToolImpactCase.objects.get().order.provider_id
    for asset, start, end in [("NARROW-REF", 20, 20), ("WIDE-REF", 30, 30)]:
        tool = register(writer, asset, "Independent test reference", serial=asset)
        basis(writer, tool, "Calibration", "6")
        order = submitted(
            writer,
            tool + "calibration/",
            provider=str(provider_id),
            reference=asset,
            measurement="Torque",
            unit="Nm",
            range_from=str(start),
            range_to=str(end),
            points=str(start),
            configuration="Clockwise",
            error_limit="4",
            error_unit="Percent",
            limits_source="Test instruction",
            uncertainty_required="on",
        )
        create_custody(writer, order)
        cert = certificate(writer, order, serial=asset)
        for phase in ("As found", "As left"):
            point(
                writer,
                cert,
                phase=phase,
                reference_value=str(start),
                measured_value=str(Decimal(start) * Decimal("1.01")),
                error="1",
                statement="Conforming",
            )
        submitted(writer, cert + "decision/", outcome="Accepted", reason="Supported calibration")
        submitted(
            writer, order + "reinstate/", evidence="Verified control for independent measurement"
        )

    with working_for(sample.ours.pk, sample.lucy.pk):
        references = dict(
            CalibrationReinstatement.objects.values_list(
                "decision__certificate__order__reference", "id"
            )
        )
    evidence = dict(
        **disposition,
        instruction="Fictitious axle procedure revision 3",
        method="Independent direct check",
        configuration="Clockwise",
        setting="30",
        rule="Full uncertainty interval within limits, k=2",
        measured_on="2026-11-18",
        minimum="29",
        maximum="31",
        measured="30",
        uncertainty="0.2",
        unit="Nm",
    )
    narrow = post(
        writer,
        candidate + "disposition/",
        request_id=str(uuid4()),
        **evidence,
        reference_tool=str(references["NARROW-REF"]),
    )
    assert b"calibration covering the measurement" in narrow.content
    wide = {"reference_tool": str(references["WIDE-REF"])}
    unsafe = post(
        writer,
        candidate + "disposition/",
        request_id=str(uuid4()),
        **{**evidence, **wide, "uncertainty": "1.2"},
    )
    assert b"expanded uncertainty must fit" in unsafe.content
    submitted(writer, candidate + "disposition/", **evidence, **wide)
    assert b"No effect" in get(writer, case).content


def test_affected_work_routes_and_database_keep_parents_scoped(
    investigation: Investigation, sample: Sample
) -> None:
    from django.db import DatabaseError, transaction

    from airworthiness_plus.tooling.impact_models import ImpactCandidate, ImpactSearch

    writer, _, case, _ = investigation
    submitted(writer, case + "search/", **search_fields())
    target = submitted(
        writer,
        case + "candidate/",
        kind="Coverage gap",
        occurred_on="2026-11-12",
        period_end="2026-11-14",
        subject="Fictitious gap",
        source="Workshop index",
        evidence="Known missing sheets.",
    )
    assert get(signed_in(sample.stranger), case).status_code == 404
    assert get(signed_in(sample.reader), target + "disposition/").status_code == 403
    fake_parent = case.replace(case.rstrip("/").split("/")[-1], str(uuid4()))
    assert get(writer, target.replace(case, fake_parent) + "disposition/").status_code == 404
    with working_for(sample.ours.pk, sample.lucy.pk):
        candidate = ImpactCandidate.objects.get()
        search = ImpactSearch.objects.get()
        with pytest.raises(DatabaseError), transaction.atomic():
            ImpactCandidate.objects.filter(pk=candidate.pk).update(
                evidence="Rewrite earlier evidence"
            )
        with pytest.raises(DatabaseError), transaction.atomic():
            ImpactCandidate.objects.create(
                organisation=sample.other,
                case=candidate.case,
                search=search,
                submission=uuid4(),
                kind="Coverage gap",
                occurred_on=candidate.occurred_on,
                period_end=candidate.period_end,
                subject="Unrelated case",
                source="Incorrect parent",
                evidence="Unrelated source",
            )


def test_implicated_release_waits_for_corrective_evidence(
    investigation: Investigation, sample: Sample
) -> None:
    from datetime import date

    from airworthiness_plus.releases.models import Release
    from airworthiness_plus.tooling.impact_models import ImpactFollowUp
    from tests.support import add_sample_fleet
    from tests.test_releases import work_on

    writer, _, case, _ = investigation
    aircraft = add_sample_fleet(sample)["G-EJKL"]
    original = work_on(sample, aircraft, description="Implicated work")
    corrective = work_on(sample, aircraft, description="Corrective work", dated=date(2026, 11, 17))
    submitted(writer, case + "search/", **search_fields())
    candidate = submitted(
        writer,
        case + "candidate/",
        kind="External record",
        occurred_on="2026-11-10",
        subject="Fictitious propeller bolt",
        source="Signed maintenance log",
        evidence="An unsupported fixture was used",
        work=str(original.pk),
    )
    issued = dict(
        kind="Independent Certifying Staff",
        issuer_name="Fictitious Independent Engineer",
        licence="Fictitious licence",
        issued_on="2026-11-18",
    )
    route = f"/release-to-service/{original.pk}/record/"
    blocked = post(writer, route, reference="ORIGINAL", **issued)
    assert b"Resolve the linked affected-work finding" in blocked.content
    submitted(
        writer,
        f"/release-to-service/{corrective.pk}/record/",
        reference="CORRECTIVE",
        **issued,
    )
    submitted(
        writer,
        candidate + "follow-up/",
        kind="Subsequent release",
        requirement="Verify the separate corrective release against the signed logbook",
    )
    with working_for(sample.ours.pk, sample.lucy.pk):
        follow = ImpactFollowUp.objects.get()
        release = Release.objects.get(work=corrective)
    submitted(
        writer,
        candidate + f"follow-ups/{follow.pk}/verify/",
        evidence="Signed logbook and corrective release cross-checked",
        work=str(corrective.pk),
        release=str(release.pk),
    )
    denied = post(
        writer,
        candidate + "disposition/",
        request_id=str(uuid4()),
        outcome="Remedial work verified",
        evidence="Signed evidence still missing",
        corrective_work=str(corrective.pk),
    )
    assert b"Verify the signed logbook evidence" in denied.content
    submitted(
        writer,
        candidate + "follow-up/",
        kind="Logbook evidence",
        requirement="Obtain the signed propeller logbook page",
    )
    with working_for(sample.ours.pk, sample.lucy.pk):
        logbook = ImpactFollowUp.objects.get(kind="Logbook evidence")
    submitted(
        writer,
        candidate + f"follow-ups/{logbook.pk}/verify/",
        evidence="The signed propeller logbook page is retained",
        work=str(corrective.pk),
    )
    submitted(
        writer,
        candidate + "disposition/",
        outcome="Remedial work verified",
        evidence="Signed corrective work and its required evidence verified",
        corrective_work=str(corrective.pk),
    )
    submitted(writer, route, reference="ORIGINAL", **issued)
    assert b"Subsequent Release" in get(writer, case).content
    assert b"Original Release" in get(writer, case).content


def test_lookback_widening_finds_overlapping_issue_and_confirmed_use(
    records: tuple[Client, str, str],  # noqa: F811
    sample: Sample,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from airworthiness_plus.planning.models import WorkCard
    from airworthiness_plus.tooling import impact
    from airworthiness_plus.tooling.custody_models import ToolIssue
    from tests.support import add_sample_fleet
    from tests.test_releases import work_on
    from tests.test_tool_custody import make_job
    from tests.test_tooling import event

    writer, tool, _ = records
    aircraft = add_sample_fleet(sample)["G-EJKL"]
    card, owner = make_job(sample, monkeypatch, aircraft)
    for action in ("ImpactReview", "Issue", "Use", "Return"):
        grant(signed_in(sample.administrator), owner, action)
    assert event(writer, tool, "Calibration completed", "2026-11-18") == 302
    handover = dict(
        package=str(card.package_id),
        custodian=str(owner.pk),
        location="Hangar",
        evidence="Fictitious handover",
    )
    first = submitted(writer, tool + "issue/", **handover)
    submitted(
        writer,
        first + "use/",
        card=str(card.pk),
        revision=str(card.revision_id),
        configuration="Clockwise",
        setting="30 Nm",
        evidence="Fictitious actual use",
    )
    submitted(
        writer,
        first + "return/",
        returned_by=str(owner.pk),
        location="Hangar",
        condition="Satisfactory",
        evidence="Returned to controlled custody",
    )
    order = order_for(records)
    submitted(
        writer,
        order + "movement/",
        kind="Despatched",
        occurred_on="2026-11-12",
        expected_on="2026-11-28",
        evidence="Original workshop despatch date",
    )
    submitted(
        writer,
        order + "movement/",
        kind="Returned",
        occurred_on="2026-11-18",
        evidence="Physical return recorded on 18 November",
    )
    original = certificate(writer, order, calibrated_on="2026-11-18", received_on="2026-11-18")
    complete_results(writer, original)
    submitted(writer, original + "decision/", outcome="Accepted", reason="Calibration accepted")
    submitted(writer, order + "reinstate/", evidence="Calibration and physical control restored")
    second = submitted(writer, tool + "issue/", **handover)
    with working_for(sample.ours.pk, sample.lucy.pk):
        case = ToolImpactCase.objects.get()
        path = f"/tools/impact/{case.pk}/"
        work = work_on(sample, aircraft)
        package = WorkCard.objects.select_related("package").get(pk=card.pk).package
        with pytest.raises(impact.RefusedError, match="linked affected-work finding"):
            impact.check_release(work, package)
    submitted(writer, path + "search/", **search_fields())
    assert b"Fictitious actual use" not in get(writer, path).content
    submitted(writer, path + "search/", **{**search_fields(), "ends_on": "2026-11-18"})
    with working_for(sample.ours.pk, sample.lucy.pk):
        assert set(case.candidates.values_list("kind", flat=True)) == {"Actual use", "Issue only"}
        open_issue = ToolIssue.objects.get(pk=second.rstrip("/").split("/")[-1])
        assert case.candidates.get(kind="Issue only").issue_id == open_issue.pk
        actual_use = case.candidates.get(kind="Actual use").use
        assert actual_use and actual_use.evidence == "Fictitious actual use"


def test_failed_candidate_insert_rolls_back_search_and_can_retry(
    investigation: Investigation, sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    from airworthiness_plus.tooling.impact_models import ImpactCandidate, ImpactSearch

    writer, tool, case, _ = investigation
    submitted(
        writer,
        tool + "claim/",
        occurred_on="2026-11-14",
        claim="Fictitious boundary claim",
        attributed_to="Fictitious engineer",
        subject="Fictitious aircraft",
        source="Fictitious worksheet",
        gaps="The usage log is incomplete.",
    )
    token = str(uuid4())

    def fail(*args: object, **kwargs: object) -> Never:
        raise RuntimeError("Fictitious failure inserting search candidates")

    with monkeypatch.context() as patch:
        patch.setattr(ImpactCandidate.objects, "bulk_create", fail)
        with pytest.raises(RuntimeError, match="inserting search candidates"):
            post(writer, case + "search/", request_id=token, **search_fields())
    with working_for(sample.ours.pk, sample.lucy.pk):
        assert not ImpactSearch.objects.exists()
        assert not ImpactCandidate.objects.exists()
    submitted(writer, case + "search/", request_id=token, **search_fields())
    with working_for(sample.ours.pk, sample.lucy.pk):
        assert ImpactSearch.objects.count() == ImpactCandidate.objects.count() == 1
