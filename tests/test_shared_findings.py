"""Authority and internal findings share fields and refine deadlines separately (REQ-530)."""

from django.db import models

from airworthiness_plus.management_system.findings import FindingRecord


def test_the_common_finding_shape_leaves_the_corrective_action_deadline_to_each_board() -> None:
    assert FindingRecord._meta.abstract
    for constraint in FindingRecord._meta.constraints:
        if isinstance(constraint, models.CheckConstraint):
            assert "due_on__gt" not in str(constraint.condition)
