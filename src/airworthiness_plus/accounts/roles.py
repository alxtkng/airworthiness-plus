"""Roles and the role matrix (REQ-006, REQ-007).

Write access is by role (CAP 562 C-90). The matrix below is the only place
that says which role may take which action. It is recorded in
``design-system/Decisions.md``, Roles and Permissions, and a test fails
the build if the two differ.

A user may hold more than one role, as a person may hold more than one
function. An action is permitted if any role the user holds permits it.
"""

from collections.abc import Iterable
from enum import Enum

from django.db import models


class Role(models.TextChoices):
    """The roles in the private beta slice (REQ-007)."""

    ADMINISTRATOR = "Administrator", "Administrator"
    CONTINUING_AIRWORTHINESS_MANAGER = (
        "Continuing Airworthiness Manager",
        "Continuing Airworthiness Manager",
    )
    AIRWORTHINESS_REVIEW_STAFF = "Airworthiness Review Staff", "Airworthiness Review Staff"
    PLANNING_AND_RECORDS = "Planning and Records", "Planning and Records"
    READ_ONLY = "Read Only", "Read Only"
    # The roles of the Management System (REQ-500; Decisions.md, Phase 5 Management
    # System). Safety Manager: the persons designated to handle safety reports
    # independently (Regulation (EU) No 376/2014 Article 6(1)). Compliance
    # Monitoring: the Quality Manager of a Part-CAO (CAO.A.100(a)) or the Compliance
    # Monitoring Manager of a Part-CAMO or Part-145 (CAMO.A.305(a)(4), 145.A.30(b)(2)).
    SAFETY_MANAGER = "Safety Manager", "Safety Manager"
    COMPLIANCE_MONITORING = "Compliance Monitoring", "Compliance Monitoring"


class Action(Enum):
    """Everything a user can do in the slice. The value is the name shown."""

    VIEW_RECORDS = "View Records"
    EXPORT_RECORDS = "Export Records"
    MANAGE_USERS_AND_ROLES = "Manage Users and Roles"
    CHANGE_ORGANISATION_RECORD = "Change Organisation Record"
    ADD_OR_CHANGE_PERSON = "Add or Change Person"
    ADD_OR_CHANGE_AIRCRAFT = "Add or Change Aircraft"
    ADD_OR_CHANGE_CUSTOMER = "Add or Change Customer"
    ENTER_UTILISATION = "Enter Utilisation"
    CHANGE_MAINTENANCE_PROGRAMME = "Change Maintenance Programme"
    RECORD_MAINTENANCE_PROGRAMME_REVIEW = "Record Maintenance Programme Review"
    RECORD_ACCOMPLISHMENT = "Record Accomplishment"
    RECORD_DEFECT = "Record Defect"
    RECORD_REPEAT_DEFECT_ACTION = "Record Repeat Defect Action"
    DRAW_UP_OR_END_CONTRACT = "Draw Up or End Contract"
    ACKNOWLEDGE_HANDOVER = "Acknowledge Own Handover"
    RECORD_STAFFING_PLAN = "Record Staffing Plan"
    RECORD_SUBCONTRACTOR_ASSESSMENT = "Record Subcontractor Assessment"
    MANAGE_TOOL_DELEGATIONS = "Manage Tool Delegation Records"
    RECORD_TOOL = "Register a Tool"
    RECORD_TOOL_CONTROL = "Record Tool Control Basis"
    RECORD_TOOL_PROVIDER = "Record Tool Provider Scope"
    RECORD_TOOL_CALIBRATION = "Record Tool Calibration"
    RECORD_TOOL_CUSTODY = "Record Tool Custody and Use"
    RECORD_TOOL_IMPACT = "Record Affected Work Review"
    RECORD_TOOL_EVENT = "Record Tool Control Evidence and Condition"
    RECORD_SUPPLIER_EVALUATION = "Record Supplier Evaluation"
    RECORD_GOODS_IN = "Record Goods In"
    MANAGE_STORE_LOCATIONS = "Manage Stores Locations"
    POST_STOCK = "Resolve and Post Stock"
    MOVE_STOCK = "Move Stock"
    COUNT_STOCK = "Count Stock"
    ADJUST_STOCK = "Adjust Stock From a Count"
    RECORD_QUARANTINE = "Record Quarantine and Scrap"
    NAME_QUARANTINE_RESPONSIBILITIES = "Name Quarantine Responsibilities"
    RECORD_TOOLING_ASSESSMENT = "Record Tooling Assessments"
    RECORD_FLIGHT_CONDITIONS = "Record Flight Conditions"
    ATTEST_FLIGHT_CONDITIONS = "Attest Conformity with Flight Conditions"
    ISSUE_PERMIT_TO_FLY = "Issue Permit to Fly"
    RECORD_PERMIT_NOTICE = "Record Permit to Fly Notices"
    CHANGE_FABRICATION_SCOPE = "Change Fabrication Scope"
    RECORD_FABRICATION = "Record Fabrication"
    RECORD_EQUIPMENT_LIST = "Record Minimum Equipment List"
    LINK_LIST_DEFERRAL = "Link a Deferral to the Minimum Equipment List"
    RECORD_CHECK_FLIGHT = "Record Maintenance Check Flight"
    RECORD_TECHNICAL_LOG_SYSTEM = "Record Technical Log System"
    PLAN_WORK_PACKAGE = "Plan Work Package"
    RECORD_WORK_CARD = "Record Work Card Evidence"
    RECORD_WORK_ORDER = "Record Work Order"
    RECORD_RELEASE_CERTIFICATE = "Record Certificate of Release to Service"
    RECORD_AIRCRAFT_CONFIGURATION = "Record Aircraft Configuration"
    SIGN_CONFIGURATION_BASELINE = "Sign Configuration Baseline"
    RECORD_AIRWORTHINESS_DIRECTIVE = "Record Airworthiness Directive"
    DECIDE_DIRECTIVE_APPLICABILITY = "Decide Directive Applicability"
    RECORD_DIRECTIVE_COMPLIANCE = "Record Directive Compliance"
    RECORD_MAINTENANCE_DATA = "Record Maintenance Data"
    RECORD_AMENDMENT_CHECK = "Record Amendment Check"
    MANAGE_READING = "Issue Notices and Assign Reading"
    ACKNOWLEDGE_READING = "Acknowledge Own Reading"
    RECORD_CONTROLLED_DOCUMENT = "Record Controlled Documents and Revisions"
    RECORD_EXTERNAL_TEAM = "Record External Working Team"
    PROGRESS_CONCESSION = "Record Concession Progress"
    RECORD_CONCESSION = "Record Concession Request"
    PROGRESS_DESIGN = "Record Design Progress"
    RECORD_DESIGN = "Record Modification or Repair Design"
    REPORT_DATA_INACCURACY = "Report Maintenance Data Inaccuracy"
    FOLLOW_UP_DATA_INACCURACY = "Record Data Inaccuracy Follow-Up"
    CARRY_OUT_AIRWORTHINESS_REVIEW = "Carry Out Airworthiness Review"
    ISSUE_AIRWORTHINESS_REVIEW_CERTIFICATE = "Issue Airworthiness Review Certificate"
    EXTEND_AIRWORTHINESS_REVIEW_CERTIFICATE = "Extend Airworthiness Review Certificate"
    RECORD_COPY_SENT_TO_THE_AUTHORITY = "Record Copy Sent to the Civil Aviation Authority"
    ADD_TO_PROBLEM_LOG = "Add to Problem Log"
    IMPORT_RECORDS = "Import Records"
    CHECK_IMPORTED_RECORDS = "Check Imported Records"
    RECORD_OCCURRENCE_REPORT = "Record Occurrence Report"
    REPORT_SAFETY_ISSUE = "Report a Safety Issue"
    ASSESS_SAFETY_REPORT = "Assess Safety Report"
    RECORD_HAZARD = "Record Hazard"
    RECORD_ACTION = "Record Action"
    VERIFY_ACTION = "Verify Action"
    RECORD_AUDIT_PROGRAMME = "Record Audit Programme"
    RAISE_OR_VERIFY_FINDING = "Raise or Verify Finding"
    RECORD_FINDING_RESPONSE = "Record Finding Response"
    RECORD_TRAINING = "Record Training"
    BOOK_TRAINING = "Book Training"
    MANAGE_ASSESSMENTS = "Manage Competency Assessments"
    CONDUCT_ASSESSMENT = "Conduct Assigned Assessment"
    SET_TRAINING_CYCLES = "Set Training Cycles"
    RECORD_LICENCE_TRAINING = "Record Licence Training Evidence"
    DESIGNATE_TRAINING_STAFF = "Designate Mentors and Assessors"
    RECORD_ENQUIRY = "Record Enquiry"
    RECORD_QUOTE = "Record Quote"
    RECORD_INVOICE = "Record Invoice"


_ADMINISTRATOR = Role.ADMINISTRATOR
_MANAGER = Role.CONTINUING_AIRWORTHINESS_MANAGER
_REVIEW = Role.AIRWORTHINESS_REVIEW_STAFF
_RECORDS = Role.PLANNING_AND_RECORDS
_READ_ONLY = Role.READ_ONLY

MATRIX: dict[Action, frozenset[Role]] = {
    Action.VIEW_RECORDS: frozenset({_ADMINISTRATOR, _MANAGER, _REVIEW, _RECORDS, _READ_ONLY}),
    Action.EXPORT_RECORDS: frozenset({_ADMINISTRATOR, _MANAGER, _REVIEW, _RECORDS}),
    Action.MANAGE_USERS_AND_ROLES: frozenset({_ADMINISTRATOR}),
    Action.CHANGE_ORGANISATION_RECORD: frozenset({_ADMINISTRATOR}),
    Action.ADD_OR_CHANGE_PERSON: frozenset({_ADMINISTRATOR}),
    Action.ADD_OR_CHANGE_AIRCRAFT: frozenset({_MANAGER, _RECORDS}),
    Action.ADD_OR_CHANGE_CUSTOMER: frozenset({_MANAGER, _RECORDS}),
    Action.ENTER_UTILISATION: frozenset({_MANAGER, _RECORDS}),
    Action.CHANGE_MAINTENANCE_PROGRAMME: frozenset({_MANAGER}),
    Action.RECORD_MAINTENANCE_PROGRAMME_REVIEW: frozenset({_MANAGER, _REVIEW}),
    Action.RECORD_ACCOMPLISHMENT: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_DEFECT: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_REPEAT_DEFECT_ACTION: frozenset({_MANAGER}),
    Action.DRAW_UP_OR_END_CONTRACT: frozenset({_MANAGER}),
    Action.ACKNOWLEDGE_HANDOVER: frozenset({_MANAGER, _REVIEW, _RECORDS}),
    Action.RECORD_STAFFING_PLAN: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_SUBCONTRACTOR_ASSESSMENT: frozenset({_MANAGER}),
    Action.MANAGE_TOOL_DELEGATIONS: frozenset({_ADMINISTRATOR}),
    Action.RECORD_TOOL: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_TOOL_CONTROL: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_TOOL_PROVIDER: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_TOOL_CALIBRATION: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_TOOL_CUSTODY: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_TOOL_IMPACT: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_TOOL_EVENT: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_SUPPLIER_EVALUATION: frozenset({_MANAGER}),
    Action.RECORD_GOODS_IN: frozenset({_MANAGER, _RECORDS}),
    Action.MANAGE_STORE_LOCATIONS: frozenset({_MANAGER}),
    Action.POST_STOCK: frozenset({_MANAGER, _RECORDS}),
    Action.MOVE_STOCK: frozenset({_MANAGER, _RECORDS}),
    Action.COUNT_STOCK: frozenset({_MANAGER, _RECORDS}),
    Action.ADJUST_STOCK: frozenset({_MANAGER}),
    Action.RECORD_QUARANTINE: frozenset({_MANAGER, _RECORDS}),
    Action.NAME_QUARANTINE_RESPONSIBILITIES: frozenset({_MANAGER}),
    Action.RECORD_TOOLING_ASSESSMENT: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_FLIGHT_CONDITIONS: frozenset({_MANAGER, _REVIEW}),
    Action.ATTEST_FLIGHT_CONDITIONS: frozenset({_REVIEW}),
    Action.ISSUE_PERMIT_TO_FLY: frozenset({_REVIEW}),
    Action.RECORD_PERMIT_NOTICE: frozenset({_MANAGER, _REVIEW}),
    Action.CHANGE_FABRICATION_SCOPE: frozenset({_MANAGER}),
    Action.RECORD_FABRICATION: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_EQUIPMENT_LIST: frozenset({_MANAGER}),
    Action.LINK_LIST_DEFERRAL: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_CHECK_FLIGHT: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_TECHNICAL_LOG_SYSTEM: frozenset({_MANAGER}),
    Action.PLAN_WORK_PACKAGE: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_WORK_CARD: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_WORK_ORDER: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_RELEASE_CERTIFICATE: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_AIRCRAFT_CONFIGURATION: frozenset({_MANAGER, _RECORDS}),
    Action.SIGN_CONFIGURATION_BASELINE: frozenset({_MANAGER}),
    Action.RECORD_AIRWORTHINESS_DIRECTIVE: frozenset({_MANAGER, _RECORDS}),
    Action.DECIDE_DIRECTIVE_APPLICABILITY: frozenset({_MANAGER}),
    Action.RECORD_DIRECTIVE_COMPLIANCE: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_MAINTENANCE_DATA: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_AMENDMENT_CHECK: frozenset({_MANAGER, _RECORDS}),
    Action.MANAGE_READING: frozenset({_ADMINISTRATOR, _MANAGER}),
    Action.ACKNOWLEDGE_READING: frozenset(
        {_ADMINISTRATOR, _MANAGER, _REVIEW, _RECORDS, _READ_ONLY}
    ),
    Action.RECORD_CONTROLLED_DOCUMENT: frozenset({_ADMINISTRATOR, _MANAGER}),
    Action.RECORD_EXTERNAL_TEAM: frozenset({_MANAGER, _RECORDS}),
    Action.PROGRESS_CONCESSION: frozenset({_MANAGER}),
    Action.RECORD_CONCESSION: frozenset({_MANAGER, _RECORDS}),
    Action.PROGRESS_DESIGN: frozenset({_MANAGER}),
    Action.RECORD_DESIGN: frozenset({_MANAGER, _RECORDS}),
    Action.REPORT_DATA_INACCURACY: frozenset({_MANAGER, _REVIEW, _RECORDS}),
    Action.FOLLOW_UP_DATA_INACCURACY: frozenset({_MANAGER, _RECORDS}),
    Action.CARRY_OUT_AIRWORTHINESS_REVIEW: frozenset({_REVIEW}),
    Action.ISSUE_AIRWORTHINESS_REVIEW_CERTIFICATE: frozenset({_REVIEW}),
    Action.EXTEND_AIRWORTHINESS_REVIEW_CERTIFICATE: frozenset({_MANAGER, _REVIEW}),
    Action.RECORD_COPY_SENT_TO_THE_AUTHORITY: frozenset({_MANAGER, _REVIEW, _RECORDS}),
    Action.ADD_TO_PROBLEM_LOG: frozenset({_ADMINISTRATOR, _MANAGER, _REVIEW, _RECORDS}),
    Action.IMPORT_RECORDS: frozenset({_MANAGER}),
    Action.CHECK_IMPORTED_RECORDS: frozenset({_MANAGER, _REVIEW, _RECORDS}),
    Action.RECORD_TRAINING: frozenset({_ADMINISTRATOR}),
    Action.BOOK_TRAINING: frozenset({_ADMINISTRATOR, _MANAGER, _RECORDS}),
    Action.MANAGE_ASSESSMENTS: frozenset({_MANAGER}),
    Action.CONDUCT_ASSESSMENT: frozenset({_MANAGER, _REVIEW}),
    Action.SET_TRAINING_CYCLES: frozenset({_ADMINISTRATOR}),
    Action.RECORD_LICENCE_TRAINING: frozenset({_ADMINISTRATOR, _RECORDS}),
    Action.DESIGNATE_TRAINING_STAFF: frozenset({_ADMINISTRATOR}),
    Action.RECORD_ENQUIRY: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_QUOTE: frozenset({_MANAGER, _RECORDS}),
    Action.RECORD_INVOICE: frozenset({_MANAGER, _RECORDS}),
}

# The Management System (REQ-500). Its two roles are given their own table in
# Decisions.md, Roles and Permissions, so the lines below add to the matrix and
# change none of it.
_SAFETY = Role.SAFETY_MANAGER
_COMPLIANCE = Role.COMPLIANCE_MONITORING
MATRIX[Action.VIEW_RECORDS] = MATRIX[Action.VIEW_RECORDS] | {_SAFETY, _COMPLIANCE}
MATRIX[Action.EXPORT_RECORDS] = MATRIX[Action.EXPORT_RECORDS] | {_SAFETY, _COMPLIANCE}
MATRIX.update(
    {
        Action.RECORD_OCCURRENCE_REPORT: frozenset({_MANAGER, _REVIEW, _RECORDS, _SAFETY}),
        Action.REPORT_SAFETY_ISSUE: frozenset(set(Role) - {_READ_ONLY}),
        Action.ASSESS_SAFETY_REPORT: frozenset({_SAFETY}),
        Action.RECORD_HAZARD: frozenset({_MANAGER, _REVIEW, _RECORDS, _SAFETY}),
        Action.RECORD_ACTION: frozenset({_MANAGER, _REVIEW, _RECORDS, _SAFETY, _COMPLIANCE}),
        Action.VERIFY_ACTION: frozenset({_SAFETY, _COMPLIANCE}),
        Action.RECORD_AUDIT_PROGRAMME: frozenset({_COMPLIANCE}),
        Action.RAISE_OR_VERIFY_FINDING: frozenset({_COMPLIANCE}),
        Action.RECORD_FINDING_RESPONSE: frozenset(
            {_MANAGER, _REVIEW, _RECORDS, _SAFETY, _COMPLIANCE}
        ),
    }
)


def permitted(roles: Iterable[str], action: Action) -> bool:
    """Return whether any of ``roles`` permits ``action``.

    An action missing from the matrix, a role that is not a role, and a
    user with no role are all refused.
    """
    allowed = MATRIX.get(action, frozenset())
    return any(role in allowed for role in roles)
