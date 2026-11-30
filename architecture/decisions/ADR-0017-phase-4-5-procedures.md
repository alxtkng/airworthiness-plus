# ADR-0017: Phase 4.5, Quarantine Decisions, Alternative Tooling and the Remaining Part-CAO Procedures

Status: **Proposed 29 November 2026**, accepted by merging its pull requests.

Date: 29 November 2026

## Context

`CONTRIBUTING.md` and REQ-176 ask that a change extending the system into a new function regulated by the Civil Aviation Authority be recorded before it is released, so that an organisation can tell the authority that the system its exposition describes has changed. Phase 4.5 adds such functions. `design-system/Procedures.md` listed six Part-CAO exposition chapters as Not Yet in Airworthiness+.

## Decision

Each function below is added on the data layer of ADR-0002: a record table under row-level security with its parents held to the organisation, the hashed history, no delete, and no update by the application. The rules the service refuses are refused by the database as well. The role matrix in `accounts/roles.py` and `design-system/Decisions.md` says who records each.

| Function | Regulation | Requirements | Exposition |
|---|---|---|---|
| Quarantine and Scrap: the decision on unserviceable and unsalvageable components, by the person named for it, and what was done | ML.A.504; M.A.504; 145.A.42(a), (c); CAO.A.030(b); AMC1 CAO.A.030(k), (m), (n) | REQ-460 to REQ-463 | C.3 |
| Alternative Tooling and Tooling Need Evaluations | CAO.A.050(a), (b); AMC1 CAO.A.050(a); CAO.A.105(b); 145.A.40(a); AMC 145.A.40(a) | REQ-464 to REQ-467 | C.3 |
| Permits to Fly: flight conditions approved under 21.A.710, the attestation of conformity, the permit (CAA Form 20b), its copy, revocation and return | CAO.A.095(d); CAO.A.090(a)(4); 21.A.701(a)(11), (16); 21.A.708; 21.A.710; 21.A.711(d) to (g); 21.A.723 | REQ-468 to REQ-474 | B.11, B.12 |
| Fabricated Parts: the kinds of part the exposition allows, each fabrication to approved data, and its inspection by another person | CAO.A.020(c); CAO.A.070(a); 145.A.42(b)(iii); AMC1 145.A.42(b)(iii) | REQ-475 to REQ-478 | C.8 |
| Minimum Equipment Lists: each aircraft's list by revision, its notice, its items, and the link of a deferral under ML.A.403(b)(2) to an item | NCO.GEN.155; AMC1 NCO.GEN.155; ML.A.301(b); ML.A.403(b)(2), (c); CAO.A.075(a) | REQ-479 to REQ-483 | D.2 |
| Maintenance Check Flights: the flight, what each scenario rests on (a certificate after incomplete or completed maintenance, or a permit to fly), its result and the release that follows | ML.A.301(f); GM1 ML.A.301(f); ML.A.801(f); 21.A.701(a)(16) | REQ-484 to REQ-488 | D.13 |
| Aircraft Technical Log: system versions, the complete-aircraft release identified in the signed log, and flight details alongside existing flight reports, maintenance and deferred defects | M.A.306; AMC M.A.306(a); CAO.A.075(b)(9) | REQ-489 to REQ-494 | E.4 |

Later pull requests of the phase add their functions to this table.

## Consequences

- An organisation that uses these modules describes them in its exposition as the way it carries out the chapter named.
- The system records decisions made by named people of the organisation; it makes none. Who decides is the exposition's; the system checks only that the person was named for it on the day.
- Nothing here sends anything to the Civil Aviation Authority. Where a rule gives a period for telling it, the page shows the day.
