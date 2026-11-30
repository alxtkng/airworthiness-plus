"""What each action may set, written down from the code (OWASP ASVS 5.0, 8.1.2).

The role matrix says who may take each action. This says, for every address
that changes something, which action it needs and which values it may set.
The values of a form are read from the form itself, so the document cannot
fall behind it; a value taken outside a form is named here. A test fails if
an address or a form is missing from the two tables below, and if the table
in ``architecture/fields-by-action.md`` is not the one ``table()`` returns.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from django import forms
from django.urls import URLPattern, get_resolver

from airworthiness_plus.acceptance import forms as acceptance
from airworthiness_plus.accounts import user_forms as accounts
from airworthiness_plus.accounts.roles import MATRIX, Action, Role
from airworthiness_plus.aircraft import forms as aircraft
from airworthiness_plus.approval_procedures import forms as approval_procedures
from airworthiness_plus.check_flights import forms as check_flights
from airworthiness_plus.commercial import forms as commercial
from airworthiness_plus.components import forms as components
from airworthiness_plus.configuration import forms as configuration
from airworthiness_plus.contracts import forms as contracts
from airworthiness_plus.customers import forms as customers
from airworthiness_plus.defects import aircraft_records_forms, technical_log_forms
from airworthiness_plus.defects import forms as defects
from airworthiness_plus.directives import forms as directives
from airworthiness_plus.documentation import forms as documentation
from airworthiness_plus.equipment_lists import forms as equipment_lists
from airworthiness_plus.fabrication import forms as fabrication
from airworthiness_plus.imports import forms as imports
from airworthiness_plus.licensing import forms as licensing
from airworthiness_plus.logistics import forms as logistics
from airworthiness_plus.logistics import quarantine_forms as quarantine
from airworthiness_plus.maintenance_data import forms as maintenance_data
from airworthiness_plus.management_system import forms as management
from airworthiness_plus.management_system import report_forms
from airworthiness_plus.modifications import forms as modifications
from airworthiness_plus.organisations import forms as organisations
from airworthiness_plus.oversight import forms as oversight
from airworthiness_plus.people import forms as people
from airworthiness_plus.permits import forms as permits
from airworthiness_plus.planning import forms as planning
from airworthiness_plus.programme import forms as programme
from airworthiness_plus.releases import forms as releases
from airworthiness_plus.reviews import forms as reviews
from airworthiness_plus.staffing import dispatch_forms as dispatch
from airworthiness_plus.staffing import forms as staffing
from airworthiness_plus.staffing import roster_forms as roster
from airworthiness_plus.tooling import assessment_forms as assessments
from airworthiness_plus.tooling import calibration_forms as calibration
from airworthiness_plus.tooling import custody_forms as custody
from airworthiness_plus.tooling import forms as tooling
from airworthiness_plus.tooling import impact_forms as impact
from airworthiness_plus.training import competency_forms
from airworthiness_plus.training import forms as training

Sets = tuple[type[forms.Form] | str, ...]

# Every address that changes something, by its name, with what it may set: the
# fields of a form, or a value named in words where the address takes it itself.
WRITES: dict[str, Sets] = {
    "report_safety_issue": (report_forms.SafetyIssueForm,),
    "assess_safety_report": (report_forms.SafetyAssessmentForm,),
    "safety_feedback": (report_forms.SafetyFeedbackForm,),
    "add_occurrence": (report_forms.OccurrenceForm,),
    "add_occurrence_sending": (report_forms.SendingForm,),
    "occurrence_follow_up": (report_forms.FollowUpForm,),
    "add_hazard": (management.HazardForm,),
    "hazard_second_assessment": (management.PersonDayForm,),
    "endorse_hazard": (management.PersonDayForm,),
    "review_hazard": (management.ReviewForm,),
    "add_hazard_action": (management.ActionForm,),
    "action_done": (management.DoneForm,),
    "verify_action": (management.DayForm,),
    "add_audit_cycle": (management.CycleForm,),
    "plan_audit": (management.AuditForm,),
    "complete_audit": (management.CompleteAuditForm,),
    "raise_finding": (management.FindingForm,),
    "finding_response": (management.ResponseForm,),
    "accept_finding_plan": (management.DayForm,),
    "verify_finding": (management.DayForm,),
    "add_finding_action": (management.ActionForm,),
    "tool_impact_search": (impact.SearchForm,),
    "record_tool_impact_candidate": (impact.CandidateForm,),
    "tool_impact_disposition": (impact.DispositionForm,),
    "tool_impact_follow_up": (impact.FollowUpForm,),
    "verify_tool_impact_follow_up": (impact.VerifyFollowUpForm,),
    "close_tool_impact": (impact.TransitionForm,),
    "reopen_tool_impact": (impact.TransitionForm,),
    "issue_tool": (custody.IssueForm,),
    "tool_pre_use_inspection": (custody.InspectionForm,),
    "tool_actual_use": (custody.UseForm,),
    "tool_return": (custody.ReturnForm,),
    "record_historical_tool_claim": (custody.ClaimForm,),
    "assign_tooling_approval": (custody.AssignmentForm,),
    "authorise_tool_provider": (calibration.ProviderForm,),
    "place_calibration_order": (calibration.OrderForm,),
    "calibration_movement": (calibration.MovementForm,),
    "record_calibration_certificate": (calibration.CertificateForm,),
    "record_calibration_result": (calibration.ResultForm,),
    "decide_calibration_certificate": (calibration.DecisionForm,),
    "reinstate_calibrated_tool": (calibration.ReinstateForm,),
    "add_tool": (tooling.RegistrationForm,),
    "plan_check_flight": (check_flights.PlanForm,),
    "record_check_flight_result": (check_flights.ResultForm,),
    "record_technical_log_system": (technical_log_forms.SystemForm,),
    "record_technical_log_current_release": (technical_log_forms.CurrentReleaseForm,),
    "record_technical_log_flight_detail": (technical_log_forms.DetailForm,),
    "add_equipment_list": (equipment_lists.ListForm,),
    "notify_equipment_list": (equipment_lists.NoticeForm,),
    "add_equipment_item": (equipment_lists.ItemForm,),
    "link_list_deferral": (equipment_lists.DeferralForm,),
    "list_fabrication_scope": (fabrication.ScopeForm,),
    "record_fabrication": (fabrication.PartForm,),
    "inspect_fabricated_part": (fabrication.InspectionForm,),
    "add_flight_conditions": (permits.ConditionsForm,),
    "attest_conformity": (permits.AttestationForm,),
    "issue_permit": (permits.IssueForm,),
    "permit_notice": (permits.NoticeForm,),
    "start_alternative": (assessments.AssessmentForm,),
    "alternative_step": (assessments.StepForm,),
    "alternative_decision": (assessments.DecisionForm,),
    "start_evaluation": (assessments.EvaluationForm,),
    "add_tooling_need": (assessments.NeedForm,),
    "add_tool_control": (tooling.ControlForm,),
    "add_tool_event": (tooling.EventForm,),
    "add_tool_delegation": (tooling.DelegationForm,),
    "withdraw_tool_delegation": (tooling.WithdrawalForm,),
    "assess_subcontractor": (logistics.SubcontractorAssessmentForm,),
    "add_supplier": (logistics.NewSupplierForm,),
    "evaluate_supplier": (logistics.EvaluationForm,),
    "receive_item": (logistics.ReceiptForm,),
    "record_receiving_check": (logistics.ReceivingCheckForm,),
    "record_receiving_disposition": (logistics.ReceivingDispositionForm,),
    "stores_lookup_exercise": (logistics.StoresExerciseForm,),
    "add_store_location": (logistics.StoreLocationForm,),
    "resolve_stock": (logistics.StockResolutionForm,),
    "post_stock": (logistics.PostStockForm,),
    "move_stock": (logistics.StockMovementForm,),
    "reserve_stock": (logistics.ReserveAllocationForm,),
    "approve_stock_substitution": (logistics.StockSubstitutionForm,),
    "release_stock_reservation": (logistics.AllocationForm,),
    "issue_reserved_stock": (logistics.AllocationForm,),
    "return_issued_stock": (logistics.ReturnAllocationForm,),
    "quarantine_stock": (logistics.QuarantineAllocationForm,),
    "add_custody_appointment": (logistics.StockAppointmentForm,),
    "withdraw_custody_appointment": (logistics.StockAppointmentWithdrawalForm,),
    "count_stock": (logistics.StockCountForm,),
    "quarantine_add": (quarantine.QuarantineItemForm,),
    "quarantine_decide": (quarantine.QuarantineDecisionForm,),
    "quarantine_complete": (quarantine.QuarantineCompletionForm,),
    "quarantine_name": (quarantine.QuarantineResponsibilityForm,),
    "quarantine_end": (quarantine.QuarantineResponsibilityEndForm,),
    "adjust_stock": (logistics.StockAdjustmentForm,),
    "add_roster_shift": (roster.ShiftForm,),
    "dispatch_assign": (dispatch.AssignmentForm,),
    "dispatch_move": (dispatch.MoveAssignmentForm,),
    "dispatch_break": (dispatch.BreakForm,),
    "dispatch_turnaround": (dispatch.TurnaroundForm,),
    "withdraw_roster_shift": (roster.WithdrawShiftForm,),
    "publish_roster": (roster.PublicationForm,),
    "record_handover": (roster.HandoverForm,),
    "acknowledge_handover": (),
    "record_bank_holiday": (roster.BankHolidayForm,),
    "record_shift_pattern": (roster.ShiftPatternForm,),
    "record_staffing_minimum": (roster.StaffingMinimumForm,),
    "change_planning_settings": (roster.SettingsForm,),
    "record_staffing_hours": (staffing.DemandForm,),
    "review_staffing_plan": (staffing.ReviewForm,),
    "record_staffing_shortfall": (staffing.ReportForm,),
    "record_staff_absence": (staffing.AbsenceForm,),
    "build_work_package": (planning.BuildPackageForm,),
    "link_package_order": (planning.LinkOrderForm,),
    "add_work_card": (planning.WorkCardForm,),
    "issue_work_package": (planning.IssuePackageForm,),
    "complete_work_card": (planning.WorkCompletionForm,),
    "attest_work_card": (planning.AttestationForm, "Signature Request", "Request Action"),
    "sign_work_card_step": (planning.StepSignOffForm,),
    "inspect_work_card": (planning.InspectionForm,),
    "release_work_package": (planning.PackageReleaseForm,),
    "add_aircraft": (aircraft.AddAircraftForm,),
    "aircraft_details": (aircraft.DetailsForm,),
    "change_owner": (aircraft.OwnerForm,),
    "add_customer": (customers.CustomerForm,),
    "change_customer": (customers.CustomerForm,),
    "record_enquiry": (commercial.EnquiryForm,),
    "reply_enquiry": (commercial.ReplyForm,),
    "close_enquiry": (commercial.CloseEnquiryForm,),
    "change_commercial_settings": (commercial.SettingsForm,),
    "prepare_outgoing_enquiry": (commercial.OutgoingForm,),
    "mark_enquiry_sent": (commercial.SentForm,),
    "raise_invoice": (commercial.InvoiceForm,),
    "record_payment": (commercial.ReceiptForm,),
    "withdraw_payment": (commercial.CorrectionForm,),
    "void_invoice": (commercial.CorrectionForm,),
    "write_quote": (commercial.QuoteForm,),
    "accept_quote": (commercial.AcceptQuoteForm,),
    "decline_quote": (commercial.DeclineQuoteForm,),
    "draw_up_contract": (contracts.ContractForm,),
    "end_contract": (contracts.EndContractForm,),
    "contract_authority_told": (contracts.AuthorityToldForm,),
    "add_work_order": (contracts.WorkOrderForm,),
    "close_work_order": (contracts.CloseWorkOrderForm,),
    "record_historical_release_evidence": (releases.HistoricalReleaseEvidenceForm,),
    "record_release_certificate": (releases.CertificateForm,),
    "record_defect": (defects.DefectForm,),
    "record_damage_drawing": (aircraft_records_forms.DrawingForm,),
    "revise_damage_drawing": (aircraft_records_forms.DrawingForm,),
    "record_damage_entry": (aircraft_records_forms.DamageForm,),
    "revise_damage_entry": (aircraft_records_forms.DamageForm,),
    "record_technical_log_flight": (aircraft_records_forms.FlightForm,),
    "transcribe_technical_log_report": (
        aircraft_records_forms.FlightReportForm,
        "Password and Authenticator Code",
    ),
    "link_technical_log_release": (aircraft_records_forms.ReportReleaseForm,),
    "close_defect": (defects.CloseForm,),
    "record_repeat_action": (defects.RepeatActionForm,),
    "add_component": (components.ComponentForm,),
    "fit_component": (components.FitForm,),
    "remove_component": (components.RemoveForm,),
    "review_component": (components.ReviewForm,),
    "component_life_from": (components.LifeFromForm,),
    "change_component_limit": (components.LimitForm,),
    "record_change": (modifications.ChangeForm,),
    "embody_change": (modifications.EmbodiedForm,),
    "record_bulletin": (modifications.BulletinForm,),
    "decide_bulletin": (modifications.DecisionForm,),
    "record_weighing": (modifications.WeighingForm,),
    "record_weight_schedule": (modifications.ScheduleForm,),
    "enter_utilisation": (aircraft.UtilisationForm,),
    "make_unserviceable": (aircraft.UnserviceableForm,),
    "make_serviceable": (),
    "add_counter": (aircraft.CounterForm,),
    "records_received": (aircraft.RecordsReceivedForm, "Whether the Transfer Is Complete"),
    "start_transfer": (),
    "set_transfer_item": (configuration.ItemForm,),
    "add_position": (configuration.PositionForm,),
    "record_position": (configuration.RecordPositionForm,),
    "sign_baseline": (),
    "set_up_programme": (programme.ProgrammeForm,),
    "add_task": (programme.TaskForm,),
    "record_review": (programme.ReviewForm,),
    "add_departure": (programme.DepartureForm,),
    "departure_copy_sent": (programme.DepartureDateForm,),
    "withdraw_departure": (programme.DepartureDateForm,),
    "start_annual_review": (),
    "note_annual_review": (programme.AnnualReviewForm,),
    "complete_annual_review": (programme.CompleteReviewForm,),
    "record_work": (programme.WorkForm,),
    "retire_task": (),
    "record_release": (),
    "add_directive": (directives.DirectiveForm,),
    "add_directive_source": (directives.SourceForm,),
    "check_directive_source": (directives.SourceCheckForm,),
    "decide_directive": (directives.DecisionForm,),
    "comply_directive": (directives.ComplianceForm,),
    "terminate_directive": (directives.TerminationForm,),
    "holding_basis": (maintenance_data.HoldingBasisForm,),
    "add_data_query": (maintenance_data.DataQueryForm,),
    "follow_up_query": (maintenance_data.CorrespondenceForm,),
    "add_data": (maintenance_data.DataSetForm,),
    "record_external_team": (approval_procedures.ExternalTeamForm,),
    "record_concession": (approval_procedures.ConcessionForm,),
    "progress_concession": (approval_procedures.ConcessionStepForm,),
    "record_design": (approval_procedures.EngineeringDesignForm,),
    "progress_design": (approval_procedures.EngineeringDesignStepForm,),
    "report_data_inaccuracy": (approval_procedures.InaccuracyForm,),
    "follow_up_data_inaccuracy": (approval_procedures.InaccuracyFollowUpForm,),
    "add_revision": (maintenance_data.RevisionForm,),
    "record_check": (maintenance_data.CheckForm,),
    "customer_status": (maintenance_data.CustomerStatusForm,),
    "end_holding": (maintenance_data.EndHoldingForm,),
    "issue_notice": (documentation.NoticeForm,),
    "assign_reading": (documentation.ReadingForm,),
    "acknowledge_reading": (),
    "add_document": (documentation.DocumentForm,),
    "change_document": (documentation.ChangeDocumentForm,),
    "start_revision": (documentation.RevisionForm, documentation.ExpositionRevisionForm),
    "put_revision_in_review": (),
    "return_revision_to_draft": (),
    "record_revision_approval": (documentation.ApprovalForm,),
    "issue_revision": (documentation.IssueForm,),
    "withdraw_revision": (documentation.WithdrawForm,),
    "record_revision_sent": (documentation.SubmissionForm,),
    "add_maintenance_authorisation": (people.MaintenanceAuthorisationForm,),
    "withdraw_maintenance_authorisation": (people.MaintenanceAuthorisationWithdrawalForm,),
    "record_maintenance_experience": (people.ExperienceEvidenceForm,),
    "withdraw_maintenance_experience": (people.ExperienceWithdrawalForm,),
    "add_recurrent_training": (training.PersonTrainingForm,),
    "start_assessment": (competency_forms.StartAssessment,),
    "assessment_standard": (competency_forms.MinimumForm,),
    "assessment_checks": (competency_forms.ChecksForm,),
    "assessment_question": (competency_forms.AnswerForm,),
    "assessment_observation": (competency_forms.ObservationForm,),
    "assessment_verdict": (competency_forms.VerdictForm,),
    "assessment_candidate": (competency_forms.CandidateForm,),
    "assessment_support": (competency_forms.MeasureForm,),
    "assessment_progress": (competency_forms.ProgressForm,),
    "assessment_ability": (competency_forms.ChangeForm,),
    "record_training": (training.TrainingRecordForm,),
    "book_training": (training.BookingForm,),
    "record_not_required": (training.NotRequiredForm,),
    "end_not_required": (),
    "change_training_cycle": (training.CycleForm,),
    "add_person": (people.PersonForm,),
    "change_person": (people.PersonForm,),
    "add_review_staff": (reviews.ReviewStaffForm,),
    "record_review_authorisation": (reviews.ReviewAuthorisationForm,),
    "update_involvement": (reviews.InvolvementForm,),
    "record_restoration": (reviews.RestorationForm,),
    "record_certificate": (reviews.CertificateForm,),
    "start_review": (reviews.ReviewStartForm,),
    "review_details": (reviews.DetailsForm,),
    "issue_certificate": ("Password and Authenticator Code",),
    "record_review_item": (reviews.ItemForm,),
    "close_review_finding": (reviews.ClosureForm,),
    "void_certificate": (reviews.VoidForm,),
    "extend_certificate": (reviews.ExtensionForm, "Password and Authenticator Code"),
    "certificate_copy_sent": (reviews.CopySentForm,),
    "extension_copy_sent": (reviews.CopySentForm,),
    "export_organisation": (),
    "export_aircraft": (),
    "load_import": (imports.LoadForm,),
    "check_import": (
        "For Each Value Loaded: That It Agrees with the Source, or the Value in the Source",
    ),
    "add_problem": (acceptance.ProblemForm,),
    "add_problem_note": (acceptance.NoteForm,),
    "record_records_approval": (acceptance.ApprovalForm,),
    "record_parallel_run": (acceptance.ParallelRunForm,),
    "change_organisation_details": (organisations.DetailsForm,),
    "record_approval_held": (organisations.ApprovalHeldForm,),
    "end_approval_held": (organisations.EndApprovalForm,),
    # Approval and Scope (REQ-682 to REQ-684).
    "add_authority_audit": (oversight.AuditForm,),
    "record_audit_evidence": (oversight.AuditEvidence,),
    "raise_authority_finding": (oversight.FindingForm,),
    "record_authority_response": (oversight.ResponseForm,),
    "add_organisation_change": (organisations.OrganisationChangeForm,),
    "record_change_evidence": (organisations.ChangeEvidenceForm,),
    "set_approval_privileges": (organisations.PrivilegesForm,),
    "add_scope_line": (organisations.ScopeLineForm,),
    "remove_scope_line": (organisations.RemoveScopeLineForm,),
    "set_lead_times": (organisations.LeadTimesForm,),
    "set_reweigh_threshold": (organisations.ReweighThresholdForm,),
    "set_deferral_limits": (organisations.DeferralLimitsForm,),
    "add_user": (accounts.AddUserForm, "Password and Authenticator Code"),
    "set_user_roles": (
        accounts.RolesForm,
        "Password and Authenticator Code",
    ),
    "set_user_active": (
        "Active or Inactive",
        "Password and Authenticator Code",
    ),
    "reset_user_password": ("Password and Authenticator Code",),
    "reset_user_second_factor": ("Password and Authenticator Code",),
    "end_user_sessions": ("Code From the Administrator's Authenticator Application",),
    "change_password": (accounts.ChangePasswordForm,),
    "display_settings": (accounts.DisplayForm,),
    "end_other_sessions": ("Code From Your Authenticator Application",),
    "end_session": ("Code From Your Authenticator Application",),
    "passkey_sign_in": ("User Name", "Passkey Response"),
    "verify_passkey": ("Passkey Response",),
    "add_passkey": ("Passkey Name", "Passkey Response"),
    "remove_passkey": ("Passkey", "Password and Authenticator Code"),
    "passkey_settings": ("Password and Authenticator Code",),
    "sign_in": ("User Name", "Password"),
    "code": ("Code From the Authenticator Application",),
    "set_up": ("Code From the Authenticator Application",),
    "sign_out": (),
    # The Part-66 licence route (REQ-710 to REQ-716).
    "record_licence_aim": (licensing.AimForm,),
    "record_category_held": (licensing.CategoryHeldForm,),
    "record_examination": (licensing.AttemptForm,),
    "record_examination_result": (licensing.ResultForm,),
    "record_employment": (licensing.EmploymentForm,),
    "confirm_employment": (licensing.ConfirmEmploymentForm,),
    "end_employment": (licensing.EndEmploymentForm,),
    "record_experience_entry": (licensing.EntryForm,),
    "countersign_experience_entry": (licensing.CountersignForm,),
    # Type training and on the job training (REQ-720 to REQ-729).
    "record_type_course": (licensing.TypeCourseForm,),
    "record_course_results": (licensing.CourseResultsForm,),
    "record_type_examination": (licensing.TypeExaminationForm,),
    "designate_training_staff": (licensing.DesignationForm,),
    "end_designation": (licensing.EndDesignationForm,),
    "start_task_programme": (licensing.ProgrammeForm,),
    "record_task": (licensing.TaskForm,),
    "countersign_task": (licensing.CountersignForm,),
    "record_recommendation": (licensing.RecommendationForm,),
    "record_final_assessment": (licensing.FinalAssessmentForm,),
    "set_training_rules": (licensing.TrainingRulesForm,),
}

# Every address that only shows something.
READS = frozenset(
    {
        "safety_reports",
        "safety_report",
        "occurrences",
        "occurrence",
        "hazard_log",
        "hazard",
        "actions",
        "action",
        "compliance_monitoring",
        "audit",
        "finding",
        "home",
        "staff_roster",
        "dispatch_board",
        "load_and_capacity",
        "planning_settings",
        "suppliers",
        "goods_in",
        "goods_receipt",
        "stores_stock",
        "quarantine_register",
        "quarantine_item",
        "stock_entry",
        "store_locations",
        "custody_appointments",
        "stores_disposition",
        "tool_register",
        "check_flights",
        "check_flight",
        "equipment_lists",
        "equipment_list",
        "fabricated_parts",
        "fabricated_part",
        "permits",
        "flight_conditions",
        "permit",
        "alternative_tooling",
        "alternative_tool",
        "tooling_needs",
        "tooling_evaluation",
        "tool_providers",
        "tool_provider",
        "calibration_order",
        "calibration_certificate",
        "tool_record",
        "tool_issue",
        "tool_impact_case",
        "tool_impact_candidate",
        "tool_delegations",
        "supplier",
        "staffing_plan",
        "work_packages",
        "work_package",
        "dashboard",
        "competency_assessments",
        "competency_form",
        "recurrent_training",
        "help",
        "transfers",
        "set_up_configuration",
        "aircraft_forecast",
        "aircraft_configuration",
        "baseline",
        "contracts",
        "contract",
        "enquiries",
        "enquiry",
        "commercial_settings",
        "invoice",
        "invoices",
        "marketplace",
        "marketplace_listing",
        "outgoing_enquiry",
        "quotes",
        "quote",
        "release_to_service",
        "release_certificate",
        "programmes",
        "components",
        "modifications",
        "weight_and_balance",
        "component",
        "defects",
        "damage_register",
        "damage_drawing",
        "damage_entry",
        "technical_log",
        "technical_log_flight",
        "technical_log_report",
        "maintenance_history",
        "aircraft_maintenance_history",
        "defect",
        "repeat_defects",
        "aircraft",
        "programme",
        "directives",
        "directive_status",
        "maintenance_data",
        "data_query",
        "data_set",
        "external_team",
        "external_teams",
        "concessions",
        "concession",
        "design",
        "designs",
        "procedures_by_approval",
        "data_inaccuracies",
        "data_inaccuracy",
        "aircraft_data",
        "review_schedule",
        "review_staff",
        "staff_recency",
        "maintenance_experience",
        "organisation_chart",
        "staff",
        "customers",
        "customer",
        "person",
        "aircraft_review",
        "review",
        "certificate",
        "records_export",
        "imports",
        "import_report",
        "problem_log",
        "organisation",
        "organisation_changes",
        "authority_oversight",
        "settings",
        "users",
        "access_log",
        "manuals",
        "notices",
        "notice",
        "required_reading",
        "document",
        "revisions",
        "exposition",
        "basic_examinations",
        "experience_logbook",
        "experience_logbook_application",
        "experience_logbook_csv",
        "type_training",
        "on_the_job_training",
    }
)

# Addresses open to anyone signed in, whatever their roles, and those of sign-in itself.
ANY_SIGNED_IN = "Any Signed-In User, for Themselves"
SIGNING_IN = "Anyone, to Sign In or Out"
WITHOUT_AN_ACTION = {
    "verify_passkey": ANY_SIGNED_IN,
    "add_passkey": ANY_SIGNED_IN,
    "remove_passkey": ANY_SIGNED_IN,
    "passkey_settings": ANY_SIGNED_IN,
    "passkey_sign_in": SIGNING_IN,
    "change_password": ANY_SIGNED_IN,
    "assessment_candidate": ANY_SIGNED_IN,
    "display_settings": ANY_SIGNED_IN,
    "end_other_sessions": ANY_SIGNED_IN,
    "end_session": ANY_SIGNED_IN,
    "sign_in": SIGNING_IN,
    "code": SIGNING_IN,
    "set_up": SIGNING_IN,
    "sign_out": SIGNING_IN,
}


@dataclass(frozen=True)
class Rule:
    """One address that changes something."""

    name: str
    address: str
    action: Action | None
    does: str
    sets: tuple[str, ...]

    @property
    def who(self) -> str:
        if self.action is None:
            return WITHOUT_AN_ACTION[self.name]
        return ", ".join(role.label for role in Role if role in MATRIX[self.action])


def patterns() -> list[URLPattern]:
    """Return every address of the application."""
    return [p for p in get_resolver().url_patterns if isinstance(p, URLPattern) and p.name]


def _labels(sets: Sets) -> Iterator[str]:
    for one in sets:
        if isinstance(one, str):
            yield one
        else:
            yield from (str(field.label) for field in one.base_fields.values())


def rules() -> list[Rule]:
    """Return every address that changes something, in the order of the addresses."""
    found = []
    for pattern in patterns():
        name = str(pattern.name)
        if name not in WRITES:
            continue
        view = pattern.callback
        does = (view.__doc__ or "").strip().splitlines()[0].rstrip(".")
        found.append(
            Rule(
                name=name,
                address="/" + str(pattern.pattern),
                action=getattr(view, "action", None),
                does=does,
                sets=tuple(_labels(WRITES[name])),
            )
        )
    return found


START = "<!-- The table below is written by the command. Do not edit it by hand. -->"
END = "<!-- End of the table written by the command. -->"


def table() -> str:
    """Return the table of architecture/fields-by-action.md."""
    lines = [
        "| Action | Roles | Address | What It Does | Values It May Set |",
        "|---|---|---|---|---|",
    ]
    for rule in rules():
        action = rule.action.value if rule.action is not None else "None"
        sets = "; ".join(rule.sets) if rule.sets else "None"
        lines.append(f"| {action} | {rule.who} | `{rule.address}` | {rule.does} | {sets} |")
    return "\n".join(lines)


def written_table(document: str) -> str:
    """Return the table as it stands in the document."""
    return document.split(START, 1)[1].split(END, 1)[0].strip()


def with_table(document: str) -> str:
    """Return the document with its table made afresh."""
    before, rest = document.split(START, 1)
    after = rest.split(END, 1)[1]
    return f"{before}{START}\n\n{table()}\n\n{END}{after}"
