"""Hand-calculated assessment examples from the planner's assessment board."""

from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from airworthiness_rules.competency import summarise


def test_planner_continuing_airworthiness_section() -> None:
    """REQ-594. Eight scores total 45. One question is open; two lie outside scope."""
    result = summarise([7, 4, 6, 5, None, 4, 5, "Outside Scope", 6, 8, "Outside Scope"], 5)
    assert (result.scored, result.applicable, result.average) == (8, 9, Decimal("5.6"))
    assert (result.lowest, result.below) == (4, 2)


@given(st.lists(st.integers(min_value=1, max_value=10), min_size=1), st.integers(1, 10))
def test_summary_counts_only_scores_and_preserves_bounds(values: list[int], minimum: int) -> None:
    summary = summarise([*values, None, "Outside Scope"], minimum)
    assert summary.scored == len(values)
    assert summary.applicable == len(values) + 1
    assert summary.average is not None and min(values) <= summary.average <= max(values)
    assert summary.below == sum(value < minimum for value in values)
