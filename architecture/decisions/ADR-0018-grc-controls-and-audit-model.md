# ADR-0018 · GRC Controls, Risk Lifecycle, and Audit Data Model

REQ-436 to REQ-442 establish the data model for ISO 31000:2018 / IEC 31010:2019 risk management, COSO Internal Control (2013) & ERM (2017) controls, UK CAA / EU 1321/2014 regulatory cross-mapping, and the ISO 19011:2018 / IIA 2024 internal audit lifecycle.

## Context

`hazards.Hazard` previously modelled only `current_*` and `revised_*` risk scores with free-text mitigations. `compliance` previously modelled only `AuditItem` and `Finding` (`Level 1` and `Level 2`), with no reusable `Control`, no `RegulatoryClause` mapping, no `AuditUniverseItem` or `AuditEngagement`, no `Workpaper` or `EvidenceArtefact`, and no `CAPAItem` linking corrective and preventive actions across hazards and findings.

## Decision

1. **Organisation Risk Appetite and Tolerance (`organisations.Organisation`):**
   - Add `risk_appetite_max` (default `4`) and `risk_tolerance_max` (default `9`) on a 1–25 scale, with database check constraint `1 <= risk_appetite_max <= risk_tolerance_max <= 25`.
2. **Risk Lifecycle and Bowtie (`hazards.Hazard`):**
   - Add `scope_context`, `inherent_severity`, `inherent_likelihood`, `residual_severity`, `residual_likelihood` (keeping `current_*` and `revised_*` synchronised for backwards compatibility).
   - Add `treatment_strategy` (`Terminate`, `Treat`, `Transfer`, `Tolerate`) with formal `toleration_endorsed_by` and `toleration_endorsed_on` for tolerated risks above Risk Appetite.
   - Add Bowtie fields (`bowtie_causes`, `bowtie_top_event`, `bowtie_consequences`), many-to-many `controls` link to `compliance.Control`, and `superseded_by` self-foreign key.
3. **Regulatory Cross-Mapping and Controls (`compliance`):**
   - `RegulatoryClause`: organisation-scoped catalogue of clauses across `Part-CAO`, `Part-CAMO`, `Part-145`, `Part-ML`, and `ICAO Doc 9859` (with `clause_type` IR/AMC/GM, `parent_reference`, `source_amendment`, `text`, `superseded_by`).
   - `Control`: reusable control (`Preventive`, `Detective`, `Corrective`) with `design_effectiveness` and `operating_effectiveness` (`Effective`, `Partially Effective`, `Ineffective`, `Not Assessed`), many-to-many link to `RegulatoryClause`, and `superseded_by`.
   - `ControlAssessment`: append-only assessment history recording Design Effectiveness and Operating Effectiveness over time.
4. **Full Audit & CAPA Lifecycle (`compliance`):**
   - `AuditUniverseItem` → `AuditEngagement` → `Workpaper` → `EvidenceArtefact` (with SHA-256 integrity digest) → `Finding` (adding `Level.OBSERVATION`, `rca_method`, `preventive_action_plan`, `superseded_by`) → `CAPAItem` (linked to `Finding` and/or `Hazard`, `Corrective` or `Preventive`, independent verification and closure).
5. **Immutability and Data-Layer Protection:**
   - Every new model subclasses `history.models.Record`, includes an `organisation` foreign key, is protected in PostgreSQL by `history.sql.protect_record_table` with `history_same_organisation` triggers for all parent foreign keys, and is registered in `exports.registry`.
   - Records are never deleted; superseded records point to their replacement via `superseded_by`.

## Consequences

- Existing `hazards` and `compliance` views and tests remain backwards-compatible.
- `EU_1321_2014_Regulations.xlsx` (`Part 145`, 244 rows) can be imported directly into `RegulatoryClause` alongside `Part-CAO`, `Part-CAMO`, and `Part-ML` clauses.
- `assurance/hazard-log.md` records `H-053` (audit evidence or workpaper tampering).
