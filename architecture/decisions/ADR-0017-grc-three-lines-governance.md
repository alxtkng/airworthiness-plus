# ADR-0017 · Three Lines Governance for Risk and Internal Audit

REQ-433 to REQ-435 extend role-based access control to enforce the Three Lines governance model across risk management, compliance monitoring, and independent internal audit.

## Context

`Airworthiness+` previously had five roles (`Administrator`, `Continuing Airworthiness Manager`, `Airworthiness Review Staff`, `Planning and Records`, `Read Only`), where both `Administrator` and `Continuing Airworthiness Manager` held `MANAGE_COMPLIANCE_MONITORING` and `MANAGE_HAZARD_LOG`. That allowed a first-line manager to plan audits, raise findings, record corrective action plans, and verify/close their own findings.

International internal audit and aviation management standards require structural independence between operational risk ownership and independent assurance:

- **IIA Global Internal Audit Standards (2024, effective January 2025):** Objectivity and independence across the five domains (Purpose, Ethics & Professionalism, Governing, Managing, Performing).
- **ISO 19011:2018:** Auditor competence and independence from the activity audited.
- **UK CAA / EU 1321/2014:** `CAO.A.100(b)` and `AMC1 CAO.A.100(b)` (independent compliance monitoring audit of the system), `CAO.A.025(a)(4)` (organisation chart and reporting lines), `CAMO.A.200(a)(6)` (`To Be Checked`), and `145.A.200(a)(6)` (`To Be Checked`).

## Decision

1. **Add Three Lines roles to `accounts.roles.Role`:**
   - `Compliance Monitoring Manager` (2nd Line): oversees regulatory clause mapping, control catalogues, audit programmes, and compliance monitoring oversight.
   - `Safety Manager` (2nd Line): oversees the Hazard Log, risk appetite and tolerance monitoring, safety risk assessments, and Bowtie/FMEA reviews.
   - `Independent Auditor` (3rd Line): plans and executes audit engagements, records workpapers and objective evidence, raises findings, and independently verifies and closes CAPA items.
2. **Add fine-grained Three Lines actions to `accounts.roles.Action`:**
   - `MANAGE_CONTROLS_AND_CLAUSES` (2nd Line: `Compliance Monitoring Manager`, `Safety Manager`; plus `Administrator` for initial setup).
   - `EXECUTE_AUDIT_ENGAGEMENT` (3rd Line: `Independent Auditor`; plus `Compliance Monitoring Manager` for programme coordination).
   - `VERIFY_COMPLIANCE_FINDING` (3rd Line: `Independent Auditor`; plus `Compliance Monitoring Manager` where independent of the finding owner).
   - Existing `MANAGE_COMPLIANCE_MONITORING` and `MANAGE_HAZARD_LOG` remain backwards-compatible while also granting access to `Compliance Monitoring Manager` and `Safety Manager` respectively.
3. **Enforce separation of duties in services:**
   - A person who owns a hazard, control, or CAPA item cannot act as the independent second assessor, control effectiveness reviewer, or finding/CAPA verifier for that same record.
4. **Backwards-compatible versioned APIs:**
   - Any external or iPad/offline sync endpoints introduced for GRC and audit workflows are versioned under `/api/v1/` so field clients do not break on backend deploys.

## Consequences

- `design-system/Decisions.md` (`Roles and Permissions`) and `tests/test_roles.py` are updated in lockstep so the matrix and tests stay exact.
- `assurance/hazard-log.md` records `H-051` (self-verification of findings or CAPA) and `H-052` (unverified control effectiveness).
