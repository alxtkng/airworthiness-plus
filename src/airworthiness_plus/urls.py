"""Addresses of the application."""

from django.urls import URLPattern, URLResolver, path

from airworthiness_plus.acceptance import views as acceptance
from airworthiness_plus.accounts import passkey_views
from airworthiness_plus.accounts import user_views as users
from airworthiness_plus.accounts import views as accounts
from airworthiness_plus.aircraft import views as aircraft
from airworthiness_plus.check_flights import views as check_flights
from airworthiness_plus.commercial import invoice_views, marketplace_views
from airworthiness_plus.commercial import views as commercial
from airworthiness_plus.approval_procedures.urls import urlpatterns as approval_procedures
from airworthiness_plus.components import views as components
from airworthiness_plus.configuration import views as configuration
from airworthiness_plus.contracts import views as contracts
from airworthiness_plus.customers import views as customers
from airworthiness_plus.dashboard import views as dashboard
from airworthiness_plus.defects import aircraft_records, maintenance_history
from airworthiness_plus.defects import views as defects
from airworthiness_plus.directives import views as directives
from airworthiness_plus.equipment_lists import views as equipment_lists
from airworthiness_plus.documentation import views as documentation
from airworthiness_plus.exports import views as exports
from airworthiness_plus.fabrication import views as fabrication
from airworthiness_plus.help import views as help_views
from airworthiness_plus.imports import views as imports
from airworthiness_plus.licensing.urls import urlpatterns as licensing_urls
from airworthiness_plus.logistics import allocation_views
from airworthiness_plus.logistics import quarantine_views as quarantine
from airworthiness_plus.logistics import stores_views as stores
from airworthiness_plus.logistics import views as logistics
from airworthiness_plus.logistics.models import AllocationKind
from airworthiness_plus.maintenance_data import views as data
from airworthiness_plus.management_system import occurrence_views, safety_views
from airworthiness_plus.management_system import views as management
from airworthiness_plus.modifications import views as modifications
from airworthiness_plus.organisations import change_views, scope_views
from airworthiness_plus.organisations import views as settings
from airworthiness_plus.oversight import views as oversight
from airworthiness_plus.people import views as people
from airworthiness_plus.permits import views as permits
from airworthiness_plus.planning import views as planning
from airworthiness_plus.programme import views as programme
from airworthiness_plus.releases import views as releases
from airworthiness_plus.reviews import views as reviews
from airworthiness_plus.staffing import dispatch_views as dispatch
from airworthiness_plus.staffing import roster_views as roster
from airworthiness_plus.staffing import views as staffing
from airworthiness_plus.tooling import assessment_views as assessments
from airworthiness_plus.tooling import calibration_views as calibration
from airworthiness_plus.tooling import custody_views as custody
from airworthiness_plus.tooling import impact_views as impact
from airworthiness_plus.tooling import views as tooling
from airworthiness_plus.training import competency_views
from airworthiness_plus.training import views as training

urlpatterns: list[URLPattern | URLResolver] = [
    path("safety-reports/", safety_views.register, name="safety_reports"),
    path("safety-reports/report/", safety_views.report_issue, name="report_safety_issue"),
    path("safety-reports/<uuid:report_id>/", safety_views.detail, name="safety_report"),
    path(
        "safety-reports/<uuid:report_id>/assess/", safety_views.assess, name="assess_safety_report"
    ),
    path(
        "safety-reports/<uuid:report_id>/feedback/",
        safety_views.give_feedback,
        name="safety_feedback",
    ),
    path("occurrence-reports/", occurrence_views.register, name="occurrences"),
    path("occurrence-reports/add/", occurrence_views.add, name="add_occurrence"),
    path("occurrence-reports/<uuid:report_id>/", occurrence_views.detail, name="occurrence"),
    path(
        "occurrence-reports/<uuid:report_id>/sendings/add/",
        occurrence_views.add_sending,
        name="add_occurrence_sending",
    ),
    path(
        "occurrence-reports/<uuid:report_id>/follow-up/",
        occurrence_views.follow_up,
        name="occurrence_follow_up",
    ),
    # The Management System (REQ-511 to REQ-533).
    path("hazard-log/", management.hazard_log, name="hazard_log"),
    path("hazard-log/add/", management.add_hazard, name="add_hazard"),
    path("hazard-log/<uuid:hazard_id>/", management.hazard_page, name="hazard"),
    path(
        "hazard-log/<uuid:hazard_id>/second-assessment/",
        management.second_assessment,
        name="hazard_second_assessment",
    ),
    path("hazard-log/<uuid:hazard_id>/endorse/", management.endorse_hazard, name="endorse_hazard"),
    path("hazard-log/<uuid:hazard_id>/review/", management.review_hazard, name="review_hazard"),
    path(
        "hazard-log/<uuid:hazard_id>/actions/add/",
        management.add_hazard_action,
        name="add_hazard_action",
    ),
    path("actions/", management.actions_page, name="actions"),
    path("actions/<uuid:action_id>/", management.action_page, name="action"),
    path("actions/<uuid:action_id>/done/", management.action_done, name="action_done"),
    path("actions/<uuid:action_id>/verify/", management.verify_action, name="verify_action"),
    path("compliance-monitoring/", management.compliance_monitoring, name="compliance_monitoring"),
    path("compliance-monitoring/cycles/add/", management.add_audit_cycle, name="add_audit_cycle"),
    path(
        "compliance-monitoring/cycles/<uuid:cycle_id>/audits/add/",
        management.plan_audit,
        name="plan_audit",
    ),
    path("compliance-monitoring/audits/<uuid:audit_id>/", management.audit_page, name="audit"),
    path(
        "compliance-monitoring/audits/<uuid:audit_id>/complete/",
        management.complete_audit,
        name="complete_audit",
    ),
    path(
        "compliance-monitoring/audits/<uuid:audit_id>/findings/add/",
        management.raise_finding,
        name="raise_finding",
    ),
    path(
        "compliance-monitoring/findings/<uuid:finding_id>/",
        management.finding_page,
        name="finding",
    ),
    path(
        "compliance-monitoring/findings/<uuid:finding_id>/response/",
        management.finding_response,
        name="finding_response",
    ),
    path(
        "compliance-monitoring/findings/<uuid:finding_id>/accept/",
        management.accept_finding_plan,
        name="accept_finding_plan",
    ),
    path(
        "compliance-monitoring/findings/<uuid:finding_id>/verify/",
        management.verify_finding,
        name="verify_finding",
    ),
    path(
        "compliance-monitoring/findings/<uuid:finding_id>/actions/add/",
        management.add_finding_action,
        name="add_finding_action",
    ),
    # Phase 10, the Part-CAMO and Part-145 procedures (REQ-740 to REQ-779).
    *approval_procedures,
    path("goods-in/", logistics.goods_in, name="goods_in"),
    path("goods-in/receive/", logistics.receive, name="receive_item"),
    path("goods-in/<uuid:receipt_id>/", logistics.receipt, name="goods_receipt"),
    path(
        "goods-in/<uuid:receipt_id>/check/",
        logistics.record_receiving_check,
        name="record_receiving_check",
    ),
    path(
        "goods-in/<uuid:receipt_id>/dispose/",
        logistics.record_receiving_disposition,
        name="record_receiving_disposition",
    ),
    path("check-flights/", check_flights.check_flights, name="check_flights"),
    path("check-flights/plan/", check_flights.plan_check_flight, name="plan_check_flight"),
    path("check-flights/<uuid:flight_id>/", check_flights.check_flight, name="check_flight"),
    path(
        "check-flights/<uuid:flight_id>/result/",
        check_flights.record_check_flight_result,
        name="record_check_flight_result",
    ),
    path("permits/", permits.permits, name="permits"),
    path("permits/conditions/add/", permits.add_flight_conditions, name="add_flight_conditions"),
    path(
        "permits/conditions/<uuid:conditions_id>/",
        permits.flight_conditions,
        name="flight_conditions",
    ),
    path(
        "permits/conditions/<uuid:conditions_id>/attest/",
        permits.attest_conformity,
        name="attest_conformity",
    ),
    path(
        "permits/attestations/<uuid:attestation_id>/issue/",
        permits.issue_permit,
        name="issue_permit",
    ),
    path("permits/<uuid:permit_id>/", permits.permit, name="permit"),
    path("permits/<uuid:permit_id>/notice/", permits.permit_notice, name="permit_notice"),
    path("stores/", logistics.stores_stock, name="stores_stock"),
    path("stores/fabricated/", fabrication.fabricated_parts, name="fabricated_parts"),
    path(
        "stores/fabricated/scope/",
        fabrication.list_fabrication_scope,
        name="list_fabrication_scope",
    ),
    path("stores/fabricated/add/", fabrication.record_fabrication, name="record_fabrication"),
    path("stores/fabricated/<uuid:part_id>/", fabrication.fabricated_part, name="fabricated_part"),
    path(
        "stores/fabricated/<uuid:part_id>/inspect/",
        fabrication.inspect_fabricated_part,
        name="inspect_fabricated_part",
    ),
    path("stores/quarantine/", quarantine.quarantine_register, name="quarantine_register"),
    path("stores/quarantine/add/", quarantine.quarantine_add, name="quarantine_add"),
    path("stores/quarantine/<uuid:item_id>/", quarantine.quarantine_item, name="quarantine_item"),
    path(
        "stores/quarantine/<uuid:item_id>/decide/",
        quarantine.quarantine_decide,
        name="quarantine_decide",
    ),
    path(
        "stores/quarantine/<uuid:item_id>/complete/",
        quarantine.quarantine_complete,
        name="quarantine_complete",
    ),
    path(
        "stores/quarantine/responsibilities/add/",
        quarantine.quarantine_name,
        name="quarantine_name",
    ),
    path(
        "stores/quarantine/responsibilities/<uuid:responsibility_id>/end/",
        quarantine.quarantine_end,
        name="quarantine_end",
    ),
    path("stores/<uuid:stock_id>/", logistics.stock_entry, name="stock_entry"),
    path(
        "stores/lookup-exercise/", logistics.stores_lookup_exercise, name="stores_lookup_exercise"
    ),
    path("tools/<uuid:tool_id>/issue/", custody.issue_tool, name="issue_tool"),
    path("tools/<uuid:tool_id>/claim/", custody.record_claim, name="record_historical_tool_claim"),
    path("tools/issues/<uuid:issue_id>/", custody.issue_record, name="tool_issue"),
    path(
        "tools/issues/<uuid:issue_id>/inspect/",
        custody.record_inspection,
        name="tool_pre_use_inspection",
    ),
    path("tools/issues/<uuid:issue_id>/use/", custody.record_use, name="tool_actual_use"),
    path("tools/issues/<uuid:issue_id>/return/", custody.return_tool, name="tool_return"),
    path(
        "work-packages/<uuid:package_id>/approval/",
        custody.assign_approval,
        name="assign_tooling_approval",
    ),
    path("tools/impact/<uuid:case_id>/", impact.case_detail, name="tool_impact_case"),
    path("tools/impact/<uuid:case_id>/search/", impact.record_search, name="tool_impact_search"),
    path(
        "tools/impact/<uuid:case_id>/candidate/",
        impact.record_candidate,
        name="record_tool_impact_candidate",
    ),
    path(
        "tools/impact/<uuid:case_id>/candidates/<uuid:candidate_id>/",
        impact.candidate_detail,
        name="tool_impact_candidate",
    ),
    path(
        "tools/impact/<uuid:case_id>/candidates/<uuid:candidate_id>/disposition/",
        impact.record_disposition,
        name="tool_impact_disposition",
    ),
    path(
        "tools/impact/<uuid:case_id>/candidates/<uuid:candidate_id>/follow-up/",
        impact.record_follow_up,
        name="tool_impact_follow_up",
    ),
    path(
        "tools/impact/<uuid:case_id>/candidates/<uuid:candidate_id>/follow-ups/<uuid:follow_up_id>/verify/",
        impact.verify_follow_up,
        name="verify_tool_impact_follow_up",
    ),
    path("tools/impact/<uuid:case_id>/close/", impact.close_case, name="close_tool_impact"),
    path("tools/impact/<uuid:case_id>/reopen/", impact.reopen_case, name="reopen_tool_impact"),
    path("tools/providers/", calibration.providers, name="tool_providers"),
    path(
        "tools/providers/authorise/", calibration.authorise_provider, name="authorise_tool_provider"
    ),
    path("tools/providers/<uuid:provider_id>/", calibration.provider, name="tool_provider"),
    path("tools/orders/<uuid:order_id>/", calibration.order, name="calibration_order"),
    path(
        "tools/orders/<uuid:order_id>/movement/",
        calibration.record_movement,
        name="calibration_movement",
    ),
    path(
        "tools/orders/<uuid:order_id>/certificate/",
        calibration.record_certificate,
        name="record_calibration_certificate",
    ),
    path(
        "tools/orders/<uuid:order_id>/reinstate/",
        calibration.reinstate,
        name="reinstate_calibrated_tool",
    ),
    path(
        "tools/orders/<uuid:order_id>/certificates/<uuid:certificate_id>/",
        calibration.certificate,
        name="calibration_certificate",
    ),
    path(
        "tools/orders/<uuid:order_id>/certificates/<uuid:certificate_id>/result/",
        calibration.record_result,
        name="record_calibration_result",
    ),
    path(
        "tools/orders/<uuid:order_id>/certificates/<uuid:certificate_id>/decision/",
        calibration.decide_certificate,
        name="decide_calibration_certificate",
    ),
    path(
        "tools/<uuid:tool_id>/calibration/", calibration.place_order, name="place_calibration_order"
    ),
    path("stores/locations/", stores.store_locations, name="store_locations"),
    path("stores/locations/add/", stores.add_store_location, name="add_store_location"),
    path(
        "stores/dispositions/<uuid:disposition_id>/",
        stores.stores_disposition,
        name="stores_disposition",
    ),
    path(
        "stores/dispositions/<uuid:disposition_id>/resolve/",
        stores.resolve_stock,
        name="resolve_stock",
    ),
    path("stores/dispositions/<uuid:disposition_id>/post/", stores.post_stock, name="post_stock"),
    path(
        "stores/appointments/", allocation_views.custody_appointments, name="custody_appointments"
    ),
    path(
        "stores/appointments/add/",
        allocation_views.add_custody_appointment,
        name="add_custody_appointment",
    ),
    path(
        "stores/appointments/<uuid:appointment_id>/withdraw/",
        allocation_views.withdraw_custody_appointment,
        name="withdraw_custody_appointment",
    ),
    path(
        "stores/lots/<uuid:posting_id>/reserve/",
        allocation_views.change_custody,
        {"kind": AllocationKind.RESERVE},
        name="reserve_stock",
    ),
    path(
        "stores/lots/<uuid:posting_id>/quarantine/",
        allocation_views.change_custody,
        {"kind": AllocationKind.QUARANTINE},
        name="quarantine_stock",
    ),
    path(
        "stores/allocations/<uuid:allocation_id>/release/",
        allocation_views.change_custody,
        {"kind": AllocationKind.RELEASE},
        name="release_stock_reservation",
    ),
    path(
        "stores/allocations/<uuid:allocation_id>/issue/",
        allocation_views.change_custody,
        {"kind": AllocationKind.ISSUE},
        name="issue_reserved_stock",
    ),
    path(
        "stores/allocations/<uuid:allocation_id>/return/",
        allocation_views.change_custody,
        {"kind": AllocationKind.RETURN},
        name="return_issued_stock",
    ),
    path(
        "stores/lots/<uuid:posting_id>/approve-alternate/",
        allocation_views.approve_substitution,
        name="approve_stock_substitution",
    ),
    path("stores/lots/<uuid:lot_id>/move/", stores.move_stock, name="move_stock"),
    path("stores/lots/<uuid:lot_id>/count/", stores.count_stock, name="count_stock"),
    path("stores/counts/<uuid:count_id>/adjust/", stores.adjust_stock, name="adjust_stock"),
    path("tools/", tooling.tool_register, name="tool_register"),
    path("tools/alternatives/", assessments.alternative_tooling, name="alternative_tooling"),
    path("tools/alternatives/start/", assessments.start_alternative, name="start_alternative"),
    path(
        "tools/alternatives/<uuid:assessment_id>/",
        assessments.alternative_tool,
        name="alternative_tool",
    ),
    path(
        "tools/alternatives/<uuid:assessment_id>/step/",
        assessments.alternative_step,
        name="alternative_step",
    ),
    path(
        "tools/alternatives/<uuid:assessment_id>/decision/",
        assessments.alternative_decision,
        name="alternative_decision",
    ),
    path("tools/needs/", assessments.tooling_needs, name="tooling_needs"),
    path("tools/needs/start/", assessments.start_evaluation, name="start_evaluation"),
    path(
        "tools/needs/<uuid:evaluation_id>/",
        assessments.tooling_evaluation,
        name="tooling_evaluation",
    ),
    path(
        "tools/needs/<uuid:evaluation_id>/add/",
        assessments.add_tooling_need,
        name="add_tooling_need",
    ),
    path("tools/add/", tooling.add_tool, name="add_tool"),
    path("tools/delegations/", tooling.tool_delegations, name="tool_delegations"),
    path("tools/delegations/add/", tooling.add_tool_delegation, name="add_tool_delegation"),
    path(
        "tools/delegations/<uuid:delegation_id>/withdraw/",
        tooling.withdraw_tool_delegation,
        name="withdraw_tool_delegation",
    ),
    path("tools/<uuid:tool_id>/", tooling.tool_record, name="tool_record"),
    path("tools/<uuid:tool_id>/control/", tooling.add_tool_control, name="add_tool_control"),
    path("tools/<uuid:tool_id>/event/", tooling.add_tool_event, name="add_tool_event"),
    path("suppliers/", logistics.suppliers, name="suppliers"),
    path(
        "suppliers/<uuid:supplier_id>/subcontracting/",
        logistics.assess_subcontractor,
        name="assess_subcontractor",
    ),
    path("suppliers/evaluate/", logistics.add_supplier, name="add_supplier"),
    path("suppliers/<uuid:supplier_id>/", logistics.supplier, name="supplier"),
    path(
        "suppliers/<uuid:supplier_id>/evaluate/",
        logistics.evaluate_supplier,
        name="evaluate_supplier",
    ),
    path("", aircraft.fleet, name="home"),
    path("staffing/capacity/", roster.load_and_capacity, name="load_and_capacity"),
    path("staffing/roster/", roster.staff_roster, name="staff_roster"),
    path("staffing/dispatch/", dispatch.dispatch_board, name="dispatch_board"),
    path("staffing/dispatch/assign/", dispatch.dispatch_assignment, name="dispatch_assign"),
    path(
        "staffing/dispatch/<uuid:assignment_id>/move/",
        dispatch.dispatch_assignment,
        name="dispatch_move",
    ),
    path("staffing/dispatch/break/", dispatch.dispatch_window, name="dispatch_break"),
    path(
        "staffing/dispatch/turnaround/",
        dispatch.dispatch_window,
        {"turnaround": True},
        name="dispatch_turnaround",
    ),
    path("staffing/roster/add/", roster.add_roster_shift, name="add_roster_shift"),
    path("staffing/roster/publish/", roster.publish_roster, name="publish_roster"),
    path(
        "staffing/roster/<uuid:shift_id>/withdraw/",
        roster.withdraw_roster_shift,
        name="withdraw_roster_shift",
    ),
    path("staffing/handovers/add/", roster.record_handover, name="record_handover"),
    path(
        "staffing/handovers/<uuid:handover_id>/acknowledge/",
        roster.acknowledge_handover,
        name="acknowledge_handover",
    ),
    path("settings/planning/", roster.planning_settings, name="planning_settings"),
    path("settings/planning/holiday/", roster.record_bank_holiday, name="record_bank_holiday"),
    path("settings/planning/pattern/", roster.record_shift_pattern, name="record_shift_pattern"),
    path(
        "settings/planning/minimum/", roster.record_staffing_minimum, name="record_staffing_minimum"
    ),
    path(
        "settings/planning/change/",
        roster.change_planning_settings,
        name="change_planning_settings",
    ),
    path("staffing/", staffing.staffing_plan, name="staffing_plan"),
    path("staffing/hours/", staffing.record_staffing_hours, name="record_staffing_hours"),
    path("staffing/review/", staffing.review_staffing_plan, name="review_staffing_plan"),
    path("staffing/absence/", staffing.record_staff_absence, name="record_staff_absence"),
    path(
        "staffing/<uuid:demand_id>/shortfall/",
        staffing.record_staffing_shortfall,
        name="record_staffing_shortfall",
    ),
    path("work-packages/", planning.work_packages, name="work_packages"),
    path("maintenance-history/", maintenance_history.page, name="maintenance_history"),
    path(
        "aircraft/<uuid:aircraft_id>/maintenance-history/",
        maintenance_history.page,
        name="aircraft_maintenance_history",
    ),
    path("work-packages/build/", planning.build_work_package, name="build_work_package"),
    path("work-packages/<uuid:package_id>/", planning.work_package, name="work_package"),
    path(
        "work-packages/<uuid:package_id>/order/",
        planning.link_package_order,
        name="link_package_order",
    ),
    path("work-packages/<uuid:package_id>/cards/", planning.add_work_card, name="add_work_card"),
    path(
        "work-packages/<uuid:package_id>/issue/",
        planning.issue_work_package,
        name="issue_work_package",
    ),
    path(
        "work-packages/<uuid:package_id>/cards/<uuid:card_id>/completion/",
        planning.complete_work_card,
        name="complete_work_card",
    ),
    path(
        "work-packages/<uuid:package_id>/cards/<uuid:card_id>/attestation/",
        planning.attest_work_card,
        name="attest_work_card",
    ),
    path(
        "work-packages/<uuid:package_id>/cards/<uuid:card_id>/steps/<int:number>/",
        planning.sign_work_card_step,
        name="sign_work_card_step",
    ),
    path(
        "work-packages/<uuid:package_id>/cards/<uuid:card_id>/inspection/",
        planning.inspect_work_card,
        name="inspect_work_card",
    ),
    path(
        "work-packages/<uuid:package_id>/release/",
        planning.release_work_package,
        name="release_work_package",
    ),
    path("dashboard/", dashboard.dashboard_page, name="dashboard"),
    path("transfers/", configuration.transfers_page, name="transfers"),
    path(
        "transfers/<uuid:aircraft_id>/start/", configuration.start_transfer, name="start_transfer"
    ),
    path(
        "transfers/items/<uuid:item_id>/",
        configuration.set_transfer_item,
        name="set_transfer_item",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/forecast/",
        configuration.aircraft_forecast,
        name="aircraft_forecast",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/configuration/",
        configuration.aircraft_configuration,
        name="aircraft_configuration",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/set-up-configuration/",
        configuration.set_up_configuration,
        name="set_up_configuration",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/set-up-configuration/positions/add/",
        configuration.add_position,
        name="add_position",
    ),
    path(
        "configuration/positions/<uuid:position_id>/record/",
        configuration.record_position,
        name="record_position",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/set-up-configuration/sign/",
        configuration.sign_baseline,
        name="sign_baseline",
    ),
    path(
        "configuration/baselines/<uuid:baseline_id>/",
        configuration.baseline_page,
        name="baseline",
    ),
    # Commercial (Phase 8 of the canvas build).
    path("marketplace/", marketplace_views.marketplace_page, name="marketplace"),
    path("marketplace/<uuid:entity_id>/", marketplace_views.listing, name="marketplace_listing"),
    path(
        "marketplace/<uuid:entity_id>/enquire/",
        marketplace_views.prepare_enquiry,
        name="prepare_outgoing_enquiry",
    ),
    path(
        "marketplace/outgoing/<uuid:enquiry_id>/",
        marketplace_views.outgoing_enquiry,
        name="outgoing_enquiry",
    ),
    path(
        "marketplace/outgoing/<uuid:enquiry_id>/sent/",
        marketplace_views.mark_enquiry_sent,
        name="mark_enquiry_sent",
    ),
    path("invoices/", invoice_views.invoice_register, name="invoices"),
    path("invoices/raise/", invoice_views.raise_invoice, name="raise_invoice"),
    path("invoices/<uuid:invoice_id>/", invoice_views.invoice_page, name="invoice"),
    path(
        "invoices/<uuid:invoice_id>/payment/", invoice_views.record_payment, name="record_payment"
    ),
    path("invoices/<uuid:invoice_id>/void/", invoice_views.void_invoice, name="void_invoice"),
    path(
        "invoices/<uuid:invoice_id>/payment/<uuid:payment_id>/withdraw/",
        invoice_views.withdraw_payment,
        name="withdraw_payment",
    ),
    path("enquiries/", commercial.enquiries_page, name="enquiries"),
    path("enquiries/record/", commercial.record_enquiry, name="record_enquiry"),
    path("enquiries/<uuid:enquiry_id>/", commercial.enquiry_page, name="enquiry"),
    path("enquiries/<uuid:enquiry_id>/reply/", commercial.reply_enquiry, name="reply_enquiry"),
    path("enquiries/<uuid:enquiry_id>/close/", commercial.close_enquiry, name="close_enquiry"),
    path("quotes/", commercial.quotes_page, name="quotes"),
    path("quotes/write/", commercial.write_quote, name="write_quote"),
    path("quotes/<uuid:quote_id>/", commercial.quote_page, name="quote"),
    path("quotes/<uuid:quote_id>/accept/", commercial.accept_quote, name="accept_quote"),
    path("quotes/<uuid:quote_id>/decline/", commercial.decline_quote, name="decline_quote"),
    path("settings/commercial/", commercial.commercial_settings, name="commercial_settings"),
    path(
        "settings/commercial/change/",
        commercial.change_commercial_settings,
        name="change_commercial_settings",
    ),
    path("contracts/", contracts.contracts_page, name="contracts"),
    path("contracts/draw-up/", contracts.draw_up_contract, name="draw_up_contract"),
    path("contracts/work-orders/add/", contracts.add_work_order, name="add_work_order"),
    path(
        "contracts/work-orders/<uuid:order_id>/close/",
        contracts.close_work_order,
        name="close_work_order",
    ),
    path("contracts/<uuid:contract_id>/", contracts.contract_page, name="contract"),
    path("contracts/<uuid:contract_id>/end/", contracts.end_contract, name="end_contract"),
    path(
        "contracts/<uuid:contract_id>/authority-told/",
        contracts.contract_authority_told,
        name="contract_authority_told",
    ),
    path("release-to-service/", releases.release_to_service, name="release_to_service"),
    path(
        "release-to-service/certificates/<uuid:release_id>/",
        releases.release_certificate,
        name="release_certificate",
    ),
    path(
        "release-to-service/<uuid:work_id>/record/",
        releases.record_release_certificate,
        name="record_release_certificate",
    ),
    path(
        "release-to-service/<uuid:work_id>/historical-evidence/",
        releases.record_historical_release_evidence,
        name="record_historical_release_evidence",
    ),
    path("directives/sources/add/", directives.add_directive_source, name="add_directive_source"),
    path(
        "directives/sources/<uuid:source_id>/check/",
        directives.check_directive_source,
        name="check_directive_source",
    ),
    path(
        "programmes/departures/<uuid:departure_id>/owner-copy/",
        programme.departure_copy_sent,
        name="departure_copy_sent",
    ),
    path(
        "programmes/departures/<uuid:departure_id>/withdraw/",
        programme.withdraw_departure,
        name="withdraw_departure",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/programme/departures/add/",
        programme.add_departure,
        name="add_departure",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/programme/annual-review/start/",
        programme.start_annual_review,
        name="start_annual_review",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/programme/annual-review/",
        programme.note_annual_review,
        name="note_annual_review",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/programme/annual-review/complete/",
        programme.complete_annual_review,
        name="complete_annual_review",
    ),
    path("programmes/", programme.programmes_page, name="programmes"),
    path("components/", components.components_page, name="components"),
    path("components/add/", components.add_component, name="add_component"),
    path("components/<uuid:component_id>/", components.component_page, name="component"),
    path("components/<uuid:component_id>/fit/", components.fit_component, name="fit_component"),
    path(
        "components/<uuid:component_id>/remove/",
        components.remove_component,
        name="remove_component",
    ),
    path(
        "components/<uuid:component_id>/review/",
        components.review_component,
        name="review_component",
    ),
    path(
        "components/<uuid:component_id>/new-or-overhauled/",
        components.component_life_from,
        name="component_life_from",
    ),
    path(
        "components/<uuid:component_id>/limit/",
        components.change_component_limit,
        name="change_component_limit",
    ),
    path("modifications/", modifications.modifications_page, name="modifications"),
    path("modifications/record/", modifications.record_change, name="record_change"),
    path(
        "modifications/<uuid:change_id>/embodied/",
        modifications.embody_change,
        name="embody_change",
    ),
    path(
        "modifications/service-bulletins/record/",
        modifications.record_bulletin,
        name="record_bulletin",
    ),
    path(
        "modifications/service-bulletins/<uuid:bulletin_id>/decide/",
        modifications.decide_bulletin,
        name="decide_bulletin",
    ),
    path("weight-and-balance/", modifications.weight_and_balance, name="weight_and_balance"),
    path(
        "weight-and-balance/weighings/record/",
        modifications.record_weighing,
        name="record_weighing",
    ),
    path(
        "weight-and-balance/schedules/record/",
        modifications.record_weight_schedule,
        name="record_weight_schedule",
    ),
    path("defects/", defects.defects_page, name="defects"),
    path("defects/record/", defects.record_defect, name="record_defect"),
    path("defects/repeat/", defects.repeat_defects, name="repeat_defects"),
    path("defects/equipment-lists/", equipment_lists.equipment_lists, name="equipment_lists"),
    path(
        "defects/equipment-lists/add/",
        equipment_lists.add_equipment_list,
        name="add_equipment_list",
    ),
    path(
        "defects/equipment-lists/<uuid:list_id>/",
        equipment_lists.equipment_list,
        name="equipment_list",
    ),
    path(
        "defects/equipment-lists/<uuid:list_id>/notice/",
        equipment_lists.notify_equipment_list,
        name="notify_equipment_list",
    ),
    path(
        "defects/equipment-lists/<uuid:list_id>/items/",
        equipment_lists.add_equipment_item,
        name="add_equipment_item",
    ),
    path(
        "defects/equipment-lists/<uuid:list_id>/deferrals/",
        equipment_lists.link_list_deferral,
        name="link_list_deferral",
    ),
    path("defects/repeat/action/", defects.record_repeat_action, name="record_repeat_action"),
    path("defects/<uuid:defect_id>/", defects.defect_page, name="defect"),
    path("defects/<uuid:defect_id>/close/", defects.close_defect, name="close_defect"),
    path(
        "aircraft/<uuid:aircraft_id>/damage/",
        aircraft_records.damage_register,
        name="damage_register",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/damage/drawings/add/",
        aircraft_records.record_drawing,
        name="record_damage_drawing",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/damage/drawings/<uuid:drawing_id>/",
        aircraft_records.drawing_page,
        name="damage_drawing",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/damage/drawings/<uuid:drawing_id>/revise/",
        aircraft_records.record_drawing,
        name="revise_damage_drawing",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/damage/findings/add/",
        aircraft_records.record_damage,
        name="record_damage_entry",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/damage/findings/<uuid:damage_id>/",
        aircraft_records.damage_page,
        name="damage_entry",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/damage/findings/<uuid:damage_id>/revise/",
        aircraft_records.record_damage,
        name="revise_damage_entry",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/",
        aircraft_records.technical_log,
        name="technical_log",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/flights/add/",
        aircraft_records.record_flight,
        name="record_technical_log_flight",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/flights/<uuid:flight_id>/",
        aircraft_records.flight_page,
        name="technical_log_flight",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/flights/<uuid:flight_id>/transcribe/",
        aircraft_records.transcribe_report,
        name="transcribe_technical_log_report",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/reports/<uuid:report_id>/",
        aircraft_records.report_page,
        name="technical_log_report",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/reports/<uuid:report_id>/release/",
        aircraft_records.link_report_release,
        name="link_technical_log_release",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/system/",
        aircraft_records.record_technical_log_system,
        name="record_technical_log_system",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/current-release/",
        aircraft_records.record_current_release,
        name="record_technical_log_current_release",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/technical-log/flights/<uuid:flight_id>/details/",
        aircraft_records.record_flight_detail,
        name="record_technical_log_flight_detail",
    ),
    path("aircraft/add/", aircraft.add_aircraft, name="add_aircraft"),
    path("aircraft/<uuid:aircraft_id>/", aircraft.aircraft_page, name="aircraft"),
    path("aircraft/<uuid:aircraft_id>/details/", aircraft.record_details, name="aircraft_details"),
    path(
        "aircraft/<uuid:aircraft_id>/hours-and-cycles/",
        aircraft.enter_utilisation,
        name="enter_utilisation",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/unserviceable/",
        aircraft.make_unserviceable,
        name="make_unserviceable",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/serviceable/",
        aircraft.make_serviceable,
        name="make_serviceable",
    ),
    path("aircraft/<uuid:aircraft_id>/owner/", aircraft.change_owner, name="change_owner"),
    path("aircraft/<uuid:aircraft_id>/counters/", aircraft.add_counter, name="add_counter"),
    path(
        "aircraft/<uuid:aircraft_id>/records-received/",
        aircraft.records_received,
        name="records_received",
    ),
    path("aircraft/<uuid:aircraft_id>/programme/", programme.programme_page, name="programme"),
    path(
        "aircraft/<uuid:aircraft_id>/programme/set-up/",
        programme.set_up_programme,
        name="set_up_programme",
    ),
    path("aircraft/<uuid:aircraft_id>/programme/tasks/add/", programme.add_task, name="add_task"),
    path(
        "aircraft/<uuid:aircraft_id>/programme/review/",
        programme.record_review,
        name="record_review",
    ),
    path("aircraft/<uuid:aircraft_id>/work/add/", programme.record_work, name="record_work"),
    path("tasks/<uuid:task_id>/retire/", programme.retire_task, name="retire_task"),
    path("work/<uuid:work_id>/release/", programme.record_release, name="record_release"),
    path("directives/", directives.directives_page, name="directives"),
    path("directives/add/", directives.add_directive, name="add_directive"),
    path(
        "aircraft/<uuid:aircraft_id>/directives/",
        directives.status_page,
        name="directive_status",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/directives/<uuid:directive_id>/decide/",
        directives.decide,
        name="decide_directive",
    ),
    path(
        "directive-decisions/<uuid:applicability_id>/comply/",
        directives.comply,
        name="comply_directive",
    ),
    path(
        "directive-decisions/<uuid:applicability_id>/terminate/",
        directives.terminate,
        name="terminate_directive",
    ),
    path("maintenance-data/", data.data_page, name="maintenance_data"),
    path(
        "maintenance-data/<uuid:data_set_id>/holding-basis/",
        data.holding_basis,
        name="holding_basis",
    ),
    path(
        "maintenance-data/<uuid:data_set_id>/queries/add/",
        data.add_data_query,
        name="add_data_query",
    ),
    path("maintenance-data/queries/<uuid:query_id>/", data.data_query, name="data_query"),
    path(
        "maintenance-data/queries/<uuid:query_id>/follow-up/",
        data.follow_up_query,
        name="follow_up_query",
    ),
    path("maintenance-data/add/", data.add_data, name="add_data"),
    path("maintenance-data/<uuid:data_set_id>/", data.data_set_page, name="data_set"),
    path("maintenance-data/<uuid:data_set_id>/revisions/", data.add_revision, name="add_revision"),
    path("maintenance-data/<uuid:data_set_id>/checks/", data.record_check, name="record_check"),
    path(
        "maintenance-data/<uuid:data_set_id>/customer-status/",
        data.customer_status,
        name="customer_status",
    ),
    path(
        "maintenance-data/<uuid:data_set_id>/no-longer-held/",
        data.end_holding,
        name="end_holding",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/maintenance-data/",
        data.aircraft_data_page,
        name="aircraft_data",
    ),
    path("reviews/", reviews.schedule_page, name="review_schedule"),
    path("review-staff/", reviews.staff_page, name="review_staff"),
    path("review-staff/recency/", reviews.recency_page, name="staff_recency"),
    path("review-staff/add/", reviews.add_staff, name="add_review_staff"),
    path(
        "review-staff/<uuid:staff_id>/authorisation/",
        reviews.record_review_authorisation,
        name="record_review_authorisation",
    ),
    path(
        "review-staff/<uuid:staff_id>/involvement/",
        reviews.update_involvement,
        name="update_involvement",
    ),
    path(
        "review-staff/<uuid:staff_id>/restoration/",
        reviews.record_restoration,
        name="record_restoration",
    ),
    path(
        "aircraft/<uuid:aircraft_id>/review/", reviews.aircraft_review_page, name="aircraft_review"
    ),
    path(
        "aircraft/<uuid:aircraft_id>/review/certificates/",
        reviews.record_certificate,
        name="record_certificate",
    ),
    path("aircraft/<uuid:aircraft_id>/review/start/", reviews.start_review, name="start_review"),
    path("reviews/<uuid:review_id>/", reviews.review_page, name="review"),
    path("reviews/<uuid:review_id>/details/", reviews.review_details, name="review_details"),
    path("reviews/<uuid:review_id>/issue/", reviews.issue, name="issue_certificate"),
    path("review-items/<uuid:item_id>/", reviews.record_item, name="record_review_item"),
    path("review-items/<uuid:item_id>/close/", reviews.close_finding, name="close_review_finding"),
    path("certificates/<uuid:certificate_id>/", reviews.certificate_page, name="certificate"),
    path("certificates/<uuid:certificate_id>/void/", reviews.void, name="void_certificate"),
    path("certificates/<uuid:certificate_id>/extend/", reviews.extend, name="extend_certificate"),
    path(
        "certificates/<uuid:certificate_id>/copy-sent/",
        reviews.certificate_copy_sent,
        name="certificate_copy_sent",
    ),
    path(
        "extensions/<uuid:extension_id>/copy-sent/",
        reviews.extension_copy_sent,
        name="extension_copy_sent",
    ),
    path("customers/", customers.customers_page, name="customers"),
    path("customers/add/", customers.add_customer, name="add_customer"),
    path("customers/<uuid:customer_id>/", customers.customer_page, name="customer"),
    path(
        "customers/<uuid:customer_id>/change/",
        customers.change_customer,
        name="change_customer",
    ),
    path("staff/", people.staff_page, name="staff"),
    path("staff/organisation-chart/", people.organisation_chart, name="organisation_chart"),
    path("staff/add/", people.add_person, name="add_person"),
    path(
        "staff/maintenance-authorisations/<uuid:authorisation_id>/experience/",
        people.experience_evidence,
        name="maintenance_experience",
    ),
    path(
        "staff/maintenance-authorisations/<uuid:authorisation_id>/withdraw/",
        people.withdraw_maintenance_authorisation,
        name="withdraw_maintenance_authorisation",
    ),
    path(
        "staff/maintenance-authorisations/<uuid:authorisation_id>/experience/record/",
        people.record_experience_evidence,
        name="record_maintenance_experience",
    ),
    path(
        "staff/maintenance-authorisations/<uuid:authorisation_id>/experience/<uuid:evidence_id>/withdraw/",
        people.withdraw_experience_evidence,
        name="withdraw_maintenance_experience",
    ),
    path("staff/<uuid:person_id>/", people.person_page, name="person"),
    path(
        "staff/<uuid:person_id>/maintenance-authorisation/",
        people.add_maintenance_authorisation,
        name="add_maintenance_authorisation",
    ),
    path(
        "staff/<uuid:person_id>/recurrent-training/",
        people.add_recurrent_training,
        name="add_recurrent_training",
    ),
    path("staff/<uuid:person_id>/change/", people.change_person, name="change_person"),
    path("records-export/", exports.exports_page, name="records_export"),
    path("records-export/organisation/", exports.export_organisation, name="export_organisation"),
    path("aircraft/<uuid:aircraft_id>/export/", exports.export_aircraft, name="export_aircraft"),
    path("imports/", imports.imports_page, name="imports"),
    path("imports/load/", imports.load, name="load_import"),
    path("imports/<uuid:load_id>/", imports.report_page, name="import_report"),
    path("imports/<uuid:load_id>/check/", imports.check, name="check_import"),
    path("problem-log/", acceptance.problem_log, name="problem_log"),
    path("problem-log/add/", acceptance.add_problem, name="add_problem"),
    path("problem-log/<uuid:problem_id>/notes/", acceptance.add_note, name="add_problem_note"),
    path("organisation/oversight/", oversight.oversight, name="authority_oversight"),
    path(
        "organisation/oversight/audits/", oversight.add_authority_audit, name="add_authority_audit"
    ),
    path(
        "organisation/oversight/audits/<uuid:audit_id>/record/",
        oversight.record_audit_evidence,
        name="record_audit_evidence",
    ),
    path(
        "organisation/oversight/audits/<uuid:audit_id>/findings/",
        oversight.raise_authority_finding,
        name="raise_authority_finding",
    ),
    path(
        "organisation/oversight/findings/<uuid:finding_id>/response/",
        oversight.record_authority_response,
        name="record_authority_response",
    ),
    path("organisation/changes/", change_views.changes_page, name="organisation_changes"),
    path("organisation/changes/add/", change_views.add_change, name="add_organisation_change"),
    path(
        "organisation/changes/<uuid:change_id>/evidence/",
        change_views.record_change_evidence,
        name="record_change_evidence",
    ),
    path("organisation/", acceptance.organisation_page, name="organisation"),
    # Approval and Scope (REQ-680 to REQ-684).
    path(
        "organisation/approvals/<uuid:approval_id>/privileges/",
        scope_views.set_privileges,
        name="set_approval_privileges",
    ),
    path("organisation/scope/add/", scope_views.add_line, name="add_scope_line"),
    path(
        "organisation/scope/<uuid:line_id>/remove/",
        scope_views.remove_line,
        name="remove_scope_line",
    ),
    path("organisation/approval/", acceptance.record_approval, name="record_records_approval"),
    path("organisation/parallel-run/", acceptance.record_parallel_run, name="record_parallel_run"),
    path("settings/", settings.settings_page, name="settings"),
    path("help/", help_views.help_page, name="help"),
    path("settings/details/", settings.change_details, name="change_organisation_details"),
    path("settings/approvals/", settings.record_approval_held, name="record_approval_held"),
    path(
        "settings/approvals/<uuid:approval_id>/end/",
        settings.end_approval_held,
        name="end_approval_held",
    ),
    path(
        "settings/reweigh-threshold/",
        settings.set_reweigh_threshold,
        name="set_reweigh_threshold",
    ),
    path("settings/lead-times/", settings.set_lead_times, name="set_lead_times"),
    path(
        "settings/deferral-limits/",
        settings.set_deferral_limits,
        name="set_deferral_limits",
    ),
    path("users/", users.users_page, name="users"),
    path("users/access-log/", users.access_log, name="access_log"),
    path("users/add/", users.add_user, name="add_user"),
    path("users/<uuid:user_id>/roles/", users.set_roles, name="set_user_roles"),
    path("users/<uuid:user_id>/active/", users.set_active, name="set_user_active"),
    path("users/<uuid:user_id>/password/", users.reset_password, name="reset_user_password"),
    path(
        "users/<uuid:user_id>/second-factor/",
        users.reset_second_factor,
        name="reset_user_second_factor",
    ),
    path("users/<uuid:user_id>/sessions/", users.end_sessions, name="end_user_sessions"),
    path("account/passkeys/", passkey_views.passkey_settings, name="passkey_settings"),
    path("account/display/", users.display_settings, name="display_settings"),
    path("account/passkeys/add/", passkey_views.add_passkey, name="add_passkey"),
    path("account/passkeys/remove/", passkey_views.remove_passkey, name="remove_passkey"),
    path("account/verify/", passkey_views.verify_passkey, name="verify_passkey"),
    path("account/password/", users.change_password, name="change_password"),
    path("account/sessions/", users.end_other_sessions, name="end_other_sessions"),
    path("account/sessions/<uuid:session_id>/end/", users.end_session, name="end_session"),
    path("sign-in/", accounts.sign_in_page, name="sign_in"),
    path("sign-in/passkey/", passkey_views.passkey_sign_in, name="passkey_sign_in"),
    path("sign-in/code/", accounts.code_page, name="code"),
    path("sign-in/set-up/", accounts.set_up_page, name="set_up"),
    path("sign-out/", accounts.sign_out, name="sign_out"),
    # Documentation (Phase 6 of the canvas build): controlled documents, revisions
    # and the exposition (REQ-540 to REQ-565).
    path("notices/", documentation.notices_page, name="notices"),
    path("notices/issue/", documentation.issue_notice, name="issue_notice"),
    path("notices/<uuid:notice_id>/", documentation.notice_page, name="notice"),
    path("required-reading/", documentation.required_reading, name="required_reading"),
    path("required-reading/assign/", documentation.assign_reading, name="assign_reading"),
    path(
        "required-reading/<uuid:recipient_id>/acknowledge/",
        documentation.acknowledge_reading,
        name="acknowledge_reading",
    ),
    path("documents/", documentation.manuals_page, name="manuals"),
    path("documents/add/", documentation.add_document, name="add_document"),
    path("documents/exposition/", documentation.exposition_page, name="exposition"),
    path("documents/<uuid:document_id>/", documentation.document_page, name="document"),
    path(
        "documents/<uuid:document_id>/change/",
        documentation.change_document,
        name="change_document",
    ),
    path(
        "documents/<uuid:document_id>/revise/",
        documentation.start_revision,
        name="start_revision",
    ),
    path("revisions/", documentation.revisions_page, name="revisions"),
    path(
        "revisions/<uuid:revision_id>/review/",
        documentation.put_revision_in_review,
        name="put_revision_in_review",
    ),
    path(
        "revisions/<uuid:revision_id>/draft/",
        documentation.return_revision_to_draft,
        name="return_revision_to_draft",
    ),
    path(
        "revisions/<uuid:revision_id>/approval/",
        documentation.record_revision_approval,
        name="record_revision_approval",
    ),
    path(
        "revisions/<uuid:revision_id>/issue/",
        documentation.issue_revision,
        name="issue_revision",
    ),
    path(
        "revisions/<uuid:revision_id>/withdraw/",
        documentation.withdraw_revision,
        name="withdraw_revision",
    ),
    path(
        "revisions/<uuid:revision_id>/sent/",
        documentation.record_revision_sent,
        name="record_revision_sent",
    path("training/competency/", competency_views.register, name="competency_assessments"),
    path("training/competency/start/", competency_views.start, name="start_assessment"),
    path("training/competency/standard/", competency_views.standard, name="assessment_standard"),
    path(
        "training/competency/<uuid:assessment_id>/", competency_views.detail, name="competency_form"
    ),
    path(
        "training/competency/<uuid:assessment_id>/checks/",
        competency_views.checks,
        name="assessment_checks",
    ),
    path(
        "training/competency/<uuid:assessment_id>/questions/<str:key>/",
        competency_views.question,
        name="assessment_question",
    ),
    path(
        "training/competency/<uuid:assessment_id>/observation/",
        competency_views.observation,
        name="assessment_observation",
    ),
    path(
        "training/competency/<uuid:assessment_id>/verdict/",
        competency_views.verdict,
        name="assessment_verdict",
    ),
    path(
        "training/competency/<uuid:assessment_id>/candidate/",
        competency_views.candidate,
        name="assessment_candidate",
    ),
    path(
        "training/competency/<uuid:assessment_id>/support/",
        competency_views.measure,
        name="assessment_support",
    ),
    path(
        "training/competency/support/<uuid:measure_id>/progress/",
        competency_views.progress,
        name="assessment_progress",
    ),
    path("training/competency/ability/", competency_views.ability, name="assessment_ability"),
    path("training/recurrent/", training.recurrent_training, name="recurrent_training"),
    path("training/recurrent/record/", training.record_training, name="record_training"),
    path("training/recurrent/book/", training.book_training, name="book_training"),
    path(
        "training/recurrent/not-required/",
        training.record_not_required,
        name="record_not_required",
    ),
    path(
        "training/recurrent/not-required/<uuid:exemption_id>/end/",
        training.end_not_required,
        name="end_not_required",
    ),
    path(
        "training/cycles/<str:subject>/",
        training.change_training_cycle,
        name="change_training_cycle",
    ),
]

# The Part-66 licence route (REQ-713 onward).
urlpatterns += licensing_urls
