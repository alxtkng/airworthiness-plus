"""Where each page sits: the sidebar, the breadcrumb and the section tabs (REQ-196).

One element for each job (design-system/README.md, Navigation). The sidebar
is global navigation, one item for each section. The breadcrumb says where
the page is and ends at the section. The tabs are the views of one section.
Every address of the application belongs to exactly one item;
``tests/test_interface.py`` fails if one does not.

``BOARD`` is the whole sidebar as the Sidebar board of the canvas gives it,
with the approvals each item is shown for (REQ-201) and the tabs of the
Tabs board (REQ-202). An item or a tab has an address once its page is
built; until then it is recorded here and not shown. ``GROUPS`` is what is
built. ``tests/test_navigation.py`` holds the board written out by hand.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace

from django.http import HttpRequest

from airworthiness_plus.accounts.models import User
from airworthiness_plus.accounts.roles import Action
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
    icon: str = ""

    @property
    def icon_path(self) -> str:
        """Return the SVG path data for this item's sidebar icon."""
        return ICONS.get(self.icon, "")

    def holds(self, address: str) -> bool:
        """Return whether the page at ``address`` belongs to this section."""
        own = {self.address} | {tab.address for tab in self.tabs}
        return address in own or address in self.inside


ICONS: dict[str, str] = {
    "home": "M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z",
    "aircraft": "M22 2L11 13M22 2l-7 20-4-9-9-4z",
    "hazard": "M12 3l10 18H2zM12 10v4M12 17.5v.01",
    "defect": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 8v5M12 16.5v.01",
    "programme": "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3",
    "directive": "M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6zM9 12l2 2 4-4",
    "repeat": "M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4",
    "report": "M4 4h16v12H9l-5 4z",
    "audit": "M9 12l2 2 4-4M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
    "workpackage": "M8 4h8v3H8zM6 6H5v15h14V6h-1M9 12h6M9 16h4",
    "actions": "M10 6h10M10 12h10M10 18h10M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2",
    "planning": "M4 5h16v16H4zM4 10h16M9 3v4M15 3v4",
    "parts": "M3 7l9-4 9 4-9 4zM3 7v10l9 4 9-4V7M12 11v10",
    "tools": (
        "M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.8-.7-.7-2.8z"
    ),
    "people": "M16 21v-2a4 4 0 0 0-8 0v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    "settings": "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M9 10v4M17 16v4",
    "market": (
        "M4 9l1.5-5h13L20 9M4 9h16v2a3 3 0 0 1-5.3 2 3 3 0 0 1-5.4 0"
        "A3 3 0 0 1 4 11zM5 13v8h14v-8M10 21v-5h4v5"
    ),
    "release": "M5 12l5 5L20 7",
    "contract": "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h4",
    "occurrence": "M12 3v4M12 17v4M3 12h4M17 12h4M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    "goodsin": "M4 13h4l2 3h4l2-3h4M4 13l2-8h12l2 8v6H4zM12 3v7M9 7l3 3 3-3",
    "supplier": (
        "M3 7h11v10H3zM14 10h4l3 3v4h-7M7 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z"
        "M17 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z"
    ),
    "badge": "M4 5h16v14H4zM9 11a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM6 16a3 3 0 0 1 6 0M14 9h4M14 13h4",
    "training": "M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5",
    "approval": (
        "M12 3l2.5 2 3.2-.3.8 3.1 2.7 1.8-1.3 2.9 1.3 2.9-2.7 1.8-.8 3.1-3.2-.3"
        "L12 21l-2.5-2-3.2.3-.8-3.1-2.7-1.8 1.3-2.9-1.3-2.9 2.7-1.8.8-3.1 3.2.3z"
        "M9 12l2 2 4-4"
    ),
    "manual": "M4 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4zM20 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z",
    "reading": "M4 5h10v14H4zM7 9h4M7 12h4M14 15l2 2 4-4",
    "notice": "M4 10v4h3l6 4V6l-6 4zM17 9a4 4 0 0 1 0 6",
    "help": (
        "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z"
        "M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6M12 17v.01"
    ),
}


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
    Group("", (Item("Dashboard", "dashboard", icon="home"),)),
    Group(
        "Continuing Airworthiness",
        (
            Item(
                "Aircraft",
                "home",
                tabs=(
                    Tab("All Aircraft", "home"),
                    Tab("Airworthiness Reviews", "review_schedule"),
                    Tab("Transfers", "transfers"),
                ),
                inside=frozenset(
                    {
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
                icon="aircraft",
            ),
            Item(
                "Defects",
                "defects",
                tabs=(
                    Tab("Open and Deferred", "defects"),
                    Tab("Repeat Defects", "repeat_defects"),
                ),
                inside=frozenset(
                    {"record_defect", "defect", "close_defect", "record_repeat_action"}
                ),
                icon="defect",
            ),
            Item("Maintenance Programmes", "programmes", icon="programme"),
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
                icon="directive",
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
                icon="release",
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
                icon="contract",
            ),
        ),
    ),
    Group(
        "Management System",
        (
            # The board shows these two to Part-CAMO and Part-145. Decisions.md, Canvas
            # Build, decision 5, shows them to Part-CAO as well.
            Item(
                "Hazard Log",
                "hazards",
                inside=frozenset({"add_hazard", "hazard_detail", "close_hazard"}),
                icon="hazard",
            ),
            Item("Safety Reports", icon="report"),
            Item("Occurrence Reports", icon="occurrence"),
            Item(
                "Compliance Monitoring",
                "compliance_monitoring",
                inside=frozenset(
                    {
                        "plan_compliance_audit",
                        "complete_compliance_audit",
                        "raise_compliance_finding",
                        "compliance_finding",
                        "verify_compliance_finding",
                        "compliance_controls",
                        "compliance_engagements",
                        "compliance_engagement_detail",
                    }
                ),
                icon="audit",
            ),
            Item("Actions", "actions", icon="actions"),
        ),
    ),
    Group(
        "Planning",
        (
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
                icon="workpackage",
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
                icon="planning",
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
                icon="goodsin",
            ),
            Item(
                "Stores",
                "stores_stock",
                shown_for=MAINTAINS,
                tabs=(Tab("Stock", "stores_stock"), *_tabs("Quarantine and Scrap")),
                inside=frozenset(
                    {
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
                icon="parts",
            ),
            Item(
                "Tools and Equipment",
                "tool_register",
                shown_for=MAINTAINS,
                tabs=(
                    Tab("Register", "tool_register"),
                    Tab("Service Providers", "tool_providers"),
                    *_tabs("Alternative Tooling", "Tooling Need Evaluations"),
                ),
                inside=frozenset(
                    {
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
                icon="tools",
            ),
            Item(
                "Suppliers",
                "suppliers",
                shown_for=MAINTAINS,
                inside=frozenset(
                    {"supplier", "add_supplier", "evaluate_supplier", "assess_subcontractor"}
                ),
                icon="supplier",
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
                icon="people",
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
                icon="badge",
            ),
        ),
    ),
    Group(
        "Training",
        (
            Item("Recurrent Training", icon="repeat"),
            Item(
                "Aircraft Maintenance Licence",
                tabs=_tabs(
                    "Basic Examinations",
                    "Experience Logbook",
                    "Type Training",
                    "On the Job Training",
                ),
                icon="training",
            ),
            Item("Competency Assessments", icon="audit"),
        ),
    ),
    Group(
        "Documentation",
        (
            Item("Manuals and Procedures", icon="manual"),
            Item(
                "Maintenance Data",
                "maintenance_data",
                inside=frozenset(
                    {
                        "add_data",
                        "data_set",
                        "add_revision",
                        "record_check",
                        "customer_status",
                        "end_holding",
                    }
                ),
                icon="manual",
            ),
            Item("Revisions", icon="repeat"),
            Item("Required Reading", icon="reading"),
            Item("Notices", icon="notice"),
        ),
    ),
    Group(
        "Organisation",
        (
            Item(
                "Approval and Scope",
                "organisation",
                inside=frozenset({"record_records_approval", "record_parallel_run"}),
                icon="approval",
            ),
            Item("Changes", icon="repeat"),
            Item("Oversight", icon="audit"),
            # Records and Users are ours: the acceptance records of CAP 562 C-90
            # and the accounts of REQ-005 (Decisions.md, Interface).
            Item(
                "Records",
                "imports",
                tabs=(
                    Tab("Import", "imports", ours=True),
                    Tab("Records Export", "records_export", ours=True),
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
                icon="programme",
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
                icon="people",
            ),
        ),
    ),
    Group(
        "Commercial",
        (
            Item("Marketplace", icon="market"),
            Item("Enquiries and Quotes", tabs=_tabs("Enquiries", "Quotes"), icon="report"),
            Item(
                "Customers",
                "customers",
                inside=frozenset({"add_customer", "customer", "change_customer"}),
                icon="people",
            ),
            Item("Invoices", icon="programme"),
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
                    }
                ),
                icon="settings",
            ),
            Item("Help", icon="help"),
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
        "api_grc_summary",
        "api_grc_hazards",
        "api_grc_controls",
        "api_grc_clauses",
        "api_grc_engagements",
        "api_grc_capa_items",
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
    user = request.user
    if not isinstance(user, User):
        return {"page_title": "Sign In", "display": []}
    match = request.resolver_match
    address = match.url_name if match and match.url_name else ""
    found = place(address)
    held = approvals.types_held(user.organisation)
    groups = GROUPS
    if (
        ApprovalType.PART_145 not in held
        and Privilege.MAINTENANCE not in user.organisation.privileges
    ):
        groups = tuple(group for group in groups if group.label != "Logistics")
    sidebar = [
        (label, [(item, found is not None and item is found[1]) for item in items])
        for label, items in shown(groups, approvals=held, may=user.may)
    ]
    tabs: list[tuple[Tab, bool]] = []
    # One tab is no choice of views, so it is not shown.
    if found and len(found[1].tabs) > 1 and address in {tab.address for tab in found[1].tabs}:
        tabs = [(tab, tab.address == address) for tab in found[1].tabs]
    # The title of a page that names none of its own: its view, or its section
    # (WCAG 2.2 SC 2.4.2, REQ-393). A page with its own title block overrides it.
    current = [tab.label for tab, chosen in tabs if chosen]
    title = current[0] if current else found[1].label if found else "Your Account"
    return {
        "sidebar": sidebar,
        "place": found,
        "section_tabs": tabs,
        "page_title": title,
        "display": user.display(),
    }
