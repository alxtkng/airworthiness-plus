"""Compliance Monitoring, Controls, Regulatory Clauses, and Audit models (REQ-420 to REQ-442)."""

from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation


class AuditType(models.TextChoices):
    """Whether an audit is planned on the annual schedule or unannounced."""

    PLANNED = "Planned", "Planned"
    UNANNOUNCED = "Unannounced", "Unannounced"


class FindingLevel(models.TextChoices):
    """Regulatory finding severity under 145.A.95, 145.B.350, and ISO 19011."""

    LEVEL_1 = "Level 1", "Level 1"
    LEVEL_2 = "Level 2", "Level 2"
    LEVEL_3 = "Level 3", "Level 3"
    OBSERVATION = "Observation", "Observation"


class FindingStatus(models.TextChoices):
    """Lifecycle status of a compliance finding."""

    OPEN = "Open", "Open"
    EXTENDED = "Extended", "Extended"
    AWAITING_VERIFICATION = "Awaiting Verification", "Awaiting Verification"
    CLOSED = "Closed", "Closed"


class AuditScope(models.TextChoices):
    """Whether an audit is Vertical (product line) or Horizontal (process)."""

    VERTICAL = "Vertical", "Vertical"
    HORIZONTAL = "Horizontal", "Horizontal"


class AuditMethod(models.TextChoices):
    """Audit method under CAP 2375 3.8.1 and 3.8.2."""

    SYSTEM = "System", "System / Procedure"
    SAMPLING = "Sampling", "Product Sampling"
    TRAIL = "Trail", "Trail / Investigation"


class FindingSourceType(models.TextChoices):
    """Origin of a finding under CAP 2375 3.8.3."""

    INTERNAL = "Internal", "Internal Audit"
    CAA = "CAA", "Civil Aviation Authority Audit"
    EXTERNAL = "External", "Customer / Subcontractor"


class OperationalGate(models.TextChoices):
    """CAP 1760 Stage 3 operational decision gate."""

    CONTINUE = "Continue", "Continue"
    CONTINUE_WITH_CONTROLS = "Continue with Controls", "Continue with Controls"
    STOP = "STOP", "Stop"


class RegulatoryFramework(models.TextChoices):
    """Supported aviation regulatory and safety frameworks (REQ-438)."""

    PART_CAO = "Part-CAO", "Part-CAO"
    PART_CAMO = "Part-CAMO", "Part-CAMO"
    PART_145 = "Part-145", "Part-145"
    PART_ML = "Part-ML", "Part-ML"
    ICAO_DOC_9859 = "ICAO Doc 9859", "ICAO Doc 9859"


class ClauseType(models.TextChoices):
    """Rule tier in UK CAA / EU 1321/2014."""

    IR = "IR", "Implementing Rule"
    AMC = "AMC", "Acceptable Means of Compliance"
    GM = "GM", "Guidance Material"
    STANDARD = "Standard", "Standard"


class ControlType(models.TextChoices):
    """COSO Internal Control classification (REQ-439)."""

    PREVENTIVE = "Preventive", "Preventive"
    DETECTIVE = "Detective", "Detective"
    CORRECTIVE = "Corrective", "Corrective"


class EffectivenessRating(models.TextChoices):
    """COSO Control Design and Operating Effectiveness rating (REQ-439)."""

    EFFECTIVE = "Effective", "Effective"
    PARTIALLY_EFFECTIVE = "Partially Effective", "Partially Effective"
    INEFFECTIVE = "Ineffective", "Ineffective"
    NOT_ASSESSED = "Not Assessed", "Not Assessed"


class LineOfDefence(models.TextChoices):
    """Three Lines Governance Model ownership (REQ-433)."""

    FIRST = "1st Line", "1st Line"
    SECOND = "2nd Line", "2nd Line"
    THIRD = "3rd Line", "3rd Line"


class RiskTier(models.TextChoices):
    """Audit Universe inherent risk tier for audit frequency planning."""

    HIGH = "High", "High"
    MEDIUM = "Medium", "Medium"
    LOW = "Low", "Low"


class EngagementStatus(models.TextChoices):
    """Lifecycle status of an ISO 19011 audit engagement."""

    PLANNED = "Planned", "Planned"
    FIELDWORK = "Fieldwork", "Fieldwork"
    REPORTING = "Reporting", "Reporting"
    COMPLETED = "Completed", "Completed"


class ArtefactType(models.TextChoices):
    """Classification of objective audit or control evidence."""

    DOCUMENT = "Document", "Document"
    RECORD_EXPORT = "Record Export", "Record Export"
    INTERVIEW_NOTE = "Interview Note", "Interview Note"
    INSPECTION_LOG = "Inspection Log", "Inspection Log"
    CERTIFICATE = "Certificate", "Certificate"


class RCAMethod(models.TextChoices):
    """Structured Root Cause Analysis technique."""

    FIVE_WHYS = "5 Whys", "5 Whys"
    FISHBONE = "Fishbone", "Fishbone"
    BOWTIE = "Bowtie", "Bowtie"
    OTHER = "Other", "Other"


class CAPAActionType(models.TextChoices):
    """Whether a CAPA item is corrective or preventive (REQ-441)."""

    CORRECTIVE = "Corrective", "Corrective"
    PREVENTIVE = "Preventive", "Preventive"


class CAPAStatus(models.TextChoices):
    """Remediation lifecycle status for CAPA items."""

    OPEN = "Open", "Open"
    IN_PROGRESS = "In Progress", "In Progress"
    AWAITING_VERIFICATION = "Awaiting Verification", "Awaiting Verification"
    CLOSED = "Closed", "Closed"


class ConclusionRating(models.TextChoices):
    """Overall audit conclusion rating under IIA Standard 14.5."""

    SATISFACTORY = "Satisfactory", "Satisfactory"
    NEEDS_IMPROVEMENT = "Needs Improvement", "Needs Improvement"
    UNSATISFACTORY = "Unsatisfactory", "Unsatisfactory"


class RegulatoryClause(Record):
    """One regulatory clause from UK CAA / EU 1321/2014 or ICAO Doc 9859 (REQ-438)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    framework = models.CharField("Framework", max_length=30, choices=RegulatoryFramework.choices)
    reference = models.CharField("Reference", max_length=80)
    title = models.CharField("Title", max_length=250)
    clause_type = models.CharField(
        "Type", max_length=20, choices=ClauseType.choices, default=ClauseType.IR
    )
    parent_reference = models.CharField("Parent Reference", max_length=80, blank=True)
    source_amendment = models.CharField("Source or Amendment", max_length=120, blank=True)
    text = models.TextField("Text", blank=True)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["framework", "reference", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "framework", "reference"],
                condition=Q(superseded_by__isnull=True),
                name="active_regulatory_clause_unique_per_organisation",
            ),
            models.CheckConstraint(
                condition=~Q(reference="") & ~Q(title=""),
                name="regulatory_clause_has_reference_and_title",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.framework} {self.reference}"


class Control(Record):
    """One reusable internal control linked to regulations and hazards (REQ-439)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Reference", max_length=40)
    title = models.CharField("Control", max_length=200)
    description = models.TextField("Description", blank=True)
    control_type = models.CharField(
        "Control Type",
        max_length=20,
        choices=ControlType.choices,
        default=ControlType.PREVENTIVE,
    )
    owner = models.CharField("Owner", max_length=200)
    design_effectiveness = models.CharField(
        "Design Effectiveness",
        max_length=30,
        choices=EffectivenessRating.choices,
        default=EffectivenessRating.NOT_ASSESSED,
    )
    operating_effectiveness = models.CharField(
        "Operating Effectiveness",
        max_length=30,
        choices=EffectivenessRating.choices,
        default=EffectivenessRating.NOT_ASSESSED,
    )
    last_assessed_on = models.DateField("Last Assessed", null=True, blank=True)
    next_review_on = models.DateField("Next Review", null=True, blank=True)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["reference", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"],
                condition=Q(superseded_by__isnull=True),
                name="active_control_reference_unique_per_organisation",
            ),
            models.CheckConstraint(
                condition=~Q(reference="") & ~Q(title="") & ~Q(owner=""),
                name="control_has_reference_title_and_owner",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class ControlClauseLink(Record):
    """Many-to-many link between a Control and a RegulatoryClause (REQ-439)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    control = models.ForeignKey(Control, on_delete=models.PROTECT, related_name="clause_links")
    clause = models.ForeignKey(
        RegulatoryClause, on_delete=models.PROTECT, related_name="control_links"
    )
    rationale = models.TextField("Rationale", blank=True)

    class Meta:
        ordering = ["control_id", "clause_id", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["control", "clause"],
                name="control_clause_link_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.control} -> {self.clause}"


class ControlAssessment(Record):
    """Dated assessment of a Control's Design and Operating Effectiveness (REQ-439)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    control = models.ForeignKey(Control, on_delete=models.PROTECT, related_name="assessments")
    assessed_on = models.DateField("Assessed")
    assessor = models.CharField("Assessor", max_length=200)
    design_effectiveness = models.CharField(
        "Design Effectiveness", max_length=30, choices=EffectivenessRating.choices
    )
    operating_effectiveness = models.CharField(
        "Operating Effectiveness", max_length=30, choices=EffectivenessRating.choices
    )
    notes = models.TextField("Notes", blank=True)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["-assessed_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(assessor=""),
                name="control_assessment_has_assessor",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.control} ({self.assessed_on})"


class AuditUniverseItem(Record):
    """One auditable process or entity in the organisation's Audit Universe (REQ-440)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("Reference", max_length=40)
    process_area = models.CharField("Process Area", max_length=200)
    line_of_defence = models.CharField(
        "Line of Defence",
        max_length=20,
        choices=LineOfDefence.choices,
        default=LineOfDefence.FIRST,
    )
    risk_tier = models.CharField(
        "Risk Tier", max_length=20, choices=RiskTier.choices, default=RiskTier.MEDIUM
    )
    frequency_months = models.PositiveSmallIntegerField("Frequency (Months)", default=12)
    owner = models.CharField("Owner", max_length=200)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["reference", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"],
                condition=Q(superseded_by__isnull=True),
                name="active_audit_universe_reference_unique_per_organisation",
            ),
            models.CheckConstraint(
                condition=~Q(reference="")
                & ~Q(process_area="")
                & ~Q(owner="")
                & Q(frequency_months__gte=1),
                name="audit_universe_item_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.process_area}"


class AuditItem(Record):
    """One item in the organisation's Compliance Monitoring audit programme (REQ-420, REQ-421)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    area = models.CharField("Area", max_length=200)
    audit_type = models.CharField(
        "Audit Type", max_length=20, choices=AuditType.choices, default=AuditType.PLANNED
    )
    planned_on = models.DateField("Planned")
    auditor = models.CharField("Auditor", max_length=200)
    completed_on = models.DateField("Completed", null=True, blank=True)
    next_due_on = models.DateField("Next Due", null=True, blank=True)
    audit_scope = models.CharField(
        "Audit Scope", max_length=20, choices=AuditScope.choices, default=AuditScope.VERTICAL
    )
    functional_area = models.CharField("Functional Area", max_length=120, blank=True)
    audit_method = models.CharField(
        "Audit Method", max_length=30, choices=AuditMethod.choices, default=AuditMethod.SYSTEM
    )
    is_remote = models.BooleanField("Remote Audit", default=False)
    is_night_shift = models.BooleanField("Night Shift", default=False)
    report_issued_on = models.DateField("Report Issued", null=True, blank=True)

    class Meta:
        ordering = ["planned_on", "area", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(area="") & ~Q(auditor=""),
                name="audit_item_has_an_area_and_an_auditor",
            ),
            models.CheckConstraint(
                condition=Q(completed_on__isnull=True, next_due_on__isnull=True)
                | Q(completed_on__isnull=False, next_due_on__gte=F("completed_on")),
                name="audit_item_next_due_not_before_completed",
            ),
        ]

    def __str__(self) -> str:
        return self.area


class AuditEngagement(Record):
    """One planned or active ISO 19011 audit engagement (REQ-440)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    audit_item = models.ForeignKey(
        AuditItem, on_delete=models.PROTECT, null=True, blank=True, related_name="engagements"
    )
    universe_item = models.ForeignKey(
        AuditUniverseItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="engagements",
    )
    reference = models.CharField("Reference", max_length=40)
    title = models.CharField("Engagement", max_length=200)
    scope = models.TextField("Scope", blank=True)
    sampling_plan = models.TextField("Sampling Plan", blank=True)
    lead_auditor = models.CharField("Lead Auditor", max_length=200)
    planned_start = models.DateField("Planned Start")
    planned_end = models.DateField("Planned End")
    actual_start = models.DateField("Actual Start", null=True, blank=True)
    actual_end = models.DateField("Actual End", null=True, blank=True)
    status = models.CharField(
        "Status",
        max_length=20,
        choices=EngagementStatus.choices,
        default=EngagementStatus.PLANNED,
    )
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["-planned_start", "reference", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"],
                condition=Q(superseded_by__isnull=True),
                name="active_engagement_reference_unique_per_organisation",
            ),
            models.CheckConstraint(
                condition=~Q(reference="")
                & ~Q(title="")
                & ~Q(lead_auditor="")
                & Q(planned_end__gte=F("planned_start")),
                name="audit_engagement_valid_dates_and_fields",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class Workpaper(Record):
    """One audit workpaper documenting testing procedures and conclusions (REQ-440)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    engagement = models.ForeignKey(
        AuditEngagement, on_delete=models.PROTECT, related_name="workpapers"
    )
    reference = models.CharField("Reference", max_length=40)
    title = models.CharField("Workpaper", max_length=200)
    procedure = models.TextField("Test Procedure", blank=True)
    sample_tested = models.TextField("Sample Tested", blank=True)
    conclusion = models.TextField("Conclusion", blank=True)
    prepared_by = models.CharField("Prepared By", max_length=200)
    prepared_on = models.DateField("Prepared")
    reviewed_by = models.CharField("Reviewed By", max_length=200, blank=True)
    reviewed_on = models.DateField("Reviewed", null=True, blank=True)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["reference", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(reference="") & ~Q(title="") & ~Q(prepared_by=""),
                name="workpaper_has_reference_title_and_preparer",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class Finding(Record):
    """One internal compliance finding with RCA and verification (REQ-422 to REQ-424, REQ-441)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    audit_item = models.ForeignKey(
        AuditItem, on_delete=models.PROTECT, null=True, blank=True, related_name="findings"
    )
    engagement = models.ForeignKey(
        AuditEngagement, on_delete=models.PROTECT, null=True, blank=True, related_name="findings"
    )
    reference = models.CharField("Reference", max_length=40)
    title = models.CharField("Finding", max_length=200)
    regulation = models.CharField("Regulation", max_length=80, blank=True)
    finding_source = models.CharField(
        "Source Type",
        max_length=30,
        choices=FindingSourceType.choices,
        default=FindingSourceType.INTERNAL,
    )
    source = models.CharField("From", max_length=200, blank=True)
    level = models.CharField("Level", max_length=20, choices=FindingLevel.choices)
    raised_on = models.DateField("Raised")
    owner = models.CharField("Owner", max_length=200)
    due_on = models.DateField("Corrective Action Due")

    problem_statement = models.TextField("Problem Statement", blank=True)
    erc_initial = models.CharField("Initial Event Risk Classification", max_length=80, blank=True)
    erc_final = models.CharField("Final Event Risk Classification", max_length=80, blank=True)
    operational_gate = models.CharField(
        "Operational Gate",
        max_length=40,
        choices=OperationalGate.choices,
        default=OperationalGate.CONTINUE,
    )
    gate_rationale = models.TextField("Gate Rationale", blank=True)
    human_factors = models.TextField("Human Factors", blank=True)
    direct_cause = models.TextField("Direct Cause", blank=True)
    causal_factors = models.TextField("Causal Factors", blank=True)
    contributing_factors = models.TextField("Contributing Factors", blank=True)

    rca_method = models.CharField(
        "Root Cause Method", max_length=20, choices=RCAMethod.choices, blank=True
    )
    root_cause = models.TextField("Root Cause", blank=True)
    immediate_action = models.TextField("Immediate Action", blank=True)
    corrective_action_plan = models.TextField("Corrective Action Plan", blank=True)
    preventive_action_plan = models.TextField("Preventive Action Plan", blank=True)
    effectiveness_outcome = models.TextField("Effectiveness Verification", blank=True)
    am_notified_on = models.DateField("Accountable Manager Notified", null=True, blank=True)
    caa_notified_on = models.DateField("Civil Aviation Authority Notified", null=True, blank=True)
    plan_accepted_on = models.DateField("Plan Accepted", null=True, blank=True)
    action_submitted_on = models.DateField("Action Submitted", null=True, blank=True)
    verified_on = models.DateField("Verified", null=True, blank=True)
    verified_by = models.CharField("Verified By", max_length=200, blank=True)
    verification_notes = models.TextField("Verification Notes", blank=True)
    status = models.CharField(
        "Status", max_length=30, choices=FindingStatus.choices, default=FindingStatus.OPEN
    )
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["-raised_on", "reference", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"],
                name="finding_reference_unique_per_organisation",
            ),
            models.CheckConstraint(
                condition=~Q(reference="")
                & ~Q(title="")
                & ~Q(owner="")
                & Q(due_on__gte=F("raised_on")),
                name="finding_has_reference_title_owner_and_valid_due_date",
            ),
            models.CheckConstraint(
                condition=~Q(status=FindingStatus.CLOSED)
                | (Q(verified_on__isnull=False) & ~Q(verified_by="")),
                name="closed_finding_has_verification",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class EvidenceArtefact(Record):
    """Timestamped objective evidence linked to workpapers, controls, or findings (REQ-440)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    workpaper = models.ForeignKey(
        Workpaper, on_delete=models.PROTECT, null=True, blank=True, related_name="evidence"
    )
    control_assessment = models.ForeignKey(
        ControlAssessment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="evidence",
    )
    finding = models.ForeignKey(
        Finding, on_delete=models.PROTECT, null=True, blank=True, related_name="evidence"
    )
    reference = models.CharField("Reference", max_length=40)
    title = models.CharField("Evidence", max_length=200)
    artefact_type = models.CharField(
        "Artefact Type",
        max_length=30,
        choices=ArtefactType.choices,
        default=ArtefactType.DOCUMENT,
    )
    sha256_digest = models.CharField("SHA-256 Digest", max_length=64, blank=True)
    collected_by = models.CharField("Collected By", max_length=200)
    collected_on = models.DateField("Collected")
    notes = models.TextField("Notes", blank=True)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["-collected_on", "reference", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(reference="") & ~Q(title="") & ~Q(collected_by=""),
                name="evidence_artefact_has_reference_title_and_collector",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class CAPAItem(Record):
    """One Corrective or Preventive Action linked to a Finding or Hazard (REQ-441)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    finding = models.ForeignKey(
        Finding, on_delete=models.PROTECT, null=True, blank=True, related_name="capas"
    )
    hazard = models.ForeignKey(
        "hazards.Hazard", on_delete=models.PROTECT, null=True, blank=True, related_name="capas"
    )
    reference = models.CharField("Reference", max_length=40)
    action_type = models.CharField(
        "Action Type",
        max_length=20,
        choices=CAPAActionType.choices,
        default=CAPAActionType.CORRECTIVE,
    )
    description = models.TextField("Action Plan")
    owner = models.CharField("Owner", max_length=200)
    due_on = models.DateField("Due")
    status = models.CharField(
        "Status", max_length=30, choices=CAPAStatus.choices, default=CAPAStatus.OPEN
    )
    completed_on = models.DateField("Completed", null=True, blank=True)
    verified_by = models.CharField("Verified By", max_length=200, blank=True)
    verified_on = models.DateField("Verified", null=True, blank=True)
    verification_notes = models.TextField("Verification Notes", blank=True)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="supersedes"
    )

    class Meta:
        ordering = ["due_on", "reference", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "reference"],
                condition=Q(superseded_by__isnull=True),
                name="active_capa_reference_unique_per_organisation",
            ),
            models.CheckConstraint(
                condition=~Q(reference="") & ~Q(description="") & ~Q(owner=""),
                name="capa_has_reference_description_and_owner",
            ),
            models.CheckConstraint(
                condition=~Q(status=CAPAStatus.CLOSED)
                | (Q(verified_on__isnull=False) & ~Q(verified_by="")),
                name="closed_capa_has_verification",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} ({self.action_type})"


class AccountableManagerReview(Record):
    """Periodic Compliance Feedback Review with Accountable Manager (CAP 2375 3.8.3)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    review_date = models.DateField("Review Date")
    period_covered = models.CharField("Period Covered", max_length=80)
    cm_manager = models.CharField("Compliance Monitoring Manager", max_length=200)
    accountable_manager = models.CharField("Accountable Manager", max_length=200)
    summary = models.TextField("Summary of Actions")
    signed_off = models.BooleanField("Signed Off", default=False)

    class Meta:
        ordering = ["-review_date", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(period_covered="")
                & ~Q(cm_manager="")
                & ~Q(accountable_manager="")
                & ~Q(summary=""),
                name="am_review_has_required_fields",
            ),
        ]

    def __str__(self) -> str:
        return f"Accountable Manager Review {self.period_covered} ({self.review_date})"


class AuditReport(Record):
    """Formal Audit Report built from an AuditEngagement (CAP 2375 3.8.1 & 3.8.2, ISO 19011)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    engagement = models.OneToOneField(
        AuditEngagement, on_delete=models.PROTECT, related_name="audit_report"
    )

    # Section 1: Header, Scope & Participants
    audit_objectives = models.TextField("Audit Objectives", blank=True)
    audit_client = models.CharField(
        "Audit Client",
        max_length=200,
        blank=True,
        default="Internal Compliance Monitoring Programme",
    )
    operational_area = models.CharField("Operational Area", max_length=200, blank=True)
    functional_areas = models.CharField("Functional Areas", max_length=250, blank=True)
    audit_mode = models.CharField(
        "Audit Mode", max_length=20, choices=AuditType.choices, default=AuditType.PLANNED
    )
    night_shift = models.BooleanField("Night Shift Coverage", default=False)
    audit_method = models.CharField(
        "Audit Method", max_length=30, choices=AuditMethod.choices, default=AuditMethod.SYSTEM
    )
    is_remote = models.BooleanField("Remote Audit", default=False)
    remote_methodology_statement = models.TextField(
        "Remote Audit Methodology Statement", blank=True
    )
    audit_team = models.TextField("Audit Team", blank=True)
    report_writer = models.CharField("Report Writer", max_length=200, blank=True)
    auditees = models.TextField("Auditees", blank=True)
    report_issued_on = models.DateField("Report Issue Date", null=True, blank=True)

    # Section 2: Audit Criteria, Evidence & Checklists
    audit_criteria = models.TextField("Audit Criteria", blank=True)
    undocumented_practices_found = models.BooleanField(
        "Undocumented Practices Found", default=False
    )
    undocumented_practices_notes = models.TextField("Undocumented Practices Notes", blank=True)

    # Section 4: Conclusions, Limitations & Disclaimers
    conclusion_rating = models.CharField(
        "Audit Conclusion Rating",
        max_length=30,
        choices=ConclusionRating.choices,
        blank=True,
    )
    criteria_fulfilment = models.TextField("Criteria Fulfilment Statement", blank=True)
    scope_limitations = models.TextField("Scope Limitations", blank=True)
    diverging_opinions = models.TextField("Unresolved Diverging Opinions", blank=True)
    sampling_disclaimer = models.TextField(
        "Sampling Disclaimer",
        default=(
            "Audit conclusions are based on a sample of available objective evidence "
            "rather than 100 per cent inspection."
        ),
    )

    # Section 5: Issuance, Distribution & Retention
    distributed_to_owners_on = models.DateField(
        "Distributed to Finding Owners", null=True, blank=True
    )
    am_notified_on = models.DateField("Accountable Manager Notified", null=True, blank=True)
    caa_notified_on = models.DateField("Civil Aviation Authority Notified", null=True, blank=True)
    retention_until = models.DateField("Retain Until", null=True, blank=True)
    snapshot = models.JSONField("Issued Snapshot", default=dict, blank=True)

    class Meta:
        ordering = ["-report_issued_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(report_issued_on__isnull=True)
                | (
                    ~Q(audit_objectives="")
                    & ~Q(audit_client="")
                    & ~Q(operational_area="")
                    & ~Q(functional_areas="")
                    & ~Q(report_writer="")
                    & ~Q(auditees="")
                    & ~Q(audit_criteria="")
                    & ~Q(conclusion_rating="")
                    & ~Q(criteria_fulfilment="")
                ),
                name="issued_audit_report_has_required_fields",
            ),
            models.CheckConstraint(
                condition=Q(report_issued_on__isnull=True)
                | Q(is_remote=False)
                | ~Q(remote_methodology_statement=""),
                name="issued_remote_audit_report_has_methodology_statement",
            ),
        ]

    @property
    def is_issued(self) -> bool:
        """Return True once the Audit Report has been issued and locked."""
        return self.report_issued_on is not None

    def __str__(self) -> str:
        return f"Audit Report for {self.engagement.reference}"
