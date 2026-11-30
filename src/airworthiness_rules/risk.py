"""The risk of a hazard on the scales of CAP 795 (REQ-512).

CAP 795, Safety Management Systems Guidance for Organisations (Version 1,
2 February 2015), Chapter 4: severity of consequences and likelihood of
occurrence, each from 1 to 5, and the example risk tolerability matrix,
which classes each pair Acceptable, Review or Unacceptable. CAP 795 gives
the matrix as an example; Airworthiness+ uses it as it stands
(Decisions.md, Phase 5 Management System).
"""

from dataclasses import dataclass

SEVERITY = {5: "Catastrophic", 4: "Hazardous", 3: "Major", 2: "Minor", 1: "Negligible"}
LIKELIHOOD = {
    5: "Frequent",
    4: "Occasional",
    3: "Remote",
    2: "Improbable",
    1: "Extremely Improbable",
}

ACCEPTABLE, REVIEW, UNACCEPTABLE = "Acceptable", "Review", "Unacceptable"

# The example risk tolerability matrix: for each severity, the class at
# likelihood 1 (Extremely Improbable) to 5 (Frequent).
_MATRIX = {
    5: (REVIEW, UNACCEPTABLE, UNACCEPTABLE, UNACCEPTABLE, UNACCEPTABLE),
    4: (ACCEPTABLE, REVIEW, UNACCEPTABLE, UNACCEPTABLE, UNACCEPTABLE),
    3: (ACCEPTABLE, REVIEW, REVIEW, UNACCEPTABLE, UNACCEPTABLE),
    2: (ACCEPTABLE, ACCEPTABLE, REVIEW, REVIEW, UNACCEPTABLE),
    1: (ACCEPTABLE, ACCEPTABLE, ACCEPTABLE, ACCEPTABLE, REVIEW),
}


@dataclass(frozen=True)
class Risk:
    """One assessment: severity, likelihood, their product and its class."""

    severity: int
    likelihood: int
    index: int
    risk_class: str

    @property
    def label(self) -> str:
        """Return the risk as the Hazard Log board writes it: 12 Unacceptable."""
        return f"{self.index} {self.risk_class}"

    @property
    def detail(self) -> str:
        """Return the two values with their words: Major 3, Occasional 4."""
        return (
            f"{SEVERITY[self.severity]} {self.severity}, "
            f"{LIKELIHOOD[self.likelihood]} {self.likelihood}"
        )


def assess(severity: int, likelihood: int) -> Risk:
    """Return the risk of a severity and a likelihood, each from 1 to 5."""
    for name, value in (("Severity", severity), ("Likelihood", likelihood)):
        if type(value) is not int or value not in SEVERITY:
            raise ValueError(f"{name} Is From 1 to 5")
    return Risk(severity, likelihood, severity * likelihood, _MATRIX[severity][likelihood - 1])
