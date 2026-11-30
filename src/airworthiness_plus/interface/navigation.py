"""Where each page sits: the sidebar, the breadcrumb and the section tabs (REQ-196).

One element for each job (design-system/README.md, Navigation). The sidebar
is global navigation, one item for each section. The breadcrumb says where
the page is and ends at the section. The tabs are the views of one section.
Every address of the application belongs to exactly one item;
``tests/test_interface.py`` fails if one does not.

``BOARD`` is the whole sidebar as the Sidebar board of the canvas gives it,
with the approvals each item is shown for (REQ-201) and the tabs of the
Tabs board (REQ-202). An item or a tab has an address once its page is
built. The sidebar shows every item of the board, with its icon; one not yet
built is shown as Not Yet Built, with no link (REQ-420). Its tabs are not
shown until their views are built. ``GROUPS`` is what is built, and is where a
page is placed. The last group of the board, Settings and Help, stands at the
foot of the sidebar (REQ-421). ``tests/test_navigation.py`` holds the board
written out by hand.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace

from django.http import HttpRequest

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Action
from airworthiness_plus.interface.icons import icon
from airworthiness_plus.organisations import approvals
from airworthiness_plus.organisations.models import ApprovalType, Privilege

CAO, CAMO, P145 = ApprovalType.PART_CAO, ApprovalType.PART_CAMO, ApprovalType.PART_145
# Every approval of this build. The Owner of the board is not an approval: an
# organisation here always holds one, so the Owner's sidebar is not built.
EVERY: frozenset[str] = frozenset({str(CAO), str(CAMO), str(P145)})
# The approvals that carry out maintenance. A Part-CAMO manages and does not.
MAINTAINS: frozenset[str] = frozenset({str(CAO), str(P145)})


@dataclass(frozen=True)
class Tab:
    """One view of a section. ``ours`` marks a tab that is not on the Tabs board."""

    label: str
    address: str | None = None
    ours: bool = False
    action: Action = Action.VIEW_RECORDS


@dataclass(frozen=True)
class Item:
    """One item of the sidebar: a section, its first page and every address inside it.

    ``shown_for`` is the approvals the item is for: it is shown when the
    organisation holds any of them. ``ours`` marks an item that is not on
    the Sidebar board. With no address the page is not built yet.
    """

    label: str
    address: str | None = None
    shown_for: frozenset[str] = EVERY
    action: Action = Action.VIEW_RECORDS
    tabs: tuple[Tab, ...] = ()
    inside: frozenset[str] = field(default_factory=frozenset)
    ours: bool = False

    def holds(self, address: str) -> bool:
        """Return whether the page at ``address`` belongs to this section."""
        own = {self.address} | {tab.address for tab in self.tabs}
        return address in own or address in self.inside


@dataclass(frozen=True)
class Group:
    """A group of the sidebar, named as Regulation 1321/2014 names things.

    The Dashboard at the head, and Settings and Help at the foot, stand in
    groups with no name.
    """

    label: str
    items: tuple[Item, ...]


def _tabs(*labels: str) -> tuple[Tab, ...]:
    return tuple(Tab(label) for label in labels)


BOARD: tuple[Group, ...] = (
    Group("", (Item("Dashboard", "dashboard"),)),
    Group(
        "Continuing Airworthiness",
        (
            Item(
                "Modification and Repair Designs",
                "designs",
                shown_for=frozenset({str(CAMO)}),
                inside=frozenset({"design", "record_design", "progress_design"}),
                ours=True,
            ),
            Item(
                "Aircraft",
                "home",
                tabs=(
                    Tab("All Aircraft", "home"),
                    Tab("Airworthiness Reviews", "review_schedule"),
                    Tab("Transfers", "transfers"),
                    # Ours: the Part-CAO exposition's B.11 and B.12 (Procedures.md).
                    Tab("Permits to Fly", "permits", ours=True),
                    # Ours: the Part-CAO exposition's D.13 (Procedures.md).
                    Tab("Maintenance Check Flights", "check_flights", ours=True),
                ),
                inside=frozenset(
                    {
                        "plan_check_flight",
                        "check_flight",
                        "record_check_flight_result",
                        "add_flight_conditions",
                        "flight_conditions",
                        "attest_conformity",
                        "issue_permit",
                        "permit",
                        "permit_notice",
                        "add_aircraft",
                        "aircraft",
                        "aircraft_details",
                        "enter_utilisation",
                        "make_unserviceable",
                        "make_serviceable",
                        "change_owner",
                        "add_counter",
                        "records_received",
                        "start_transfer",
                        "set_transfer_item",
                        "set_up_configuration",
                        "aircraft_forecast",
                        "damage_register",
                        "record_damage_drawing",
                        "damage_drawing",
                        "revise_damage_drawing",
                        "record_damage_entry",
                        "damage_entry",
                        "revise_damage_entry",
                        "technical_log",
                        "record_technical_log_flight",
                        "technical_log_flight",
                        "transcribe_technical_log_report",
                        "technical_log_report",
                        "link_technical_log_release",
                        "record_technical_log_system",
                        "record_technical_log_current_release",
                        "record_technical_log_flight_detail",
                        "aircraft_maintenance_history",
                        "aircraft_configuration",
                        "add_position",
                        "record_position",
                        "sign_baseline",
                        "baseline",
                        "programme",
                        "set_up_programme",
                        "add_task",
                        "record_review",
                        "add_departure",
                        "departure_copy_sent",
                        "withdraw_departure",
                        "start_annual_review",
                        "note_annual_review",
                        "complete_annual_review",
                        "record_work",
                        "retire_task",
                        "record_release",
                        "directive_status",
                        "decide_directive",
                        "comply_directive",
                        "terminate_directive",
                        "aircraft_data",
                        "aircraft_review",
                        "record_certificate",
                        "start_review",
                        "review",
                        "review_details",
                        "issue_certificate",
                        "record_review_item",
                        "close_review_finding",
                        "certificate",
                        "void_certificate",
                        "extend_certificate",
                        "certificate_copy_sent",
                        "extension_copy_sent",
                        "export_aircraft",
                    }
                ),
            ),
            Item(
                "Defects",
                "defects",
                tabs=(
                    Tab("Open and Deferred", "defects"),
                    Tab("Repeat Defects", "repeat_defects"),
                    # Ours: the Part-CAO exposition's D.2 (Procedures.md).
                    Tab("Minimum Equipment Lists", "equipment_lists", ours=True),
                ),
                inside=frozenset(
                    {"record_defect", "defect", "close_defect", "record_repeat_action"}
                    | {
                        "add_equipment_list",
                        "equipment_list",
                        "notify_equipment_list",
                        "add_equipment_item",
                        "link_list_deferral",
                    }
                ),
            ),
            Item("Maintenance Programmes", "programmes"),
            Item(
                "Aircraft Configuration",
                "components",
                tabs=(
                    Tab("Components and Life Limits", "components"),
                    Tab("Airworthiness Directives", "directives"),
                    Tab("Modifications and Repairs", "modifications"),
                    Tab("Weight and Balance", "weight_and_balance"),
                ),
                inside=frozenset(
                    {
                        "add_component",
                        "component",
                        "fit_component",
                        "remove_component",
                        "review_component",
                        "component_life_from",
                        "change_component_limit",
                        "add_directive",
                        "add_directive_source",
                        "check_directive_source",
                        "record_change",
                        "embody_change",
                        "record_bulletin",
                        "decide_bulletin",
                        "record_weighing",
                        "record_weight_schedule",
                    }
                ),
            ),
            Item(
                "Release to Service",
                "release_to_service",
                shown_for=MAINTAINS,
                inside=frozenset(
                    {
                        "record_release_certificate",
                        "release_certificate",
                        "record_historical_release_evidence",
                    }
                ),
            ),
            Item(
                "Contracts",
                "contracts",
                inside=frozenset(
                    {
                        "draw_up_contract",
                        "contract",
                        "end_contract",
                        "contract_authority_told",
                        "add_work_order",
                        "close_work_order",
                    }
                ),
            ),
        ),
    ),
    Group(
        "Management System",
        (
            Item(
                "Concessions",
                "concessions",
                shown_for=frozenset({str(P145)}),
                inside=frozenset({"concession", "record_concession", "progress_concession"}),
                ours=True,
            ),
            # The board shows these two to Part-CAMO and Part-145. Decisions.md, Canvas
            # Build, decision 5, shows them to Part-CAO as well.
            Item(
                "Hazard Log",
                "hazard_log",
                inside=frozenset(
                    {
                        "add_hazard",
                        "hazard",
                        "hazard_second_assessment",
                        "endorse_hazard",
                        "review_hazard",
                        "add_hazard_action",
                    }
                ),
            ),
            Item(
                "Safety Reports",
                "safety_reports",
                inside=frozenset(
                    {
                        "safety_report",
                        "report_safety_issue",
                        "assess_safety_report",
                        "safety_feedback",
                    }
                ),
            ),
            Item(
                "Occurrence Reports",
                "occurrences",
                inside=frozenset(
                    {
                        "occurrence",
                        "add_occurrence",
                        "add_occurrence_sending",
                        "occurrence_follow_up",
                    }
                ),
            ),
            Item(
                "Compliance Monitoring",
                "compliance_monitoring",
                inside=frozenset(
                    {
                        "add_audit_cycle",
                        "plan_audit",
                        "audit",
                        "complete_audit",
                        "raise_finding",
                        "finding",
                        "finding_response",
                        "accept_finding_plan",
                        "verify_finding",
                        "add_finding_action",
                    }
                ),
            ),
            Item(
                "Actions",
                "actions",
                inside=frozenset({"action", "action_done", "verify_action"}),
            ),
        ),
    ),
    Group(
        "Planning",
        (
            Item(
                "External Working Teams",
                "external_teams",
                shown_for=frozenset({str(P145)}),
                inside=frozenset({"external_team", "record_external_team"}),
                ours=True,
            ),
            Item(
                "Work Packages",
                "work_packages",
                shown_for=MAINTAINS,
                inside=frozenset(
                    {
                        "work_package",
                        "maintenance_history",
                        "build_work_package",
                        "link_package_order",
                        "add_work_card",
                        "issue_work_package",
                        "assign_tooling_approval",
                        "complete_work_card",
                        "attest_work_card",
                        "sign_work_card_step",
                        "inspect_work_card",
                        "release_work_package",
                    }
                ),
            ),
            Item(
                "Staffing and Capacity",
                "staffing_plan",
                tabs=(
                    Tab("Staffing Plan", "staffing_plan"),
                    Tab("Load and Capacity", "load_and_capacity"),
                    Tab("Staff Roster", "staff_roster"),
                    Tab("Dispatch", "dispatch_board"),
                ),
                inside=frozenset(
                    {
                        "record_staffing_hours",
                        "review_staffing_plan",
                        "record_staffing_shortfall",
                        "record_staff_absence",
                        "add_roster_shift",
                        "dispatch_assign",
                        "dispatch_move",
                        "dispatch_break",
                        "dispatch_turnaround",
                        "withdraw_roster_shift",
                        "publish_roster",
                        "record_handover",
                        "acknowledge_handover",
                    }
                ),
            ),
        ),
    ),
    Group(
        "Logistics",
        (
            Item(
                "Goods In",
                "goods_in",
                shown_for=MAINTAINS,
                tabs=(Tab("Receiving Inspection", "goods_in"),),
                inside=frozenset(
                    {
                        "goods_receipt",
                        "receive_item",
                        "record_receiving_check",
                        "record_receiving_disposition",
                    }
                ),
            ),
            Item(
                "Stores",
                "stores_stock",
                shown_for=MAINTAINS,
                tabs=(
                    Tab("Stock", "stores_stock"),
                    Tab("Quarantine and Scrap", "quarantine_register"),
                    # Ours: the Part-CAO exposition's C.8 (Procedures.md).
                    Tab("Fabricated Parts", "fabricated_parts", ours=True),
                ),
                inside=frozenset(
                    {
                        "list_fabrication_scope",
                        "record_fabrication",
                        "fabricated_part",
                        "inspect_fabricated_part",
                        "quarantine_add",
                        "quarantine_item",
                        "quarantine_decide",
                        "quarantine_complete",
                        "quarantine_name",
                        "quarantine_end",
                        "stock_entry",
                        "stores_lookup_exercise",
                        "store_locations",
                        "stores_disposition",
                        "add_store_location",
                        "resolve_stock",
                        "post_stock",
                        "move_stock",
                        "custody_appointments",
                        "add_custody_appointment",
                        "withdraw_custody_appointment",
                        "reserve_stock",
                        "approve_stock_substitution",
                        "release_stock_reservation",
                        "issue_reserved_stock",
                        "return_issued_stock",
                        "quarantine_stock",
                        "count_stock",
                        "adjust_stock",
                    }
                ),
            ),
            Item(
                "Tools and Equipment",
                "tool_register",
                shown_for=MAINTAINS,
                tabs=(
                    Tab("Register", "tool_register"),
                    Tab("Service Providers", "tool_providers"),
                    Tab("Alternative Tooling", "alternative_tooling"),
                    Tab("Tooling Need Evaluations", "tooling_needs"),
                ),
                inside=frozenset(
                    {
                        "start_alternative",
                        "alternative_tool",
                        "alternative_step",
                        "alternative_decision",
                        "start_evaluation",
                        "tooling_evaluation",
                        "add_tooling_need",
                        "tool_record",
                        "tool_issue",
                        "issue_tool",
                        "tool_pre_use_inspection",
                        "tool_actual_use",
                        "tool_return",
                        "record_historical_tool_claim",
                        "tool_impact_case",
                        "tool_impact_search",
                        "record_tool_impact_candidate",
                        "tool_impact_candidate",
                        "tool_impact_disposition",
                        "tool_impact_follow_up",
                        "verify_tool_impact_follow_up",
                        "close_tool_impact",
                        "reopen_tool_impact",
                        "tool_provider",
                        "authorise_tool_provider",
                        "calibration_order",
                        "calibration_movement",
                        "place_calibration_order",
                        "calibration_certificate",
                        "record_calibration_certificate",
                        "record_calibration_result",
                        "decide_calibration_certificate",
                        "reinstate_calibrated_tool",
                        "add_tool",
                        "add_tool_control",
                        "add_tool_event",
                        "tool_delegations",
                        "add_tool_delegation",
                        "withdraw_tool_delegation",
                    }
                ),
            ),
            Item(
                "Suppliers",
                "suppliers",
                shown_for=MAINTAINS,
                inside=frozenset(
                    {"supplier", "add_supplier", "evaluate_supplier", "assess_subcontractor"}
                ),
            ),
        ),
    ),
    Group(
        "People",
        (
            Item(
                "Staff",
                "staff",
                tabs=(Tab("All Staff", "staff"), Tab("Organisation Chart", "organisation_chart")),
                inside=frozenset(
                    {"add_person", "person", "change_person", "add_recurrent_training"}
                ),
            ),
            Item(
                "Authorisations",
                "review_staff",
                tabs=(Tab("Authorisations", "review_staff"), Tab("Recency", "staff_recency")),
                inside=frozenset(
                    {
                        "add_review_staff",
                        "record_review_authorisation",
                        "update_involvement",
                        "record_restoration",
                        "add_maintenance_authorisation",
                        "maintenance_experience",
                        "record_maintenance_experience",
                        "withdraw_maintenance_experience",
                        "withdraw_maintenance_authorisation",
                    }
                ),
            ),
        ),
    ),
    Group(
        "Training",
        (
            Item(
                "Recurrent Training",
                "recurrent_training",
                inside=frozenset(
                    {
                        "record_training",
                        "book_training",
                        "record_not_required",
                        "end_not_required",
                        "change_training_cycle",
                    }
                ),
            ),
            Item(
                "Aircraft Maintenance Licence",
                "basic_examinations",
                tabs=(
                    Tab("Basic Examinations", "basic_examinations"),
                    Tab("Experience Logbook", "experience_logbook"),
                    Tab("Type Training", "type_training"),
                    Tab("On the Job Training", "on_the_job_training"),
                ),
                inside=frozenset(
                    {
                        "record_licence_aim",
                        "record_category_held",
                        "record_examination",
                        "record_examination_result",
                        "record_employment",
                        "confirm_employment",
                        "end_employment",
                        "record_experience_entry",
                        "countersign_experience_entry",
                        "experience_logbook_application",
                        "experience_logbook_csv",
                        "record_type_course",
                        "record_course_results",
                        "record_type_examination",
                        "designate_training_staff",
                        "end_designation",
                        "start_task_programme",
                        "record_task",
                        "countersign_task",
                        "record_recommendation",
                        "record_final_assessment",
                        "set_training_rules",
                    }
                ),
            ),
            Item(
                "Competency Assessments",
                "competency_assessments",
                inside=frozenset(
                    [
                        "start_assessment",
                        "assessment_standard",
                        "competency_form",
                        "assessment_checks",
                        "assessment_question",
                        "assessment_observation",
                        "assessment_verdict",
                        "assessment_candidate",
                        "assessment_support",
                        "assessment_progress",
                        "assessment_ability",
                    ]
                ),
            ),
        ),
    ),
    Group(
        "Documentation",
        (
            Item(
                "Manuals and Procedures",
                "manuals",
                inside=frozenset(
                    {
                        "add_document",
                        "document",
                        "change_document",
                        "start_revision",
                        "exposition",
                    }
                ),
            ),
            Item(
                "Procedures by Approval",
                "procedures_by_approval",
                shown_for=frozenset({str(CAMO), str(P145)}),
                ours=True,
            ),
            Item(
                "Maintenance Data",
                "maintenance_data",
                inside=frozenset(
                    {
                        "add_data",
                        "data_set",
                        "add_revision",
                        "holding_basis",
                        "add_data_query",
                        "data_query",
                        "follow_up_query",
                        "record_check",
                        "customer_status",
                        "end_holding",
                    }
                ),
            ),
            Item(
                "Revisions",
                "revisions",
                inside=frozenset(
                    {
                        "put_revision_in_review",
                        "return_revision_to_draft",
                        "record_revision_approval",
                        "issue_revision",
                        "withdraw_revision",
                        "record_revision_sent",
                    }
                ),
            ),
            Item(
                "Required Reading",
                "required_reading",
                inside=frozenset({"assign_reading", "acknowledge_reading"}),
            ),
            Item("Notices", "notices", inside=frozenset({"issue_notice", "notice"})),
            # Ours: the Part-145 exposition's 2.27, 145.A.45(c) (Procedures.md, Phase 10).
            Item(
                "Data Inaccuracy Reports",
                "data_inaccuracies",
                shown_for=frozenset({str(P145)}),
                inside=frozenset(
                    {"report_data_inaccuracy", "data_inaccuracy", "follow_up_data_inaccuracy"}
                ),
                ours=True,
            ),
        ),
    ),
    Group(
        "Organisation",
        (
            Item(
                "Approval and Scope",
                "organisation",
                inside=frozenset(
                    {
                        "record_records_approval",
                        "record_parallel_run",
                        "set_approval_privileges",
                        "add_scope_line",
                        "remove_scope_line",
                    }
                ),
            ),
            Item(
                "Changes",
                "organisation_changes",
                inside=frozenset({"add_organisation_change", "record_change_evidence"}),
            ),
            Item(
                "Oversight",
                "authority_oversight",
                inside=frozenset(
                    {
                        "add_authority_audit",
                        "record_audit_evidence",
                        "raise_authority_finding",
                        "record_authority_response",
                    }
                ),
            ),
            # Records and Users are ours: the acceptance records of CAP 562 C-90
            # and the accounts of REQ-005 (Decisions.md, Interface).
            Item(
                "Records",
                "imports",
                tabs=(
                    Tab("Import", "imports", ours=True),
                    Tab(
                        "Records Export", "records_export", ours=True, action=Action.EXPORT_RECORDS
                    ),
                    Tab("Problem Log", "problem_log", ours=True),
                ),
                inside=frozenset(
                    {
                        "load_import",
                        "import_report",
                        "check_import",
                        "export_organisation",
                        "add_problem",
                        "add_problem_note",
                    }
                ),
                ours=True,
            ),
            Item(
                "Users",
                "users",
                action=Action.MANAGE_USERS_AND_ROLES,
                tabs=(
                    Tab("Users", "users", ours=True),
                    Tab("Access Log", "access_log", ours=True),
                ),
                inside=frozenset(
                    {
                        "add_user",
                        "set_user_roles",
                        "set_user_active",
                        "reset_user_password",
                        "reset_user_second_factor",
                        "end_user_sessions",
                    }
                ),
                ours=True,
            ),
        ),
    ),
    Group(
        "Commercial",
        (
            Item(
                "Marketplace",
                "marketplace",
                inside=frozenset(
                    {
                        "marketplace_listing",
                        "prepare_outgoing_enquiry",
                        "outgoing_enquiry",
                        "mark_enquiry_sent",
                    }
                ),
            ),
            Item(
                "Enquiries and Quotes",
                "enquiries",
                tabs=(Tab("Enquiries", "enquiries"), Tab("Quotes", "quotes")),
                inside=frozenset(
                    {
                        "record_enquiry",
                        "enquiry",
                        "reply_enquiry",
                        "close_enquiry",
                        "write_quote",
                        "quote",
                        "accept_quote",
                        "decline_quote",
                    }
                ),
            ),
            Item(
                "Customers",
                "customers",
                inside=frozenset({"add_customer", "customer", "change_customer"}),
            ),
            Item(
                "Invoices",
                "invoices",
                inside=frozenset(
                    {
                        "invoice",
                        "raise_invoice",
                        "record_payment",
                        "void_invoice",
                        "withdraw_payment",
                    }
                ),
            ),
        ),
    ),
    Group(
        "",
        (
            Item(
                "Settings",
                "settings",
                tabs=(Tab("Organisation", "settings"), Tab("Planning", "planning_settings")),
                inside=frozenset(
                    {
                        "record_bank_holiday",
                        "record_shift_pattern",
                        "record_staffing_minimum",
                        "change_planning_settings",
                        "change_organisation_details",
                        "record_approval_held",
                        "end_approval_held",
                        "set_lead_times",
                        "set_reweigh_threshold",
                        "set_deferral_limits",
                        "commercial_settings",
                        "change_commercial_settings",
                    }
                ),
            ),
            Item("Help", "help"),
        ),
    ),
)


def _built(board: tuple[Group, ...]) -> tuple[Group, ...]:
    """Return the groups, items and tabs of ``board`` whose pages exist."""
    groups = []
    for group in board:
        items = tuple(
            replace(item, tabs=tuple(tab for tab in item.tabs if tab.address is not None))
            for item in group.items
            if item.address is not None
        )
        if items:
            groups.append(Group(group.label, items))
    return tuple(groups)


# What is built: the sidebar a user may be shown.
GROUPS: tuple[Group, ...] = _built(BOARD)

# Pages that belong to the person, not to a section.
OUTSIDE = frozenset(
    {
        "sign_in",
        "passkey_sign_in",
        "passkey_settings",
        "display_settings",
        "add_passkey",
        "remove_passkey",
        "verify_passkey",
        "code",
        "set_up",
        "sign_out",
        "change_password",
        "end_other_sessions",
        "end_session",
    }
)


def place(address: str) -> tuple[Group, Item] | None:
    """Return the group and item the page at ``address`` belongs to."""
    for group in GROUPS:
        for item in group.items:
            if item.holds(address):
                return group, item
    return None


def shown(
    groups: Iterable[Group], *, approvals: Iterable[str], may: Callable[[Action], bool]
) -> list[tuple[str, list[Item]]]:
    """Return the groups and items to show: for an approval held, to a role that may.

    A group with no item left is not shown (REQ-201).
    """
    held = frozenset(approvals)
    found = []
    for group in groups:
        items = [item for item in group.items if item.shown_for & held and may(item.action)]
        if items:
            found.append((group.label, items))
    return found


def navigation(request: HttpRequest) -> dict[str, object]:
    """Give every page its sidebar, its breadcrumb and its section tabs."""
    from airworthiness_plus.commercial.marketplace import available

    user = request.user
    if not isinstance(user, User):
        return {"page_title": "Sign In", "display": []}
    match = request.resolver_match
    address = match.url_name if match and match.url_name else ""
    found = place(address)
    held = approvals.types_held(user.organisation)
    # Every item of the board, built or not (REQ-420); the foot apart (REQ-421).
    groups = BOARD
    if (
        ApprovalType.PART_145 not in held
        and Privilege.MAINTENANCE not in user.organisation.privileges
    ):
        groups = tuple(group for group in groups if group.label != "Logistics")
    foot = BOARD[-1]
    entries = [
        (
            label,
            [
                (
                    item,
                    found is not None and item.label == found[1].label,
                    icon(item.label),
                )
                for item in items
                if item.address != "marketplace" or available(request)
            ],
        )
        for label, items in shown(
            tuple(group for group in groups if group is not foot),
            approvals=held,
            may=user.may,
        )
    ]
    sidebar_foot = [
        (item, found is not None and item.label == found[1].label, icon(item.label))
        for _, items in shown((foot,), approvals=held, may=user.may)
        for item in items
    ]
    tabs: list[tuple[Tab, bool]] = []
    # One tab is no choice of views, so it is not shown.
    available_tabs = [tab for tab in found[1].tabs if user.may(tab.action)] if found else []
    if len(available_tabs) > 1 and address in {tab.address for tab in available_tabs}:
        tabs = [(tab, tab.address == address) for tab in available_tabs]
    # The title of a page that names none of its own: its view, or its section
    # (WCAG 2.2 SC 2.4.2, REQ-393). A page with its own title block overrides it.
    current = [tab.label for tab, chosen in tabs if chosen]
    title = current[0] if current else found[1].label if found else "Your Account"
    return {
        "sidebar": entries,
        "sidebar_foot": sidebar_foot,
        "sidebar_addresses": {
            item.address for _, items in entries for item, _, _ in items if item.address
        }
        | {item.address for item, _, _ in sidebar_foot if item.address},
        "place": found,
        "section_tabs": tabs,
        "page_title": title,
        "display": user.display(),
    }
