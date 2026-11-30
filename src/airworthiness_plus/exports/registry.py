"""Every type of record, and how each belongs to an aircraft (REQ-134 to REQ-136).

A type of record that is not listed here fails the build
(``tests/test_exports.py``), so that a new type cannot be added without
being exported (hazard H-012).
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.db import models
from django.db.models import Q

from airworthiness_plus.acceptance.models import Problem, ProblemNote
from airworthiness_plus.accounts.models import User
from airworthiness_plus.aircraft import services as aircraft_services
from airworthiness_plus.aircraft.models import Aircraft, Counter, UtilisationEntry
from airworthiness_plus.check_flights.models import CheckFlight, CheckFlightResult
from airworthiness_plus.commercial.models import (
    DirectoryEnquiry,
    Enquiry,
    Invoice,
    InvoicedRelease,
    InvoiceLine,
    Payment,
    Quote,
    QuoteLine,
)
from airworthiness_plus.commercial.models import Settings as CommercialSettings
from airworthiness_plus.approval_procedures.models import (
    Concession,
    ConcessionStep,
    DataInaccuracy,
    DataInaccuracyFollowUp,
    EngineeringDesign,
    EngineeringDesignStep,
    ExternalTeam,
)
from airworthiness_plus.components.models import Component, Installation
from airworthiness_plus.configuration.models import Baseline, Position, Transfer, TransferItem
from airworthiness_plus.contracts.models import Contract, WorkOrder
from airworthiness_plus.customers.models import Customer
from airworthiness_plus.defects.models import (
    AircraftDrawing,
    DamageEntry,
    Defect,
    FlightDetail,
    FlightEvent,
    FlightReport,
    FlightReportRelease,
    RepeatAction,
    TechnicalLogRelease,
    TechnicalLogSystem,
)
from airworthiness_plus.directives.models import Applicability, Compliance, Directive, Source
from airworthiness_plus.equipment_lists.models import (
    EquipmentItem,
    EquipmentList,
    ListDeferral,
    ListNotice,
)
from airworthiness_plus.fabrication.models import (
    FabricatedPart,
    FabricationInspection,
    FabricationScope,
from airworthiness_plus.documentation.models import (
    ControlledDocument,
    DocumentRevision,
    Notice,
    Reading,
    ReadingRecipient,
)
from airworthiness_plus.imports.models import Load, LoadedValue, ValueCheck
from airworthiness_plus.licensing.models import (
    CategoryHeld,
    EmploymentPeriod,
    ExaminationAttempt,
    ExperienceEntry,
    FinalAssessment,
    LicenceAim,
    TaskProgramme,
    TaskRecord,
    TrainingDesignation,
    TrainingRules,
    TypeCourse,
    TypeExamination,
)
from airworthiness_plus.logistics.models import (
    Receipt,
    ReceivingCheck,
    ReceivingDisposition,
    StockAllocation,
    StockAppointment,
    StockAppointmentWithdrawal,
    StockCount,
    StockEntry,
    StockMovement,
    StockPosting,
    StockResolution,
    StockSubstitution,
    StoreLocation,
    SubcontractorAssessment,
    Supplier,
    SupplierEvaluation,
)
from airworthiness_plus.logistics.quarantine_models import (
    QuarantineCompletion,
    QuarantineDecision,
    QuarantineItem,
    QuarantineResponsibility,
    QuarantineResponsibilityEnd,
)
from airworthiness_plus.maintenance_data.models import AmendmentCheck, DataSet, Revision
from airworthiness_plus.management_system.models import (
    Action,
    Audit,
    AuditCycle,
    Finding,
    Hazard,
    Occurrence,
    OccurrenceSending,
    SafetyReport,
    SafetySubmission,
from airworthiness_plus.maintenance_data.models import (
    AmendmentCheck,
    DataQuery,
    DataSet,
    MaintenanceBoardSample,
    QueryCorrespondence,
    Revision,
)
from airworthiness_plus.modifications.models import Bulletin, Change, Weighing, WeightSchedule
from airworthiness_plus.organisations.models import (
    Approval,
    Organisation,
    OrganisationChange,
    ScopeLine,
)
from airworthiness_plus.oversight.models import AuthorityAudit, AuthorityFinding
from airworthiness_plus.people.models import (
    ExperienceEvidence,
    ExperienceWithdrawal,
    MaintenanceAuthorisation,
    MaintenanceAuthorisationWithdrawal,
    Person,
    RecurrentTraining,
)
from airworthiness_plus.permits.models import Attestation, FlightConditions, Permit, PermitNotice
from airworthiness_plus.planning.models import (
    WorkCard,
    WorkCardAttestation,
    WorkCardSigningJob,
    WorkCardStepSignOff,
    WorkPackage,
)
from airworthiness_plus.programme.models import (
    AnnualReview,
    Departure,
    Programme,
    Task,
    WorkDone,
)
from airworthiness_plus.releases.models import HistoricalReleaseEvidence, Release
from airworthiness_plus.reviews.models import (
    Certificate,
    Extension,
    Review,
    ReviewItem,
    ReviewStaff,
)
from airworthiness_plus.sample.models import Added
from airworthiness_plus.staffing.dispatch_models import DispatchAssignment, DispatchWindow
from airworthiness_plus.staffing.models import Absence, Demand, Report
from airworthiness_plus.staffing.models import Review as StaffingReview
from airworthiness_plus.staffing.roster_models import (
    BankHoliday,
    Handover,
    PublishedRoster,
    PublishedShift,
    Settings,
    Shift,
    ShiftPattern,
    StaffingMinimum,
)
from airworthiness_plus.tooling.assessment_models import (
    AlternativeToolAssessment,
    AlternativeToolDecision,
    AlternativeToolStep,
    ToolingEvaluation,
    ToolingNeed,
)
from airworthiness_plus.tooling.calibration_models import (
    CalibrationCertificate,
    CalibrationMovement,
    CalibrationOrder,
    CalibrationReinstatement,
    CalibrationResult,
    CertificateDecision,
    ToolImpactCase,
    ToolServiceProviderAuthorisation,
)
from airworthiness_plus.tooling.custody_models import (
    HistoricalToolClaim,
    ReleaseGeneralVerification,
    ToolIssue,
    ToolPreUseInspection,
    ToolReturn,
    ToolUse,
    WorkPackageApproval,
)
from airworthiness_plus.tooling.impact_models import (
    ImpactCandidate,
    ImpactDisposition,
    ImpactFollowUp,
    ImpactFollowUpEvidence,
    ImpactSearch,
    ImpactTransition,
)
from airworthiness_plus.tooling.models import (
    Tool,
    ToolControlEvent,
    ToolControlRevision,
    ToolDelegation,
    ToolDelegationWithdrawal,
)
from airworthiness_plus.training.models import (
    AbilityChange,
    Assessment,
    AssessmentStandard,
    SupportMeasure,
    TrainingBooking,
    TrainingCycle,
    TrainingExemption,
    TrainingRecord,
)


@dataclass(frozen=True)
class Exported:
    """One type of record.

    ``of_aircraft`` gives the records of this type that belong to an
    aircraft. With none, the type is part of the organisation's record
    only.
    """

    model: type[models.Model]
    of_aircraft: Callable[[Aircraft], Q] | None

    @property
    def table(self) -> str:
        """Return the name of the table, which is the record type in the history."""
        return self.model._meta.db_table


def _by(lookup: str) -> Callable[[Aircraft], Q]:
    return lambda aircraft: Q(**{lookup: aircraft})


def _every(aircraft: Aircraft) -> Q:
    # Every directive the organisation records is assessed against every aircraft.
    return Q()


def _maintenance_data(prefix: str = "") -> Callable[[Aircraft], Q]:
    # Maintenance data applies to an aircraft through its type rating.
    return lambda aircraft: (
        Q(**{f"{prefix}customer_aircraft": aircraft})
        | Q(
            **{
                f"{prefix}customer_aircraft__isnull": True,
                f"{prefix}applies_to__contains": [aircraft.type_rating],
            }
        )
        | Q(
            **{
                f"{prefix}pk__in": WorkCard.objects.filter(package__aircraft=aircraft).values(
                    "data_set_id"
                )
            }
        )
    )


def _impact_candidate(prefix: str = "") -> Callable[[Aircraft], Q]:
    paths = (
        "work__aircraft",
        "use__card__package__aircraft",
        "issue__work_approval__package__aircraft",
        "claim__work__aircraft",
        "claim__card__package__aircraft",
    )

    def belongs_to(aircraft: Aircraft) -> Q:
        return Q(*(Q(**{prefix + path: aircraft}) for path in paths), _connector=Q.OR)

    return belongs_to


REGISTRY: tuple[Exported, ...] = (
    Exported(Organisation, None),
    Exported(Approval, None),
    Exported(ScopeLine, None),
    Exported(OrganisationChange, None),
    Exported(AuthorityAudit, None),
    Exported(AuthorityFinding, None),
    Exported(User, None),
    Exported(Person, None),
    Exported(MaintenanceAuthorisation, None),
    Exported(MaintenanceAuthorisationWithdrawal, None),
    Exported(ExperienceEvidence, None),
    Exported(ExperienceWithdrawal, None),
    Exported(RecurrentTraining, None),
    Exported(TrainingCycle, None),
    Exported(TrainingRecord, None),
    Exported(TrainingExemption, None),
    Exported(TrainingBooking, None),
    Exported(AssessmentStandard, None),
    Exported(Assessment, None),
    Exported(SupportMeasure, None),
    Exported(AbilityChange, None),
    # The Part-66 licence route belongs to the person, not to an aircraft (REQ-719).
    Exported(LicenceAim, None),
    Exported(CategoryHeld, None),
    Exported(ExaminationAttempt, None),
    Exported(EmploymentPeriod, None),
    Exported(ExperienceEntry, None),
    Exported(TypeCourse, None),
    Exported(TypeExamination, None),
    Exported(TrainingDesignation, None),
    Exported(TaskProgramme, None),
    Exported(TaskRecord, None),
    Exported(FinalAssessment, None),
    Exported(TrainingRules, None),
    # The owner is part of the aircraft's record (REQ-208): every customer that
    # has ever owned it, so that the names in its history can be read
    # (independent review of 24 November 2026, finding 12).
    Exported(Customer, lambda aircraft: Q(pk__in=aircraft_services.every_owner(aircraft))),
    Exported(Aircraft, lambda aircraft: Q(pk=aircraft.pk)),
    Exported(Counter, _by("aircraft")),
    Exported(UtilisationEntry, _by("counter__aircraft")),
    Exported(Programme, _by("aircraft")),
    Exported(Task, _by("programme__aircraft")),
    Exported(WorkDone, _by("aircraft")),
    Exported(Departure, _by("programme__aircraft")),
    Exported(AnnualReview, _by("programme__aircraft")),
    Exported(Release, _by("work__aircraft")),
    Exported(HistoricalReleaseEvidence, _by("work__aircraft")),
    Exported(Contract, _by("aircraft")),
    Exported(WorkOrder, _by("aircraft")),
    Exported(WorkPackage, _by("aircraft")),
    Exported(WorkCard, _by("package__aircraft")),
    Exported(WorkCardAttestation, _by("card__package__aircraft")),
    Exported(WorkCardSigningJob, _by("card__package__aircraft")),
    Exported(WorkCardStepSignOff, _by("card__package__aircraft")),
    Exported(Defect, _by("aircraft")),
    Exported(AircraftDrawing, _by("aircraft")),
    Exported(DamageEntry, _by("aircraft")),
    Exported(FlightEvent, _by("aircraft")),
    Exported(FlightReport, _by("flight__aircraft")),
    Exported(FlightReportRelease, _by("report__flight__aircraft")),
    Exported(TechnicalLogSystem, _by("aircraft")),
    Exported(TechnicalLogRelease, _by("release__work__aircraft")),
    Exported(FlightDetail, _by("flight__aircraft")),
    # What was done about the same defect on the aircraft's type.
    Exported(RepeatAction, lambda aircraft: Q(type_rating=aircraft.type_rating)),
    # Components fitted to the aircraft or named in a flight report, with fitting history.
    Exported(
        Component,
        lambda aircraft: (
            Q(installations__aircraft=aircraft) | Q(flightreport__flight__aircraft=aircraft)
        ),
    ),
    Exported(Installation, lambda aircraft: Q(component__installations__aircraft=aircraft)),
    Exported(Bulletin, _by("aircraft")),
    Exported(Change, _by("aircraft")),
    Exported(Weighing, _by("aircraft")),
    Exported(WeightSchedule, _by("aircraft")),
    Exported(Transfer, _by("aircraft")),
    Exported(TransferItem, _by("transfer__aircraft")),
    Exported(Position, _by("aircraft")),
    Exported(Baseline, _by("aircraft")),
    Exported(Directive, _every),
    # The sources checked for directives are checked for every aircraft.
    Exported(Source, _every),
    Exported(Applicability, _by("aircraft")),
    Exported(Compliance, _by("applicability__aircraft")),
    Exported(MaintenanceBoardSample, None),
    Exported(DataSet, _maintenance_data()),
    Exported(Revision, _maintenance_data("data_set__")),
    Exported(AmendmentCheck, _maintenance_data("data_set__")),
    Exported(DataQuery, _maintenance_data("data_set__")),
    Exported(QueryCorrespondence, _maintenance_data("query__data_set__")),
    # Documentation (Phase 6): the organisation's record, not an aircraft's.
    Exported(ControlledDocument, None),
    Exported(DocumentRevision, None),
    Exported(Notice, None),
    Exported(Reading, None),
    Exported(ReadingRecipient, None),
    # Data inaccuracy reports (REQ-741, REQ-742), with the data they are about.
    Exported(Concession, None),
    Exported(ConcessionStep, None),
    Exported(EngineeringDesign, _by("aircraft")),
    Exported(EngineeringDesignStep, _by("case__aircraft")),
    Exported(ExternalTeam, None),
    Exported(DataInaccuracy, _maintenance_data("data_set__")),
    Exported(DataInaccuracyFollowUp, _maintenance_data("report__data_set__")),
    Exported(ReviewStaff, None),
    Exported(Certificate, _by("aircraft")),
    Exported(Extension, _by("certificate__aircraft")),
    Exported(Review, _by("aircraft")),
    Exported(ReviewItem, _by("review__aircraft")),
    # Maintenance check flights (REQ-484 to REQ-488): each is an aircraft's.
    Exported(CheckFlight, _by("aircraft")),
    Exported(CheckFlightResult, _by("flight__aircraft")),
    # Minimum equipment lists (REQ-479 to REQ-483): each is an aircraft's.
    Exported(EquipmentList, _by("aircraft")),
    Exported(ListNotice, _by("equipment_list__aircraft")),
    Exported(EquipmentItem, _by("equipment_list__aircraft")),
    Exported(ListDeferral, _by("defect__aircraft")),
    # Fabricated parts (REQ-475 to REQ-478): those made for a package of the aircraft are its.
    Exported(FabricationScope, None),
    Exported(FabricatedPart, _by("package__aircraft")),
    Exported(FabricationInspection, _by("part__package__aircraft")),
    # Flight conditions and permits to fly (REQ-468 to REQ-474; CAO.A.090(a)(4)).
    Exported(FlightConditions, _by("aircraft")),
    Exported(Attestation, _by("conditions__aircraft")),
    Exported(Permit, _by("aircraft")),
    Exported(PermitNotice, _by("permit__aircraft")),
    Exported(Problem, None),
    Exported(ProblemNote, None),
    Exported(Load, None),
    Exported(LoadedValue, None),
    Exported(ValueCheck, None),
    # That a part of the sample was added. Only a sample organisation has any.
    Exported(Added, None),
    Exported(Demand, None),
    Exported(StaffingReview, None),
    Exported(Supplier, None),
    # Commercial (Phase 8): the organisation's, not an aircraft's.
    Exported(CommercialSettings, None),
    Exported(Enquiry, None),
    Exported(DirectoryEnquiry, None),
    Exported(Quote, None),
    Exported(QuoteLine, None),
    Exported(Invoice, None),
    Exported(InvoiceLine, None),
    Exported(InvoicedRelease, None),
    Exported(Payment, None),
    Exported(SupplierEvaluation, None),
    Exported(Receipt, None),
    Exported(ReceivingCheck, None),
    Exported(ReceivingDisposition, None),
    Exported(StockEntry, None),
    Exported(StoreLocation, None),
    Exported(StockResolution, None),
    Exported(StockPosting, None),
    Exported(StockCount, None),
    Exported(StockMovement, None),
    Exported(StockAppointment, None),
    Exported(StockAppointmentWithdrawal, None),
    Exported(StockAllocation, None),
    Exported(StockSubstitution, None),
    Exported(SubcontractorAssessment, None),
    # Quarantine and Scrap (REQ-460 to REQ-463): an item removed from an aircraft is its record.
    Exported(QuarantineItem, _by("aircraft")),
    Exported(QuarantineDecision, _by("item__aircraft")),
    Exported(QuarantineCompletion, _by("item__aircraft")),
    Exported(QuarantineResponsibility, None),
    Exported(QuarantineResponsibilityEnd, None),
    Exported(
        Tool,
        lambda aircraft: (
            Q(
                pk__in=ToolIssue.objects.filter(work_approval__package__aircraft=aircraft).values(
                    "tool_id"
                )
            )
            | Q(
                pk__in=HistoricalToolClaim.objects.filter(
                    Q(card__package__aircraft=aircraft) | Q(work__aircraft=aircraft)
                ).values("tool_id")
            )
        ),
    ),
    Exported(WorkPackageApproval, _by("package__aircraft")),
    Exported(ToolIssue, _by("work_approval__package__aircraft")),
    Exported(ToolPreUseInspection, _by("card__package__aircraft")),
    Exported(ToolUse, _by("card__package__aircraft")),
    Exported(ToolReturn, _by("issue__work_approval__package__aircraft")),
    Exported(
        HistoricalToolClaim,
        lambda aircraft: Q(card__package__aircraft=aircraft) | Q(work__aircraft=aircraft),
    ),
    Exported(ReleaseGeneralVerification, _by("release__work__aircraft")),
    Exported(ToolServiceProviderAuthorisation, None),
    Exported(CalibrationOrder, None),
    Exported(CalibrationMovement, None),
    Exported(CalibrationCertificate, None),
    Exported(CalibrationResult, None),
    Exported(CertificateDecision, None),
    Exported(ToolImpactCase, None),
    Exported(ImpactSearch, None),
    Exported(ImpactCandidate, _impact_candidate()),
    Exported(ImpactDisposition, _impact_candidate("candidate__")),
    Exported(ImpactFollowUp, _impact_candidate("candidate__")),
    Exported(ImpactFollowUpEvidence, _impact_candidate("follow_up__candidate__")),
    Exported(ImpactTransition, None),
    Exported(CalibrationReinstatement, None),
    Exported(ToolControlRevision, None),
    Exported(ToolControlEvent, None),
    Exported(ToolDelegation, None),
    Exported(ToolDelegationWithdrawal, None),
    # Alternative tooling and tooling need evaluations (REQ-464 to REQ-467).
    Exported(AlternativeToolAssessment, None),
    Exported(AlternativeToolStep, None),
    Exported(AlternativeToolDecision, None),
    Exported(ToolingEvaluation, None),
    Exported(ToolingNeed, None),
    Exported(Report, None),
    Exported(Absence, None),
    Exported(BankHoliday, None),
    Exported(ShiftPattern, None),
    Exported(StaffingMinimum, None),
    Exported(PublishedShift, None),
    Exported(DispatchAssignment, _by("card__package__aircraft")),
    Exported(DispatchWindow, _by("package__aircraft")),
    Exported(Handover, _by("package__aircraft")),
    Exported(PublishedRoster, None),
    Exported(Settings, None),
    Exported(Shift, None),
    # The Management System (REQ-532): records of the organisation, not of one aircraft.
    Exported(AuditCycle, None),
    Exported(Audit, None),
    Exported(Finding, None),
    Exported(Hazard, None),
    Exported(SafetyReport, None),
    # The private table exports its value-free history. See migration 0005.
    Exported(SafetySubmission, None),
    Exported(Occurrence, _by("aircraft")),
    Exported(OccurrenceSending, _by("occurrence__aircraft")),
    Exported(Action, None),
)
