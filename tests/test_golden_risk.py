"""The risk of a hazard on the scales of CAP 795 (REQ-512).

Golden, written out by hand from CAP 795 (Version 1, 2 February 2015),
Chapter 4: Severity of Consequences, Likelihood of Occurrence and the
Example Risk Tolerability Matrix, cell by cell. Not taken from the code.
"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from airworthiness_rules import risk

# Rows from Catastrophic 5 down to Negligible 1; columns Extremely Improbable 1
# to Frequent 5. A is Acceptable, R Review, U Unacceptable.
MATRIX = {
    5: "RUUUU",
    4: "ARUUU",
    3: "ARRUU",
    2: "AARRU",
    1: "AAAAR",
}
WORDS = {"A": "Acceptable", "R": "Review", "U": "Unacceptable"}


@pytest.mark.parametrize("severity", range(1, 6))
@pytest.mark.parametrize("likelihood", range(1, 6))
def test_every_cell_of_the_example_matrix(severity: int, likelihood: int) -> None:
    """REQ-512. CAP 795, Example Risk Tolerability Matrix."""
    assessed = risk.assess(severity, likelihood)
    assert assessed.index == severity * likelihood
    assert assessed.risk_class == WORDS[MATRIX[severity][likelihood - 1]]


def test_the_words_of_the_scales() -> None:
    """REQ-512. CAP 795, Severity of Consequences and Likelihood of Occurrence."""
    assert [risk.SEVERITY[value] for value in range(5, 0, -1)] == [
        "Catastrophic",
        "Hazardous",
        "Major",
        "Minor",
        "Negligible",
    ]
    assert [risk.LIKELIHOOD[value] for value in range(5, 0, -1)] == [
        "Frequent",
        "Occasional",
        "Remote",
        "Improbable",
        "Extremely Improbable",
    ]


def test_the_hazards_of_the_sample_as_the_board_shows_them() -> None:
    """REQ-512. Hazard Log board: 2026-0007 is 12 Unacceptable now and 6 Review after."""
    now = risk.assess(3, 4)
    assert (now.label, now.detail) == ("12 Unacceptable", "Major 3, Occasional 4")
    after = risk.assess(3, 2)
    assert (after.label, after.detail) == ("6 Review", "Major 3, Improbable 2")
    assert risk.assess(4, 1).label == "4 Acceptable"
    assert risk.assess(2, 1).label == "2 Acceptable"
    assert risk.assess(5, 1).label == "5 Review"


@pytest.mark.parametrize("value", [0, 6, -1])
def test_a_value_off_the_scales_is_refused(value: int) -> None:
    """REQ-512. Each scale runs from 1 to 5."""
    with pytest.raises(ValueError, match="1 to 5"):
        risk.assess(value, 3)
    with pytest.raises(ValueError, match="1 to 5"):
        risk.assess(3, value)


@given(st.integers(1, 5), st.integers(1, 4))
def test_more_likely_or_more_severe_is_never_a_lower_class(severity: int, likelihood: int) -> None:
    """REQ-512. The matrix never classes a worse risk lower, as the cells written out hold."""
    order = ["Acceptable", "Review", "Unacceptable"]
    here = order.index(risk.assess(severity, likelihood).risk_class)
    assert order.index(risk.assess(severity, likelihood + 1).risk_class) >= here
    if severity < 5:
        assert order.index(risk.assess(severity + 1, likelihood).risk_class) >= here


@pytest.mark.parametrize("severity,likelihood", [(True, 2), (3, 2.0), (None, 4), (2.5, 4)])
def test_values_outside_integer_scale_have_no_matrix_cell(
    severity: object, likelihood: object
) -> None:
    with pytest.raises(ValueError):
        risk.assess(severity, likelihood)  # type: ignore[arg-type]
