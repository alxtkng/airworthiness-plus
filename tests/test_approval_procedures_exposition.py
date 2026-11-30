"""The Phase 10 chapters of the exposition and where each is done (REQ-740).

Procedures.md, Part-CAMO and Part 145 Procedures; AMC1 CAMO.A.300 and AMC1 145.A.70(a)
give the chapters and their titles.
"""

from django.urls import reverse

from airworthiness_plus.approval_procedures import exposition
from airworthiness_plus.interface import navigation
from airworthiness_plus.organisations.models import ApprovalType


def test_each_chapter_done_by_a_module_names_a_page_shown_for_its_approval() -> None:
    """REQ-740. A module's page exists and its sidebar item is shown for the approval."""
    for chapter in exposition.CHAPTERS:
        if chapter.done_by != exposition.MODULE:
            assert (chapter.module, chapter.address) == ("", ""), chapter.number
            assert chapter.note, chapter.number
            continue
        assert reverse(chapter.address).startswith("/"), chapter.number
        found = navigation.place(chapter.address)
        assert found is not None, chapter.number
        assert str(chapter.approval) in found[1].shown_for, chapter.number


def test_the_chapters_are_those_named_beyond_part_cao() -> None:
    """REQ-740. Worked by hand from Procedures.md, Not Yet in Airworthiness+, and the
    layouts of AMC1 CAMO.A.300 and AMC1 145.A.70(a)."""
    numbers = {
        approval: [one.number for one in exposition.chapters_for(approval)]
        for approval in (ApprovalType.PART_CAMO, ApprovalType.PART_145)
    }
    assert numbers[ApprovalType.PART_145][:2] == ["2.26", "2.27"]
    assert {"4.1", "4.2"} <= set(numbers[ApprovalType.PART_145])
    assert "1.10" in numbers[ApprovalType.PART_CAMO]
    reliability = next(one for one in exposition.CHAPTERS if one.number == "1.10")
    assert reliability.done_by == exposition.NOT_YET
    assert "M.A.302(g)" in reliability.note
    assert exposition.chapters_for(ApprovalType.PART_CAO) == []
