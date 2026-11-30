# ADR-0018. Management System Records

Proposed for review on 30 November 2026. Applies to REQ-500 to REQ-517 and REQ-520 to REQ-533.

## Change of Regulated Function

The organisation can record its audit cycle, findings, corrective actions, hazard assessments, external occurrence notifications and confidential internal safety reports. An organisation adopting these functions can use this decision to describe the change in its exposition and identify the responsible postholders. The quality system of a Part-CAO and the management systems of Part-CAMO and Part-145 have different regulatory bases. The sources and terms for each approval are recorded in the Phase 5 Management System section of `design-system/Decisions.md`.

## Decisions

The audit record identifies the auditor and the person responsible for the area. A finding has one owner. Its response, actions and verification remain attributable to the people who performed them. An action can arise from an audit finding, a hazard or both. The organisation adopts the example risk matrix in CAP 795 for the Hazard Log. [CAA CAP 795, chapter 4](https://www.caa.co.uk/publication/download/15068)

External occurrence records keep a separate receipt for every recipient. The initial reporting clock starts at identification. Where Article 13(4) applies, the preliminary follow-up period starts when the reporter notified the organisation. If those times differ, the user records the notification time separately. The organisation submits reports using the authority's reporting channel and records the receipts here. [ML.A.202](https://regulatorylibrary.caa.co.uk/1321-2014/Content/Document%20Structure/05b%20ML/2%20Regs/03780_ML.A.202.htm) · [UK Regulation (EU) No 376/2014](https://www.legislation.gov.uk/eur/2014/376/data.html)

Internal reporting separates the confidential original from the public assessment. The application takes the reporter identity from the signed-in session. Database access policies limit the original and feedback to that reporter and a designated Safety Manager. Public assessments use words with names removed. The original values are omitted from the hashed record history used to construct exports. [UK Regulation (EU) No 376/2014, Article 16](https://www.caa.co.uk/media/tfwcibgu/law-376-2014-30-mar-2021.pdf) · [UK Part-145 management system](https://regulatorylibrary.caa.co.uk/1321-2014/Content/Document%20Structure/02%20145/2%20Regs/145.A.200%20Management%20system.htm)

## Verification

The requirement-to-test mapping is in `requirements/traceability.csv`. Independent computation of the risk matrix and occurrence clocks is recorded in `assurance/independent-verification/management-system-2026-11-30.md`. Separate signed-in browser journeys cover assessment, action completion, independent verification and reporter feedback.
