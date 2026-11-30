# ADR-0020: Phase 10, the Part-CAMO and Part-145 Procedures Beyond Part-CAO

Status: **Proposed 29 November 2026**, accepted by merging its pull requests. Numbered 0020 so that it does not take a number the phases built at the same time may use; it is renumbered at merge if another takes it first.

Date: 29 November 2026

## Context

`CONTRIBUTING.md` and REQ-176 ask that a change extending the system into a new function regulated by the Civil Aviation Authority be recorded before it is released, so that an organisation can tell the authority that the system its exposition describes has changed. `design-system/Procedures.md`, Not Yet in Airworthiness+, named seven Part-CAMO and Part-145 procedures beyond Part-CAO. Their reading is in Procedures.md, Part-CAMO and Part 145 Procedures.

## Decision

Each function below is added on the data layer of ADR-0002: a record table under row-level security with its parents held to the organisation, the hashed history, no delete, and no update by the application. The rules the service refuses are refused by the database as well. Each is offered only to an organisation holding the approval it belongs to on the day of the record, and the database writes that approval's reference into the record. The role matrix in `accounts/roles.py` and `design-system/Decisions.md` says who records each.

| Function | Approval | Regulation | Requirements | Exposition |
|---|---|---|---|---|
| Data Inaccuracy Reports: maintenance data found inaccurate, incomplete or ambiguous, its internal safety report, the notification to the author and the author's clarification | Part-145 | 145.A.45(c); AMC1 145.A.45(c); 145.A.202 | REQ-741 to REQ-744 | MOE 2.27 |
| External Working Teams | Part-145 | 145.A.47(d); GM1 145.A.47(d); GM2 145.A.205; CAP 2375 3.18 | REQ-746 | 3.18 |
| Concessions | Part-145 | CAP 2375 3.16; AMC1 145.A.70(a) | REQ-747 | 3.16 |
| Modification and Repair Designs | Part-CAMO | CAMO.A.315(b)(3); ML.A.304; CAP 2153 1.9 | REQ-748 | 1.9 |

Later pull requests of the phase add their functions to this table.

Not added, with the reason in Procedures.md: shift and task handover (already on `main`, REQ-329), reliability programmes (M.A.302(g), Part-M complex motor-powered aircraft only), customer interface (exposition text, with Customers and Contracts).

## Consequences

- An organisation that uses these modules describes them in its exposition as the way it carries out the chapter named.
- The system records what named people of the organisation did; it decides nothing for them.
- Nothing here sends anything to the Civil Aviation Authority or to the author of the data.
