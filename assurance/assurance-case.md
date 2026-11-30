# Assurance Case

Method: Claims, Arguments, Evidence, as the National Cyber Security Centre uses in its Assurance Principles and Claims for the Software Security Code of Practice. A claim is a statement that must be true. An argument says why the evidence shows it. Evidence is something that can be opened and checked.

Scope: the private beta slice, the Part-CAO core loop for Part-ML aircraft (`prompts/private-beta.md`, Part 5).

Status of every item of evidence is one of: Planned (named, does not exist yet), Partial, Available. At the start of private beta all evidence is Planned. The readiness review (`assurance/readiness-review.md`) checks every row is Available.

References marked To Be Checked have not yet been confirmed against the UK text of Regulation (EU) No 1321/2014, CAA edition of September 2026.

## Top Claim

**C0. Airworthiness+ records and calculates continuing airworthiness data correctly, securely and acceptably to the CAA for a Part-CAO.**

Argument: the claim holds if each of the seven sub-claims holds. Correctness (C1, C7) covers what the system tells the user. Integrity, access and availability (C2, C3, C4) cover what the system keeps. Secure development (C5) covers how the system is built and changed. CAA acceptability (C6) covers whether the authority can accept it in place of hard copy records.

Context: hazards caused by the software are in `assurance/hazard-log.md`. Each sub-claim lists the hazards it answers.

## C1. Correctness of Calculations

**Claim: every due date, remaining time, validity date and period the system shows is the one the regulation and the maintenance programme give.**

Hazards answered: H-001, H-006, H-010, H-011.

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C1.1 Every calculation rule is a numbered requirement with a source reference | A rule that is written down and sourced can be checked against the regulation by someone other than its author | `requirements/requirements.md` | Partial |
| C1.2 Every calculation requirement has at least one test | A requirement with no test is a visible gap | `requirements/traceability.csv` | Available |
| C1.3 Golden cases from the sample fleet pass, each with an expected result worked by hand and cited to its rule | Fixed worked cases catch a wrong rule, not only a wrong implementation | Golden fixtures and test results in continuous integration (G-EJKL, G-CDEF, G-ABCD, G-BXYZ, G-FMNO, early review window, whichever comes first, tolerance, exact day counts, date boundaries) | Available |
| C1.4 Interval arithmetic holds for generated inputs, not only chosen ones | Property-based tests explore cases nobody thought to write | Property-based test results in continuous integration | Available |
| C1.5 Each calculation module is recomputed independently | A second party who has not seen the implementation recomputes the golden cases from the regulation and fixtures alone, mirroring an independent inspection | `assurance/independent-verification/` one report per module | Available |
| C1.7 The calculations of the canvas build are held to the same four checks | Each is a requirement with its source, has golden cases and property tests, and is recomputed independently before it is relied on | REQ-206, how long a former person's record is kept, and REQ-213, the earlier alert for review certificates: `tests/test_golden_personnel.py`; recomputed in `assurance/independent-verification/personnel-and-alerts.md` (24 November 2026). Phase 1 claims C1.9 to C1.12 and Phase 2 claim C1.13 are below | Available |
| C1.8 A summary page shows the figures of the pages it summarises | The Dashboard works nothing out: each row is read from the service that owns the figure, so it cannot disagree with the Fleet or the record's own page | `airworthiness_plus/dashboard/services.py`; `tests/test_dashboard.py`, every row worked by hand from the sample (REQ-215 to REQ-217) | Available |
| C1.13 Assessed maintenance duration follows the recorded Part-66 inputs | Standard duration is calculated independently of the organisation’s decision on competence and scope. Withdrawn evidence leaves the total | REQ-301, golden and property tests, and `assurance/independent-verification/phase-2-maintenance-experience-duration.md` | Available |
| C1.9 The limit of a deferred defect and the count of a repeat defect are right | One rule each, in `airworthiness_rules/defects.py`, with golden cases worked by hand from the sample, property tests and each test shown failing with the rule taken away. The limit is kept as given and shown with how it was worked out | `tests/test_golden_defects.py`, `tests/test_defects.py` (REQ-222, REQ-223, REQ-226); recomputed in `assurance/independent-verification/phase-1-recompute.md` (27 November 2026), no disagreement | Available |
| C1.10 The owner's last day to tell the Civil Aviation Authority that a contract ended is right | One rule, 14 days for the 2 weeks of Appendix I to Part-ML, with a golden case, a property test and the working shown on the contract's page | `tests/test_contracts.py` (REQ-243); recomputed in `assurance/independent-verification/phase-1-recompute.md` (27 November 2026), no disagreement | Available |
| C1.11 The time of a component since new or overhaul, and what remains of its life, are right | One rule each, in `airworthiness_rules/components.py`, reusing the limits of the maintenance programme, with golden cases worked by hand from the sample, property tests and each test shown failing with the rule changed. What remains is shown with how it was worked out | `tests/test_golden_components.py`, `tests/test_components.py` (REQ-231 to REQ-234); recomputed in `assurance/independent-verification/phase-1-recompute.md` (27 November 2026), no disagreement | Available |
| C1.12 The net mass change since the last weighing, and what is marked of it, are right | One rule each, in `airworthiness_rules/mass.py`, with golden cases worked by hand from the sample, property tests and each test shown failing with the rule changed. The net change is shown with how it was worked out, and nothing is marked for a reweigh until the organisation sets its threshold | `tests/test_golden_mass.py`, `tests/test_modifications.py` (REQ-255, REQ-256); recomputed in `assurance/independent-verification/phase-1-recompute.md` (27 November 2026), no disagreement | Available |
| C1.6 Dates are handled by one explicit rule | Regulatory periods are counted in UK local dates; leap years, month ends and British Summer Time changes are tested | `airworthiness_rules/dates.py`, the one place the clock is read; `tests/test_properties_dates.py` and the golden date cases (REQ-137). No separate decision record was written | Partial |

## C2. Integrity and Permanence of Records

**Claim: once entered, a record is never lost or silently changed, and its full history can always be shown.**

Hazards answered: H-003, H-007, H-008, H-012.

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C2.1 Every record has an append-only history: who, what, when, before and after | CAP 562 C-90 expects the full input history to be kept; a terminating action must not erase earlier repetitive inspection entries | `architecture/decisions/ADR-0002-data-layer.md`; `tests/test_data_layer.py`: update and delete of history refused for the application and for the owner | Available |
| C2.2 Nothing is deleted, only superseded | Same as C2.1 | `tests/test_data_layer.py`: the catalogue test on privileges and triggers for every table | Available |
| C2.3 Records are protected against unauthorised alteration | 145.A.45(e), adopted as a design requirement for Part-CAO | Access control tests; threat model, tampering threats; hash chain tests in `tests/test_data_layer.py` | Partial |
| C2.4 Certificate serials are allocated by the server, unique and never reused | CAP 562 C-90 expects control of serial numbers for certificates the system generates | Concurrency tests on serial allocation: `tests/test_reviews.py`. After a restore: `tests/test_restore.py`, `operations/restore-tests/2026-11-19.md` | Available |
| C2.5 Records are kept for the required periods | ML.A.305 and CAO.A.090; staff records CAO.A.045(e) | Nothing is ever removed: `tests/test_data_layer.py`. The periods are in `operations/data-protection/record-of-processing.md`. They are not reported by the system, and removal after them is an open question (REQ-133) | Partial |
| C2.6 A complete aircraft record can be exported at any time in an open format | The owner's records must be transferable; the export also proves nothing is held only in a proprietary form | Export tests comparing export against database content for every type of record, and failing the build for a type not exported: `tests/test_exports.py` | Available |
| C2.7 Migrated data is verified against its source | CAP 562 C-90: up to 100% checking of airworthiness directive and maintenance review data | The verification report: `tests/test_imports.py` (REQ-170, REQ-171). A report for each load of real records (Step 9) | Partial |

## C3. Access Control and Data Segregation

**Claim: each organisation sees and changes only its own data, and each person only what their role allows.**

Hazards answered: H-004, H-003.

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C3.1 Organisation scoping is enforced in the data layer, not only in the interface | AMC1 CAO.A.100(f) point (d)(2): each organisation has access to its own data only and data is entered only by its own personnel. Enforcement below the interface survives an interface mistake | `architecture/decisions/ADR-0002-data-layer.md`; `tests/test_data_layer.py` | Available |
| C3.2 Every endpoint refuses reads and writes of another organisation's records | Tested by trying, for every endpoint | The other-organisation test of every module, and `tests/test_security.py`, which goes over every address. The external test is C3.5 | Available |
| C3.6 What an organisation is shown follows the approvals it holds | Decisions.md, Canvas Build, decision 1: an item of the sidebar is for named approvals. The approvals held are records of the organisation, under the same rules as every other record. The sidebar is navigation only: the role matrix and row-level security still decide what a person may read or do | `tests/test_approvals.py`, `tests/test_navigation.py` (REQ-200 to REQ-202) | Available |
| C3.7 Two organisations on one system are shown to be apart | The sample now holds two organisations with different approvals. Each is signed in to and finds nothing of the other, on every page of the foundations | `tests/test_second_organisation.py` (REQ-218) | Available |
| C3.3 Write access is by role | CAP 562 C-90: only authorised persons may alter records | Role matrix in `design-system/Decisions.md`; `tests/test_roles.py`, `tests/test_sign_in.py` | Available |
| C3.4 Accounts resist takeover | Threat model, account takeover threats | `tests/test_sign_in.py`, `tests/test_totp.py`; `tests/test_users.py`, `tests/test_security.py`; `assurance/asvs.md` chapters V6 and V7, with what is not yet met listed there | Partial |
| C3.5 An external tester has tried to defeat the controls | C-90 expects the assessor to try to beat the system; independent testing before customer data | Scope written: `assurance/penetration-test-scope.md` (Issue 40). The report is to come; the tester and the cost are Alex's decisions | Planned |

## C4. Availability and Recovery

**Claim: the records survive the loss of the server, and the service is restored within a stated time.**

Hazards answered: H-009.

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C4.1 Backups are taken at least daily and held away from the server | 145.A.45(e): backup updated within 24 hours, adopted as a design requirement | `operations/backup-and-restore.md`, `operations/backup.sh`. Not yet running on the server; where backups are kept is not decided (Issue 27) | Partial |
| C4.2 A restore has been carried out and its result recorded | A backup that has never been restored is not evidence of recovery | `operations/restore-tests/2026-11-19.md`: passed, in the build environment. To be repeated on the server | Partial |
| C4.3 The recovery point objective and recovery time objective are stated with reasoning | The user must know how much data could be lost and for how long the service could be down | `operations/backup-and-restore.md`: 24 hours and the next working day, proposed for Alex King to confirm | Available |
| C4.4 Failures are noticed | A failed backup or outage raises an alert | `operations/monitoring.md`, `operations/check_backup_age.sh`, `/health/`. Written and tried by hand; no alert is set up, because nothing is deployed | Partial |
| C4.5 Incidents are handled by a written procedure | | `operations/incident-response.md`. Not yet walked through; one person, with no one named to act when he is away | Partial |

## C5. Secure Development

**Claim: the software is built, changed and released by a process that keeps vulnerabilities out and finds those that get in.**

Hazards answered: H-003, H-004 (as causes), and supply-chain threats in the threat model.

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C5.1 Development follows an established framework | NIST SP 800-218 Secure Software Development Framework, and the NCSC Software Security Code of Practice | `assurance/ncsc-self-assessment.md` | Partial |
| C5.2 Every change is reviewed and checked before merge | Protected `main`, pull requests only, continuous integration: tests, type checks, linting, dependency vulnerability scan, secret scanning | Branch protection rule on `main` (pull request required, checks must pass, administrators included); `.github/workflows/checks.yml` and its run history | Available |
| C5.3 The composition of the software is known | Pinned dependencies and a software bill of materials generated at each build | Lock file; software bill of materials artefact | Available |
| C5.4 Secrets are never in the repository | Secrets only in the server environment | Secret scanning results; `.gitignore` | Available |
| C5.5 Threats are identified and each is linked to a requirement and a test | STRIDE against the data flows | `architecture/threat-model.md` | Available |
| C5.6 The application meets a chosen and justified verification level | OWASP Application Security Verification Standard 5.0 | `assurance/asvs.md`: Level 2 chosen and assessed; 141 met, 89 not applicable, 17 to be verified at deployment, 6 not met or met in part | Partial |
| C5.7 Vulnerabilities can be reported and are handled | | `SECURITY.md`; `operations/vulnerability-management.md` | Available |

## C6. CAA Acceptability

**Claim: the system meets the conditions under which the CAA accepts computerised records, so a Part-CAO can put it in its exposition.**

Hazards answered: H-008, H-003, H-007.

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C6.1 Each CAP 562 C-90 condition is a requirement with a test or a documented procedure | C-90 is the published basis for accepting computer records and programmes: amendment history that cannot be deleted, write access by role, up to 100% check of directive and review data on migration, backup, serial control, 6-month parallel run with a bound problem log, written approval to keep records other than in logbooks | `requirements/requirements.md` C-90 section; `requirements/traceability.csv`. The requirements exist and are tested; the leaflet itself could not be read to confirm them (REQ-110, REQ-174, REQ-175) | Partial |
| C6.2 The system supports the parallel run and problem log | The 6-month parallel run happens in public beta; private beta must deliver the means: a problem log whose entries cannot be removed | Problem log and parallel run: `tests/test_acceptance.py`, `tests/test_golden_acceptance.py` (REQ-172, REQ-173) | Available |
| C6.3 The system records the customer's written CAA approval | Reference and date for each organisation | `tests/test_acceptance.py` (REQ-174) | Available |
| C6.4 The system can be described in an exposition | AMC1 CAO.A.025 Part B (records, B.9 in `design-system/Procedures.md`): functions, authorised persons, security, backup, training | `operations/system-description.md`. What the leaflet asks of it is To Be Checked; the training section is not written | Partial |
| C6.5 Contracted software conditions are met | AMC1 CAO.A.100(f) point (d)(2): own data only, data entered only by the organisation's personnel, data retrievable at any time | C3.1, C3.2, C2.6 | Available |
| C6.6 Forms and terms are the CAA's | CAA Form 15c, CAA Form 3-CAO, SRG1782 type ratings verbatim (`design-system/Decisions.md`) | Interface review against Decisions.md and Writing.md. The certificate page carries every entry of CAA Form 15c, Issue 2, inspected against Appendix IV to Part-ML on 18 November 2026: `tests/test_review_checklist.py`. Labels are checked for Title Case and for the Civil Aviation Authority's form names: `tests/test_interface.py` | Partial |

Limit of this claim: acceptance is the CAA's decision for each organisation. This case shows the conditions are met; it does not assert approval.

## C7. Maintenance Data Currency

**Claim: the system never presents maintenance data as current when it is not, and shows when currency was last checked.**

Hazards answered: H-005.

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C7.1 Each set of data held carries author, applicability, revision and the date its amendment status was last checked | M.A.401, ML.A.401, CAO.A.055; AMC M.A.401(c), AMC1 145.A.45(g) | Requirements and tests; golden case G-FMNO (Grob G 115 manual amendment to check by 20 November 2026): `tests/test_maintenance_data.py` | Available |
| C7.2 A superseded revision is marked superseded everywhere it appears and is never selectable as current | Supersession is an append-only event (C2.2). Issued work cards retain the revision used and the register shows the revision now current | Tests on revision supersession: `tests/test_maintenance_data.py` | Available |
| C7.3 An overdue amendment check is flagged | Currency rests on the check being done, with special attention to mandatory instructions and airworthiness limitations | Tests on amendment check due dates: `tests/test_maintenance_data.py` | Available |
| C7.4 Customer-provided data is held only while work is in progress or for the length of the contract, with its amendment status evidenced | CAO.A.055(a), CAO.A.080 | Requirements and tests; sample case G-BXYZ owner-provided instructions confirmed 2 June 2026: `tests/test_maintenance_data.py` | Available |
| C7.5 Data needed for a job is confirmed held and current before the work | AMC1 CAO.A.055. Issue of the work package checks each selected set of data and preserves the revision | `tests/test_work_packages.py` and the draft-to-release browser scenario | Available |

| C7.6 Work package release is supported by traceable maintenance and inspection evidence | The work package release uses the existing certificate authorisation checks. Required cards and general verification precede release. Work records, directive compliance and the certificate commit together (REQ-322) | `tests/test_work_packages.py` and browser scenario | Available |

## C8. Staffing Plan

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C8.1 A staffing shortfall can be identified and traced by approval and function | Required and available hours are compared. The Part-145 reporting threshold uses the exact ratio. The report retains its figures after cover changes the plan | `tests/test_golden_staffing.py` and the staffing browser journey | Available |
| C8.2 Weekly load and staffing expose the basis and the organisation's limits | Roster, absences, package hours and settings supply the workload. A rounded display does not control the warning. Date arithmetic uses elapsed time where needed | `tests/test_golden_roster.py` and the roster browser journey | Available |
| C8.3 Handovers retain acknowledgement evidence | The incoming person acknowledges via their sign-in. The database retains the original and who acknowledged it | Roster browser journey and record rules | Available |

## C9. Logistics controls

| Sub-claim | Argument | Evidence | Status |
|---|---|---|---|
| C9.1 A supplier decision and its basis can be traced to the relevant approval | A shared supplier identity has approval-specific, dated decisions. The latest decision for the approval is shown while earlier evidence remains accessible. This is one input to the separate checks on a received item (H-034) | REQ-340 to REQ-343, `tests/test_suppliers.py` and the supplier browser journey | Available |
| C9.2 Maintenance subcontractor evidence can be traced separately from supplier evaluation | Each entry carries the dated approval reference, controlled scope and evidence. New assessments and suspensions retain earlier evidence as history | REQ-348 and REQ-349, H-035, `tests/test_subcontractors.py` and the subcontractor browser journey | Available |
| C9.3 The first disposition of an incoming item follows the receiving procedure | Receipt, dated checks and dated disposition remain traceable. Pending, non-serviceable, suspect and expired cases cannot enter accepted stores (H-037). The disposition captures the inspector, applicable approval and class-specific evidence. A single Stores entry links back to the retained decision and receipt (H-038) | REQ-353 to REQ-357, `tests/test_receiving.py`, database tests and the Goods In browser journey | Available |
| C9.4 A tooling register label and physical restriction can be reproduced | Retained control revisions, calendar anchors, interim checks and separate physical events provide the evidence. The signed decision references a procedure and current delegation | REQ-360 to REQ-363, H-039 and H-040, tooling browser tests and independent verification | Available for the register |
| C9.5 Calibration acceptance, custody and affected-work triggers remain attributable and distinguishable | The signed decision checks scope, controlled component identity, traceability and ordered uncertainty for as-found conformity claims and as-left evidence. A PostgreSQL trigger retains the first adverse finding and episode hold. A separate reinstatement records the prospective decision | REQ-364 to REQ-369, H-041 and H-042, calibration tests and independent recomputation | Provider and calibration workflows available |
| C9.6 Tool use and organisation release follow retained work evidence | Serialised custody, pinned approval, versioned use evidence, specific inspections and signed general verification at release | REQ-370 to REQ-373, H-048 and H-049 | Verification in progress |
| C9.7 Affected work is traced and accounted for before case closure | Inclusive search, separate technical and closure delegations, linked corrective work and follow-up, append-only history and a prospective release guard | REQ-374 to REQ-376, H-050, ADR-0014 | Verification in progress |

## Maintaining This Case

- A pull request that adds evidence changes the Status here in the same pull request.
- A new hazard is added to the hazard log and to the sub-claim that answers it.
- The case is reviewed in full at the readiness review. Reviewed 19 November 2026: every sub-claim's evidence and status brought up to date. No sub-claim is Planned except C3.5, the external test.

### Management System audit findings and actions

REQ-520 to REQ-531 are exercised with the sample cycle, findings and actions in `tests/test_management_system.py`. The browser journey in `tests/e2e/test_management.py` performs the response and verification under separate sign-ins.

### Confidential safety reporting

REQ-506 to REQ-510 and REQ-517 have separate database and application evidence. The original submission is visible only to its reporter and the Safety Manager. The tests exercise the de-identified receipt across three sign-ins, the link into the hazard log, and the absence of original words in the export.

The occurrence clock tests reproduce the independent numerical reference in `assurance/independent-verification/management-system-2026-11-30.md` for all three sample occurrences. They also check exact-deadline inclusivity and a separate reporter notification timestamp.

The independent Management System numerical reference of 30 November 2026 reproduces the 25-cell risk matrix, the seven sample hazards, eight completed audits out of ten and nine distinct actions. The implementation and golden tests agree on those values. The occurrence clock comparison is recorded with the reporting board.
## Help and Alert Information

H-066 covers staff acting on an incorrect explanation of an alert. REQ-660 to REQ-667 tie Help to the sidebar, the role matrix, organisation settings and the rule modules. The Help tests vary settings across two organisations and change rule constants to check the displayed limits. They also check the source corrections and detect missing, duplicate or obsolete entries. Each implementation phase must reconcile its Help entries against the pages and limits it delivers.
