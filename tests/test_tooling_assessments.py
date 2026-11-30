"""Alternative Tooling and Tooling Need Evaluations, worked from the boards (REQ-464 to REQ-467).

CAO.A.050(a)(1): hold the tools the maintenance data specifies, or verified equivalents
listed in the exposition, for day-to-day maintenance. CAO.A.050(a)(2): a procedure for
access to tools used only occasionally. AMC1 CAO.A.050(a): day-to-day is up to the annual
or 100-hour inspection. CAO.A.105(b): a change of tools under the exposition procedure is
described to the Civil Aviation Authority within 15 days. 145.A.40(a): an alternative is
agreed by the Civil Aviation Authority through exposition procedures.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from django.db import DatabaseError, transaction
from django.http import HttpResponse

from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.history.session import working_for
from airworthiness_plus.people.models import Person
from airworthiness_plus.sample import tools as sample_tools
from airworthiness_plus.tooling import assessments
from airworthiness_plus.tooling.assessment_models import (
    AlternativeToolAssessment,
    AlternativeToolDecision,
    ToolingEvaluation,
)
from airworthiness_plus.tooling.models import Tool
from tests.support import Sample, add_sample_fleet, get, post, signed_in

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 18)


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aircraft_services, "today", lambda: TODAY)


@pytest.fixture
def ours(sample: Sample) -> Iterator[Sample]:
    assert sample_tools.add(sample.ours, sample.administrator) == 5
    with working_for(sample.ours.id, sample.lucy.id):
        yield sample


def chris(sample: Sample) -> str:
    return str(Person.objects.get(organisation=sample.ours, full_name="Chris Moore").id)


def tool(asset: str) -> Tool:
    return Tool.objects.get(asset_id=asset)


MAGNETO = {
    "approval": "Part-CAO",
    "named_tool": "Timing Indicator, [Part Number]",
    "data_reference": "Engine Maintenance Manual, [Reference]",
    "alternative": "Magneto Timing Indicator",
    "started_on": "2026-11-01",
}


def start(sample: Sample, **values: str) -> AlternativeToolAssessment:
    response = post(
        signed_in(sample.planner),
        "/tools/alternatives/start/",
        **(MAGNETO | {"assessor": chris(sample)} | values),
    )
    assert response.status_code == 302, response.content
    return AlternativeToolAssessment.objects.get(pk=response["Location"].split("/")[-2])


def step(
    sample: Sample, assessment: AlternativeToolAssessment, done_on: str, **values: str
) -> HttpResponse:
    values = {"satisfactory": "True", "evidence": "[Evidence]"} | values
    return post(
        signed_in(sample.planner),
        f"/tools/alternatives/{assessment.id}/step/",
        done_on=done_on,
        **values,
    )


def through_validation(sample: Sample, assessment: AlternativeToolAssessment) -> None:
    assert (
        step(
            sample, assessment, "2026-11-02", evidence="Technical Specification 2026-TS-03"
        ).status_code
        == 302
    )
    assert (
        step(
            sample, assessment, "2026-11-03", evidence="Bought From [Parts Distributor]"
        ).status_code
        == 302
    )
    assert step(sample, assessment, "2026-11-10", tool=str(tool("0301").id)).status_code == 302
    assert (
        step(sample, assessment, "2026-11-10", evidence="Side by Side on G-BXYZ").status_code == 302
    )


def test_references_are_given_by_year_in_order(ours: Sample) -> None:
    """REQ-464. Ours: the board's 2026-A02 and 2026-A03 follow one another in the year."""
    first = start(ours)
    second = start(ours, alternative="Wheel Bearing Puller")
    assert (first.reference, second.reference) == ("2026-A01", "2026-A02")
    assert first.assessor_text == "Chris Moore, Part-66 B1.2"
    assert first.approval_reference == "UK.CAO.[Number]"
    page = get(signed_in(ours.reader), "/tools/alternatives/").content.decode()
    assert "2026-A01" in page and "In Progress, Technical Specification" in page
    assert "Start an Assessment" not in page


def test_an_approval_not_held_is_refused(ours: Sample) -> None:
    """REQ-464. 145.A.40(a) is the rule only for an organisation holding Part-145."""
    response = post(
        signed_in(ours.planner),
        "/tools/alternatives/start/",
        **(MAGNETO | {"assessor": chris(ours), "approval": "Part-145"}),
    )
    assert b"The Organisation Held No Part-145 Maintenance Approval" in response.content


def test_steps_are_recorded_in_order_and_the_tool_is_entered_in_the_register(ours: Sample) -> None:
    """REQ-464. CAO.A.050(b), AMC 145.A.40(a): the accepted tool is in the control register."""
    assessment = start(ours)
    assert step(ours, assessment, "2026-11-02").status_code == 302
    assert b"Before the Step Before It" in step(ours, assessment, "2026-11-01").content
    assert step(ours, assessment, "2026-11-03").status_code == 302
    assert b"Entered As in the Register" in step(ours, assessment, "2026-11-10").content
    assert step(ours, assessment, "2026-11-10", tool=str(tool("0301").id)).status_code == 302
    assert assessments.assessment_status(assessment) == "In Progress, Validation"


def test_a_failed_validation_ends_in_rejection(ours: Sample) -> None:
    """REQ-465. The board's 2025-A01: Rejected at Validation, Named Tool Bought Instead."""
    assessment = start(ours, alternative="Brake Lining Riveting Tool")
    planner = signed_in(ours.planner)
    assert step(ours, assessment, "2026-11-02").status_code == 302
    assert step(ours, assessment, "2026-11-03").status_code == 302
    assert step(ours, assessment, "2026-11-10", tool=str(tool("0201").id)).status_code == 302
    assert step(ours, assessment, "2026-11-11", satisfactory="False").status_code == 302
    assert b"Earlier Step Was Not Satisfactory" in step(ours, assessment, "2026-11-12").content
    decision = f"/tools/alternatives/{assessment.id}/decision/"
    refused = post(planner, decision, outcome="Released", decided_on="2026-11-12", reason="Use")
    assert b"Released Only With Every Step Satisfactory" in refused.content
    assert (
        post(
            planner,
            decision,
            outcome="Rejected",
            decided_on="2026-11-12",
            reason="Named Tool Bought Instead",
        ).status_code
        == 302
    )
    assert assessments.assessment_status(assessment) == "Rejected at Validation"
    assert (
        b"Already Decided"
        in post(
            planner, decision, outcome="Rejected", decided_on="2026-11-12", reason="Again"
        ).content
    )


def test_release_needs_every_step_and_the_authority_is_told_within_15_days(ours: Sample) -> None:
    """REQ-465. Listed in the exposition on 10 November 2026: told by 25 November, 7 days."""
    assessment = start(ours)
    through_validation(ours, assessment)
    planner = signed_in(ours.planner)
    decision = f"/tools/alternatives/{assessment.id}/decision/"
    early = post(
        planner, decision, outcome="Released", decided_on="2026-11-12", reason="Equivalent"
    )
    assert b"Equivalence Statement, Listed in the Exposition, Task Card Updated" in early.content
    assert (
        step(
            ours, assessment, "2026-11-10", evidence="Signed by the Assessor After Validation"
        ).status_code
        == 302
    )
    assert (
        step(
            ours, assessment, "2026-11-10", evidence="Combined Airworthiness Exposition Revision 8"
        ).status_code
        == 302
    )
    notice = assessments.notice(assessment, TODAY, 30)
    assert notice is not None
    assert (notice.due_on, notice.days, notice.flag) == (date(2026, 11, 25), 7, "Due Soon")
    assert (
        step(ours, assessment, "2026-11-11", evidence="Task Card Names Tool 0301").status_code
        == 302
    )
    assert (
        post(
            planner, decision, outcome="Released", decided_on="2026-11-11", reason="Equivalent"
        ).status_code
        == 302
    )
    assert assessments.assessment_status(assessment) == "Released"
    page = get(signed_in(ours.reader), f"/tools/alternatives/{assessment.id}/").content.decode()
    assert "Listed in the Exposition" in page and "25 November 2026" in page
    assert b"Decided" in step(ours, assessment, "2026-11-12").content


def test_the_database_refuses_a_release_without_its_steps(ours: Sample) -> None:
    """REQ-465. Held by the database as well as the service, whoever asks."""
    assessment = start(ours)
    with pytest.raises(DatabaseError), transaction.atomic():
        AlternativeToolDecision.objects.create(
            organisation=ours.ours,
            assessment=assessment,
            outcome="Released",
            decided_on=TODAY,
            reason="No steps",
        )
    with pytest.raises(DatabaseError), transaction.atomic():
        AlternativeToolAssessment.objects.filter(pk=assessment.pk).update(alternative="Changed")


EVALUATION = {
    "type_rating": "Piper PA-28 Series (Lycoming)",
    "approval": "Part-CAO",
    "evaluated_on": "2026-11-10",
    "basis": "Maintenance Manual Tasks to the Annual or 100-Hour Inspection",
}


def evaluate(sample: Sample, **values: str) -> ToolingEvaluation:
    response = post(
        signed_in(sample.planner),
        "/tools/needs/start/",
        **(EVALUATION | {"evaluator": chris(sample)} | values),
    )
    assert response.status_code == 302, response.content
    return ToolingEvaluation.objects.get(pk=response["Location"].split("/")[-2])


def need(sample: Sample, evaluation: ToolingEvaluation, **values: str) -> HttpResponse:
    values = {
        "task": "Jacking",
        "data_reference": "Aircraft Maintenance Manual, [Reference]",
        "named_tool": "Jack Point Adapter, [Part Number]",
        "control": "Inspection Before Use",
        "availability": "Held",
    } | values
    return post(signed_in(sample.planner), f"/tools/needs/{evaluation.id}/add/", **values)


def test_the_access_procedure_is_only_for_tools_used_occasionally(ours: Sample) -> None:
    """REQ-466. CAO.A.050(a)(1), (2); AMC1 CAO.A.050(a)(a), (b)."""
    evaluation = evaluate(ours)
    balance = {
        "task": "Propeller Dynamic Balance",
        "named_tool": "Propeller Dynamic Balancing Kit",
        "control": "Calibration",
        "availability": "Access Procedure",
        "arrangement": "Loan From [Propeller Organisation]",
    }
    refused = need(ours, evaluation, **balance)
    assert b"Only for Tools Used Occasionally" in refused.content
    assert need(ours, evaluation, **balance, occasional="on").status_code == 302
    held = need(ours, evaluation, tool="")
    assert b"Choose the Tool That Is Held" in held.content


def test_each_type_rating_shows_what_is_held_and_what_is_not(ours: Sample) -> None:
    """REQ-467. A segregated tool and an alternative not yet released are gaps; a type of the
    fleet with no evaluation is Not Evaluated."""
    add_sample_fleet(ours)
    evaluation = evaluate(ours)
    assert need(ours, evaluation, tool=str(tool("0301").id)).status_code == 302
    assert (
        need(
            ours,
            evaluation,
            named_tool="Hydraulic Aircraft Jack, 3 Tonnes",
            control="Servicing",
            tool=str(tool("0210").id),
        ).status_code
        == 302
    )
    magneto = start(ours)
    assert (
        need(
            ours,
            evaluation,
            task="Magneto Timing",
            named_tool="Timing Indicator, [Part Number]",
            availability="Alternative Tool",
            assessment=str(magneto.id),
        ).status_code
        == 302
    )
    lines = {line.type_rating: line for line in assessments.by_type_rating(ours.ours, TODAY)}
    pa28 = lines["Piper PA-28 Series (Lycoming)"]
    assert (pa28.tasks, pa28.held, pa28.access, pa28.not_yet, pa28.status) == (3, 1, 0, 2, "Gap")
    assert lines["Robin DR 400 series (Lycoming)"].status == "Not Evaluated"
    detail = get(signed_in(ours.reader), f"/tools/needs/{evaluation.id}/").content.decode()
    assert "Held, Unserviceable" in detail
    assert "Alternative Tool 2026-A01 In Progress, Technical Specification" in detail
    board = get(signed_in(ours.reader), "/tools/needs/").content.decode()
    assert "Not Evaluated" in board and "Gap" in board


def test_a_later_evaluation_stands_and_takes_the_tasks(ours: Sample) -> None:
    """REQ-466. A re-evaluation is a new record; the earlier stays and takes no new task."""
    first = evaluate(ours)
    second = evaluate(ours, evaluated_on="2026-11-17")
    refused = need(ours, first, tool=str(tool("0301").id))
    assert b"A Later Evaluation Stands" in refused.content
    assert need(ours, second, tool=str(tool("0301").id)).status_code == 302
    line = assessments.by_type_rating(ours.ours, TODAY)[0]
    assert (line.evaluation, line.status) == (second, "Complete")
    assert (
        "Superseded by a Later Evaluation"
        in get(signed_in(ours.reader), f"/tools/needs/{first.id}/").content.decode()
    )


def test_writes_follow_the_role_matrix_and_the_organisation(ours: Sample) -> None:
    """REQ-464 to REQ-467. Read Only reads; another organisation sees nothing of ours."""
    assessment = start(ours)
    evaluation = evaluate(ours)
    reader = signed_in(ours.reader)
    assert post(reader, "/tools/alternatives/start/", **MAGNETO).status_code == 403
    assert post(reader, f"/tools/needs/{evaluation.id}/add/").status_code == 403
    stranger = signed_in(ours.stranger)
    assert get(stranger, f"/tools/alternatives/{assessment.id}/").status_code == 404
    assert get(stranger, f"/tools/needs/{evaluation.id}/").status_code == 404
    assert "2026-A01" not in get(stranger, "/tools/alternatives/").content.decode()


def test_the_sample_is_added_once_as_the_boards_have_it(ours: Sample) -> None:
    """REQ-464 to REQ-467. 2026-A01 rejected, 2026-A02 released, 2026-A03 in progress."""
    from airworthiness_plus.sample import logistics_close_out

    assert logistics_close_out.add_tooling(ours.ours, ours.administrator) == 4
    assert logistics_close_out.add_tooling(ours.ours, ours.administrator) == 0
    found = {
        one.reference: assessments.assessment_status(one)
        for one in AlternativeToolAssessment.objects.all()
    }
    assert found == {
        "2026-A01": "Rejected at Validation",
        "2026-A02": "Released",
        "2026-A03": "In Progress, Validation",
    }
    pa28 = assessments.by_type_rating(ours.ours, TODAY)[0]
    assert pa28.type_rating == "Piper PA-28 Series (Lycoming)"
    # The torque wrench, adapter, released puller held; the balancing kit by loan;
    # the jack segregated and the magneto indicator not yet validated are the gaps.
    assert (pa28.tasks, pa28.held, pa28.access, pa28.not_yet, pa28.status) == (6, 3, 1, 2, "Gap")
    released = AlternativeToolAssessment.objects.get(reference="2026-A02")
    notice = assessments.notice(released, date(2026, 12, 4), 30)
    assert notice is not None and notice.due_on == date(2026, 12, 3) and notice.days == -1
    assert pa28.evaluation is not None
    reader = signed_in(ours.reader)
    detail = get(reader, f"/tools/needs/{pa28.evaluation.id}/").content.decode()
    assert "10 November 2026" in detail
    for rendered in (detail, get(reader, "/tools/needs/").content.decode()):
        assert "Tool Availability on 18 November 2026" in rendered
