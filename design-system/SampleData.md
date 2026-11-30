# Sample Data

Every page uses this data. Placeholders in square brackets stand for real values. Today in the mockup is 18 November 2026.

## Organisation

- [Your Organisation], Part-CAO, UK.CAO.[Number], CAA Form 3-CAO, all four privileges.
- Scope: Aeroplanes 2,730 Kilograms Maximum Take-Off Mass or Less; Sailplanes and Powered Sailplanes (management and review only); Piston Engines, Lycoming and Continental; C14 Landing Gear; C16 Propellers.
- Combined Airworthiness Exposition Revision 7, approved 30 October 2026; Revision 8 in draft.

## Second Organisation

Added on 24 November 2026 (Decisions.md, Canvas Build, decision 1), so that what is shown only to a Part-CAMO or a Part-145 can be shown. It starts small, and each phase adds what its boards need. Every value is made up for the sample and is to be confirmed by Alex King.

- [Second Organisation], Part-CAMO, UK.CAMO.[Number], and Part-145, UK.145.[Number]. Address [Second Organisation Address].
- Scope: Aeroplanes 2,730 Kilograms Maximum Take-Off Mass or Less. Its aircraft are Part-ML, as in the first organisation.
- People: [Second Accountable Manager] (Administrator); [Second Continuing Airworthiness Manager] (Continuing Airworthiness Manager), who reports to the Accountable Manager; [Second Maintenance Manager], no sign-in, who reports to the Accountable Manager; [Second Certifying Staff Name], Part-66 B1.2, no sign-in, who reports to the Maintenance Manager; [Second Read Only Name] (Read Only).
- Customers: [Operator Name], Operator; [Second Owner Name], Pilot-Owner.

| Aircraft Registration | Type Rating | Owned By | Airframe Hours |
|---|---|---|---|
| G-JNOP | Piper PA-28 Series (Lycoming) | Operator | 2,406.5 |
| G-KQRS | Cessna/Reims-Cessna 172/F172 Series (Lycoming) | Pilot-Owner | 5,120.0 |

No maintenance programme, directive, maintenance data or review certificate is recorded for it yet, and the Dashboard says so.

## Documentation

- Controlled documents: Combined Airworthiness Exposition Revision 7 (Revision 8 in draft); Safety Policy and Objectives Issue 3, 1 June 2026, [Accountable Manager]; Company Forms Issue 12, 30 October 2026 (Issue 13 in review, Receiving Inspection Record); Human Factors Training Syllabus Issue 2, 6 January 2026; Hangar Rules and Fire Precautions Issue 4, 12 March 2026, review due 12 December 2026.
- Required Reading, 12 staff: Exposition Revision 7 due 13 November 2026, 11 of 12, the Part-66 L2 [Name] outstanding (5 days overdue); N-2026-004 due 25 November 2026, 7 of 12; [Contract Engineer] new starter exposition reading before authorisation is issued.
- Maintenance data: manufacturers' maintenance manuals for every type in scope, checked 2 November 2026; Grob G 115 manual amendment to check by 20 November 2026 (G-FMNO); Piper PA-38 Series manual not held, needed for G-HKLM; Lycoming and Continental service information, airworthiness directives and CAP 747 checked 16 November 2026; data query SR-2026-015 (torque value on the work card differed from the manual), to assess; G-BXYZ owner-provided supplementary type certificate instructions, confirmed current in writing 2 June 2026.
- Notices: N-2026-004 Safety Notice, trim cable inspection from OR-2026-002, 18 November 2026; N-2026-003 Quality Notice, suspected unapproved parts from OR-2026-003, 8 November; N-2026-002 Quality Notice, engine oil batch rejected, 29 October; N-2026-001 Safety Notice, fuel drain checks, 3 March 2026 (Notices board). The Occurrence Reports board records OR-2026-001 on 3 June 2026. The related-document attribution remains unverified.
- Notices: N-2026-004 Safety Notice, trim cable inspection from OR-2026-002, 18 November 2026; N-2026-003 Quality Notice, suspected unapproved parts from OR-2026-003, 8 November; N-2026-002 Quality Notice, engine oil batch rejected, 29 October; N-2026-001 Safety Notice, fuel drain checks, 3 March 2026. The Notices board attributes the notice to OR-2026-001, identified on 3 June 2026. Both dates are retained. Source attribution is unverified.

## Fleet

| Aircraft Registration | Type Rating | Owned By | Status | Next Due | Remaining | Review Certificate Valid To | Airframe Hours |
|---|---|---|---|---|---|---|---|
| G-DGHI | Piper PA-28 Series (Lycoming) | Flying Club | Unserviceable, Stabilator Trim Cable | Rectify Defect | Grounded | 19 May 2027 | 9,874.3 |
| G-EJKL | Cessna/Reims-Cessna 152/F152 Series (Lycoming) | Pilot-Owner | Serviceable | Airworthiness Review | 18 Days | 6 December 2026 | 11,206.8 |
| G-ABCD | Piper PA-28 Series (Lycoming) | Pilot-Owner | Serviceable | 50-Hour Check and Left Landing Light Deferral | 12.4 Hours and 15 Days | 14 March 2027 | 6,412.6 |
| G-BXYZ | Cessna/Reims-Cessna 172/F172 Series (Lycoming) | Syndicate of 6 | Serviceable | Cabin Entry Step Deferral | 9 Days | 2 August 2027 | 3,318.0 |
| G-FMNO | Grob G115/120 Series (Lycoming) | Pilot-Owner | Serviceable | Annual Check | 78 Days | 27 April 2027 | 4,950.2 |
| G-CDEF | Robin DR 400 series (Lycoming) | Syndicate of 4 | Serviceable | Maintenance Programme Annual Review | 358 Days | 2 December 2027 | 7,731.5 |
| G-HKLM | Piper PA-38 Series (Lycoming) | Pilot-Owner | Transfer In | Records 14 of 18 Received | | | |

Corrected on 27 November 2026 from the Fleet board: what remains is a column of its own, Remaining, beside Next Due. With deferred defects included, four aircraft are Due in 30 Days on 18 November 2026: G-DGHI, Unserviceable; G-BXYZ, 9 days to its cabin entry step limit; G-ABCD, 15 days to both its check and its defect limit; G-EJKL, 18 days to its review certificate expiry. One is Unserviceable.

## Maintenance Programme Inputs

The Fleet table shows results. These are the inputs that produce them, added on 18 November 2026 so that the golden test cases can be worked by hand. The Fleet compares these results with fitted component limits, recorded annual programme reviews, deferred defect limits and review certificate expiry.

| Aircraft Registration | Task | Interval | Last Done | Airframe Hours When Done | Planning Utilisation |
|---|---|---|---|---|---|
| G-ABCD | 50-Hour Check | 50 hours | 2 October 2026 | 6,375.0 | 0.8 hours a day |
| G-BXYZ | 100-Hour or Annual Check | 100 hours or 12 months, whichever comes first | 30 July 2026 | 3,259.0 | 0.5 hours a day |
| G-FMNO | Annual Check | 100 hours or 12 months, whichever comes first | 4 February 2026 | 4,912.0 | 0.2 hours a day |

- G-ABCD: due at 6,425.0 hours; 6,425.0 less 6,412.6 is 12.4 hours.
- G-BXYZ: due at 3,359.0 hours (41.0 hours remaining) or on 30 July 2027 (254 days). At 0.5 hours a day 41.0 hours is 82 days, so hours come first.
- G-FMNO: due at 5,012.0 hours (61.8 hours remaining) or on 4 February 2027 (78 days). At 0.2 hours a day 61.8 hours is 309 days, so the calendar limit comes first.

Added on 18 November 2026 for the programme pages, to be confirmed by Alex King: G-ABCD and G-CDEF are taken to be on the design approval holder's instructions. G-CDEF's engine counts hours since its last overhaul, 0.0 on 12 March 2019, and reads 1,780.0; the overhaul is taken as every 2,000 hours, so 220.0 remain. The original Fleet board writes this as 220 Hours. G-CDEF's programme was last reviewed with its airworthiness review on 11 November 2026. The next annual programme review on 11 November 2027 is 358 days from the sample date, before the projected overhaul at 366 days and the airworthiness review certificate expiry at 379 days. The G-ABCD tyre was replaced at 6,390.0 airframe hours.

The basis of each aircraft's maintenance programme is not yet recorded here. The tolerance cases, added on 18 November 2026, take G-BXYZ and G-FMNO to be on the Minimum Inspection Programme (ML.A.302(d)(1): tolerance 1 month or 10 hours); to be confirmed by Alex King.

- G-BXYZ: the tolerance ends at 3,369.0 hours (51.0 hours remaining) or on 30 August 2027 (285 days). The review certificate is valid to 2 August 2027, so the calendar tolerance ends after it.
- G-FMNO: the tolerance ends at 5,022.0 hours (71.8 hours remaining) or on 4 March 2027 (106 days), before the review certificate's 27 April 2027.

Added on 27 November 2026 for the Maintenance Programmes list. The Maintenance Programmes board contradicts what is recorded above, and is not taken until Alex King says which is right:

- The board gives G-ABCD's programme as Owner Declared, Issue 3, based on the Minimum Inspection Programme and the manufacturer's instructions, with its annual review due 2 March 2027; G-BXYZ's as Organisation Approved, Issue 5, on the manufacturer's instructions, due 15 January 2027; G-CDEF's as Organisation Approved, Issue 2, due 8 April 2027. The record above has G-ABCD and G-CDEF on the design approval holder's instructions, G-BXYZ and G-FMNO on the Minimum Inspection Programme, and one annual review recorded: G-CDEF's, on 11 November 2026, so next by 11 November 2027.
- Who declared or approved a programme, and its issue, are not recorded yet.

Added on 27 November 2026 for departures and the annual review, from the Maintenance Programmes board, to be confirmed by Alex King:

- G-DGHI is given a programme, as the board has it: on the design approval holder's instructions, planning utilisation 0.8 hours a day (the board's Club Use, About 300 Hours a Year), last reviewed 4 March 2026, so next by 4 March 2027, 106 days from 18 November 2026. Until now the sample gave G-DGHI no programme.
- Its two departures, each recorded on 4 March 2026 with the owner copy sent that day: Engine Overhaul, Lycoming O-360, manufacturer 2,000 Hours or 12 Years, programme On Condition, Reviewed Every 100 Hours, compensating measures Oil Analysis Every 50 Hours, Compression and Borescope Every 100 Hours, justification Club Use, About 300 Hours a Year; and Vacuum Pump Replacement, manufacturer 500 Hours, programme On Condition, compensating measures Standby Vacuum Source Fitted, justification Pump Checked Every 50 Hours. The board gives no justification apart from its second line; that line is taken as it.
- G-FMNO's annual review is in progress, opened 9 November 2026 (made up), 4 of 6 complete, as the board has it: Maintenance Results This Year, 2 Defects, No Repeats; Last Airworthiness Review, 27 April 2026, Programme Adequate; Configuration, Type and Operation, No Change, Private Flying; Directives, Airworthiness Limitations and Data Sheet, Checked 16 November 2026. Open: Minimum Inspection Programme and Manufacturer's Revisions, Maintenance Manual Revision [Revision] to Check; Pilot-Owners, Awaiting Owner Confirmation.
- With 0.8 hours a day G-DGHI's engine review, 25.7 hours away, is placed at 32 days, so the Components page then reads in the board's order.

## Sources of Directives

Added on 27 November 2026 for the Airworthiness Directives board.

| Source | Covers | Last Checked | Next Check |
|---|---|---|---|
| Civil Aviation Authority | United Kingdom Directives, All Aircraft | 16 November 2026 | 30 November 2026 |
| CAP 747 Mandatory Requirements for Airworthiness, Issue [Issue] | Generic Requirements and Concessions | 16 November 2026 | Each Amendment |
| Federal Aviation Administration, State of Design, Biweekly [Reference] | Piper and Cessna Airframes, Lycoming Engines, Sensenich and McCauley Propellers | 16 November 2026 | 30 November 2026 |
| European Union Aviation Safety Agency, State of Design | Robin and Grob Airframes | 16 November 2026 | 30 November 2026 |

- Corrected on 27 November 2026: the board gives CAP 747 as last checked 2 November 2026. Documentation, above, has CAP 747 checked 16 November 2026, and the sample follows that.
- By hand for 18 November 2026: 30 November is 12 days away, inside the lead time of 30 days, so the three are Due Soon.

## Work in Progress

- WP-2026-046, G-DGHI, stabilator trim cable rectification, 5 of 7 tasks closed.
- WP-2026-047, G-ABCD, landing light replacement, issued for 19 November 2026.
- WP-2026-048, G-EJKL, annual check and headset socket, draft, 1 to 4 December 2026.
- G-ABCD right main tyre replaced by the pilot-owner on 22 October 2026; the certificate of release to service must be in the records by 21 November 2026 (30 days, ML.A.305).
- WP-2026-043, G-CDEF, 100-hour check and spinner replacement, released 4 November 2026 by Chris Moore. WP-2026-047 also includes the engine oil and filter change.
- Planning: Bay 1 and Bay 2; December certifying staff 34% short before contracted cover; [Contract Engineer] is a contracted B1.2; [Maintenance Manager] and [Compliance Monitoring Manager] as people. Organisation fatigue limits: 10-hour shift, 11 hours' rest, 48 hours a week.
- WP-2026-046, G-DGHI. Sam Patel installed the trim cable. The contracted engineer is planned for rigging. Staff records show [Contract Engineer] had no certification authorisation at the sample date. The L2 engineer is contracted and supervised by Sam Patel. Five cards have work performed, and three are signed while two of the five await the whole-system inspection. Chris Moore is planned for that inspection on 19 November at 11:00. The seven work cards total 16.0 hours. One shared inspection adds 1.0 hour.
- WP-2026-048, G-EJKL. Draft annual check and right headset socket, 1 to 4 December, Bay 1, 32.0 hours. Its written order and applicable current instructions are outstanding. This draft is the initial live Work Packages sample.
- The Part-145 staffing example has 290 December certifying hours needed and 192 employed hours before cover. Booked contracted cover is 88 hours, conditional on authorisation for its intended scope. The L2 maintenance support worker is contracted. The lowest November employed share on the illustrated maintenance shift is two of four on Wednesday 18 November.
- In the week of 16 November the illustrative maintenance roster has 122.5 onsite hours. The packages contribute 20.0 planned hours, including one hour of shared stabilator inspection. The organisation budgets 50.0 other hours.
- G-CDEF flies on a loan propeller fitted on WP-2026-043; its own propeller is at [Propeller Organisation] for overhaul, due back 25 November 2026.
- Stores: sealant shelf life ends 30 November 2026; G-FMNO owner-supplied alternator quarantined as a suspected unapproved part, reported to the Civil Aviation Authority 7 November 2026; first trim cable for G-DGHI returned 15 November (not eligible), eligible cable received 16 November; [Oil Supplier] engine oil batch rejected 28 October 2026 (no certificate of conformity), so the supplier is suspended.
- Stores roles: Chris Moore makes unserviceable decisions and is the named person for unsalvageable disposal; Chris Moore and Sam Patel do receiving inspections and hold quarantine store access.
- Open defects: G-DGHI trim cable (grounded since 14 November); G-ABCD left landing light (deferred to 3 December); G-BXYZ cabin entry step (deferred to 27 November); G-EJKL right headset socket (deferred to 12 December).
- Occurrence reports: OR-2026-003 G-FMNO suspected unapproved part (closed); OR-2026-002 G-DGHI trim cable (follow-up due); OR-2026-001 G-BXYZ fuel contamination (closed).

## Defects

Added on 27 November 2026 for the Defects and Repeat Defects boards (Phase 1 of the canvas build). The four open defects and the two closed ones are the boards'. The days marked Made Up, the chapters and the three earlier defects are made up for the sample and are to be confirmed by Alex King.

| Aircraft Registration | Defect | Found | System | Decision | Decided By | Limit | Closed |
|---|---|---|---|---|---|---|---|
| G-DGHI | Stabilator Trim Cable Frayed at Pulley, Trim Check | 14 November 2026 | Chapter 27, Flight Controls | Not Deferrable, 14 November 2026 | Chris Moore | Grounded | |
| G-ABCD | Left Landing Light Inoperative, Placarded, Daylight Only | 3 November 2026 | Chapter 33, Lights | Deferred, 3 November 2026 | Pilot-in-Command | 3 December 2026 | |
| G-BXYZ | Cabin Entry Step Loose, No Effect on Flight, Step Out of Use | 28 October 2026 | Chapter 53, Fuselage (Made Up) | Deferred, 28 October 2026 | Sam Patel | 27 November 2026 | |
| G-EJKL | Right Headset Socket Crackle, Left Socket Serviceable | 12 November 2026 | Chapter 23, Communications | Deferred, 12 November 2026 | Pilot-in-Command | 12 December 2026 | |
| G-ABCD | Right Main Tyre Worn to Limit | 22 October 2026 | Chapter 32, Landing Gear (Made Up) | Not Deferrable, 22 October 2026 | | | 22 October 2026, Tyre Replaced, Pilot-Owner Maintenance |
| G-CDEF | Propeller Spinner Crack | 2 November 2026 | Chapter 61, Propeller | Not Deferrable, 2 November 2026 | Chris Moore | | 4 November 2026, Spinner Replaced |
| G-ABCD | Landing Light Inoperative | 10 February 2026 (Made Up) | Chapter 33, Lights | Deferred, 10 February 2026 | Pilot-in-Command | 12 March 2026 | 12 February 2026, Lamp Replaced (Made Up) |
| G-DGHI | Landing Light Inoperative | 16 June 2026 (Made Up) | Chapter 33, Lights | Deferred, 16 June 2026 | Pilot-in-Command | 16 July 2026 | 19 June 2026, Lamp Replaced (Made Up) |
| G-DGHI | Stabilator Trim Cable Wear | 9 December 2025 (Made Up) | Chapter 27, Flight Controls | Deferred, 9 December 2025 | Chris Moore | 8 January 2026 | 16 December 2025, Cable Tension Adjusted (Made Up) |

- In these cases identification and decision share a date. Add the organisation's default 30 days to that date: 3 November to 3 December 2026 (15 days from 18 November), 28 October to 27 November 2026 (9 days), 12 November to 12 December 2026 (24 days).
- Repeat defects in the 12 months from 19 November 2025 to 18 November 2026: Piper PA-28 Series (Lycoming), Chapter 33, 3 (G-ABCD February and November, G-DGHI June), action Add Lamp Holder Check to 50-Hour Check; Chapter 27, 2 (G-DGHI December 2025 and November 2026), action Pulley Alignment, WP-2026-046; Cessna 152, Chapter 23, 1; Robin DR 400, Chapter 61, 1.
- Contradictions between boards, corrected here: the Repeat Defects board leaves out G-BXYZ's step and G-ABCD's tyre, which the Defects board shows; by the rule they are one each (Cessna 172, Chapter 53; Piper PA-28, Chapter 32) and the page shows them. The Defects board gives G-EJKL's socket, at 24 days, no amber dot while the Home board gives it one: with a lead time of 30 days it is Due Soon. The Repeat Defects board dates the spinner crack November; the Components board says 2 November 2026.
- The work package beside each defect on the board (WP-2026-046, WP-2026-047, Not Planned, With Airworthiness Review) is not recorded until work packages are built (Phase 3).

## Contracts

Added on 27 November 2026 for the Contracts board (Phase 1 of the canvas build).

| Aircraft Registration | Owner | Tasks Contracted | Signed | Status |
|---|---|---|---|---|
| G-BXYZ | [Syndicate Name G-BXYZ] | All Continuing Airworthiness Management Tasks | 15 January 2025 | Active |
| G-CDEF | [Syndicate Name G-CDEF] | All Continuing Airworthiness Management Tasks | 8 April 2024 | Active |
| G-DGHI | [Flying Club Name] | All Continuing Airworthiness Management Tasks | 4 March 2025 | Active |
| G-HKLM | [Owner Name G-HKLM] | All Continuing Airworthiness Management Tasks | 9 November 2026 | Records Transfer, 14 of 18 Received |
| G-ABCD | [Owner Name G-ABCD] | Maintenance Programme Review and Airworthiness Review | 2 March 2026 | Active |

| Aircraft Registration | Work Ordered | Ordered By | Agreed |
|---|---|---|---|
| G-ABCD | Landing Light Replacement | [Owner Name G-ABCD] | 12 November 2026 |
| G-DGHI | Stabilator Trim Cable Rectification | Continuing Airworthiness Manager | 14 November 2026 |
| G-FMNO | 50-Hour Check | [Owner Name G-FMNO] | 16 November 2026 |

- G-EJKL and G-FMNO have no contract: work orders only. The board writes [Owner Name] and [Syndicate Name] for several owners; the customers are those named apart on 24 November 2026.
- Appendix I to Part-ML has a contract state the type of operation and the owner's address. The board shows neither: the sample writes [Type of Operation] and [Owner Address G-BXYZ] and so on.
- The work package beside each work order on the board is not recorded until work packages are built (Phase 3).

## Release to Service

Added on 27 November 2026 for the Release to Service board (Phase 1 of the canvas build).

| Aircraft Registration | Maintenance | Issued By | Completed | In Records |
|---|---|---|---|---|
| G-CDEF | 100-Hour Check, WP-2026-043 | Chris Moore, Certifying Staff, UK.CAO.[Number] | 4 November 2026 | 5 November 2026 |
| G-CDEF | Propeller Spinner Replaced, WP-2026-043 | Chris Moore, Certifying Staff, UK.CAO.[Number] | 4 November 2026 | 5 November 2026 |
| G-ABCD | Right Main Tyre Replaced, Pilot-Owner Maintenance | [Owner Name G-ABCD], Pilot-Owner | 22 October 2026 | Due 21 November 2026 |

- The two pieces of work on G-CDEF are recorded at 7,715.0 airframe hours, made up: below the 7,720.0 of its review on 11 November 2026. Their certificate reference is written [Release Reference WP-2026-043].
- The organisation was told of the tyre on 23 October 2026, as the board has it. No certificate is recorded for it yet, so the board's Licence [Number] is not in the sample.
- By hand for 18 November 2026: 2 issued in the last 30 days (4 November is 14 days ago), 1 not yet in the records, 0 incomplete maintenance, 0 pilot-owner notices overdue.

## Components

Added on 27 November 2026 for the Components board (Phase 1 of the canvas build). The components are the board's. Every value marked Made Up, and every day and airframe figure of a fitting, is made up so that the hours since new or overhaul are the board's on 18 November 2026, and is to be confirmed by Alex King.

| Component | Fitted To | Position | Limit | Fitted | Airframe Hours When Fitted | Hours When Fitted | New or Last Overhauled |
|---|---|---|---|---|---|---|---|
| Propeller, Fixed Pitch, [Serial Number Propeller G-CDEF] | Off-Wing, From G-CDEF | Propeller | 2,000 Hours or 72 Months, Manufacturer Recommendation | 2 November 2020 (Made Up) | 6,319.5 | 16.5 (Made Up) | 2 November 2020 (Made Up) |
| Propeller, Fixed Pitch, on Loan, [Serial Number Loan Propeller] | G-CDEF | Propeller | No Limit Recorded | 4 November 2026 | 7,715.0 | 0.0 (Made Up) | |
| Engine, Lycoming O-360, [Serial Number Engine G-DGHI] | G-DGHI | Engine | On Condition, Reviewed Every 100 Hours, Last at 9,800.0 on 20 October 2026 (Made Up) | 4 June 2018 (Made Up) | 7,734.3 | 0.0 | 4 June 2018 (Made Up) |
| Emergency Locator Transmitter Battery | G-ABCD | Emergency Locator Transmitter | Battery Date, 28 February 2027 (Day Made Up) | 14 February 2022 (Day Made Up) | 5,890.0 (Made Up) | 0.0 | |
| Fire Extinguisher | G-BXYZ | Cabin (Made Up) | Label Inspection Date, 31 March 2027 (Day Made Up) | 1 April 2022 (Made Up) | 2,950.0 (Made Up) | 0.0 | |
| Engine, Lycoming O-360, [Serial Number Engine G-CDEF] | G-CDEF | Engine | 2,000 Hours, Manufacturer Recommendation | 12 March 2019 | 5,951.5 | 0.0 | 12 March 2019 |
| Vacuum Pump | G-ABCD | Engine | 500 Hours, Manufacturer Recommendation | 6 April 2026 (Made Up) | 6,230.6 | 0.0 | 6 April 2026 (Made Up) |

- By hand for 18 November 2026. G-CDEF engine: 7,731.5 less 5,951.5 is 1,780.0 hours; 220.0 remain; at 0.6 hours a day, 366 days. Vacuum pump: 6,412.6 less 6,230.6 is 182.0; 318.0 remain; at 0.8 hours a day, 397 days. G-DGHI engine: 9,874.3 less 7,734.3 is 2,140.0; review at 9,900.0, 25.7 hours remain. Battery: 102 days. Fire extinguisher: 133 days.
- G-CDEF's own propeller was removed at its 6-year limit on 2 November 2026 at 7,715.0 airframe hours, taken as the hours of WP-2026-043 two days later: 16.5 and 7,715.0 less 6,319.5 is the board's 1,412.0 hours since overhaul. It is at [Propeller Organisation], due back 25 November 2026, 7 days. The 16.5 hours it is taken to have had when fitted are made up so that the board's 6,319.5 and 1,412 both hold.
- The loan propeller's limit is not in the sample, so none is recorded.
- Counts with the full sample: 9 tracked, 1 off-wing, 1 on condition, 4 due in 6 months (the G-DGHI engine at 0.8 hours a day, the battery, the fire extinguisher and G-HKLM’s propeller with an unknown calendar limit). The board's 38 Tracked and its 3 Months and 4 Months are not taken: day counts are exact.
- The board writes the limits of the battery and the fire extinguisher as February 2027 and March 2027; the last day of each month is taken.

## Modifications and Repairs

Added on 27 November 2026 for the Modifications board (Phase 1 of the canvas build). The days marked Made Up, the days sent and the data of ML.A.304 are made up for the sample and are to be confirmed by Alex King.

| Aircraft Registration | Bulletin | Classification | Sent to the Owner | Owner Decision | Recorded |
|---|---|---|---|---|---|
| G-ABCD | Seat Rail and Stop Inspection | Recommended | 16 February 2026 (Made Up) | Accepted, Every 50-Hour Check | 2 March 2026 |
| G-ABCD | Engine Valve Guide Inspection | Recommended | 16 February 2026 (Made Up) | Accepted, Every 100-Hour Check | 2 March 2026 |
| G-BXYZ | Alternator Mounting Bracket Inspection | Recommended | 10 November 2026 | Awaiting Owner | Reminder 24 November 2026 |
| G-EJKL | Seat Belt Replacement | Optional | 20 May 2026 (Made Up) | Declined, Belts On Condition, Annual Check | 6 June 2026 |

| Aircraft Registration | Change or Repair | Approval Route | Data | Mass Effect | Embodied |
|---|---|---|---|---|---|
| G-BXYZ | Panel-Mounted Navigator | Standard Change | Requirements of Point 21.A.90B | +1.2 Kilograms | 12 October 2026 (Day Made Up) |
| G-FMNO | Light-Emitting Diode Landing Light | Minor Change | Approved by a Design Organisation (Made Up) | 0.3 Kilograms Lighter | 14 April 2026 (Day Made Up) |
| G-DGHI | Left Wingtip Repair, Hangar Damage | Manufacturer's Structural Repair Data | Approved by a Design Organisation (Made Up) | 0.0 Kilograms | 18 July 2025 (Day Made Up) |
| G-ABCD | Mode S Transponder with Position Output | Standard Change | Requirements of Point 21.A.90B | +0.4 Kilograms | 10 May 2022 (Day Made Up) |
| G-CDEF | Propeller Overhaul | Maintenance, Same Part Number | | 0.0 Kilograms | In Progress |

## Weight and Balance

Added on 27 November 2026 for the Weighing board. The board gives a year, or a month, for each weighing; the days are made up. Each schedule is taken as issued on the day of the weighing, but for G-FMNO's.

| Aircraft Registration | Last Weighed | Schedule | Changes Since Weighing | Net Change | Weight and Balance |
|---|---|---|---|---|---|
| G-BXYZ | 14 June 2019 | Issue 6, 14 June 2019 | Panel-Mounted Navigator | +1.2 Kilograms | Weight Schedule Update |
| G-DGHI | 9 March 2017 | Issue 9, 9 March 2017 | Left Wingtip Repair, Hangar Damage | 0.0 Kilograms | Current |
| G-ABCD | 20 May 2022 | Issue 4, 20 May 2022 | None | 0.0 Kilograms | Current |
| G-CDEF | 3 September 2021 | Issue 3, 3 September 2021 | None | 0.0 Kilograms | Current |
| G-EJKL | 22 July 2020 | Issue 2, 22 July 2020 | None | 0.0 Kilograms | Current |
| G-FMNO | 5 April 2018 | Issue 5, 20 April 2026 | Light-Emitting Diode Landing Light | 0.3 Kilograms Lighter | Current |

- Corrected on 27 November 2026. The Weighing board gives G-DGHI 3 Changes, All Scheduled, +4.1 Kilograms and Reweigh, Over [Threshold] Threshold. The Modifications board has one change for G-DGHI, the wingtip repair, with no mass effect. The sample follows the Modifications board: one change, 0.0 Kilograms, Current.
- No reweigh threshold is set in the sample. It has no source and no default, so the page marks nothing for a reweigh.
- G-ABCD was weighed after its transponder was fitted, so nothing has changed since, as the board has it. G-CDEF's propeller overhaul is in progress and is not counted; the board lists it with 0 Kilograms.
- G-FMNO's landing light is in Issue 5 of its schedule, dated after the light was fitted: the board says Landing Light, Scheduled.

## Transfer In and Set Up Configuration, G-HKLM

Added on 27 November 2026 for the Transfers and Set Up Configuration boards. Every date and figure marked Made Up is to be confirmed by Alex King.

- The transfer started on 9 November 2026 and is 4 of 10 complete: Type Within Scope of Approval, Complete, Piper PA-38 Series (Lycoming); Management Contract, Complete, Signed 9 November 2026, [Owner Name G-HKLM]; Import Checks, Not Applicable, United Kingdom Register; Records Handover Plan, Complete, [Previous Organisation], Sent 12 November 2026; Records Received and Checked, In Progress, Engine Logbook Volume 1 Requested 13 November 2026, 14 of 18; Continuing Airworthiness Records Review, In Progress, Lucy Grant; Records Entered, Maintenance Programme, Bridging Check and Exposition Scope of Work, Open.
- 12 tracked positions, 8 recorded. Engine: Engine, Lycoming O-235 (chapter 72); Left Magneto and Right Magneto (74); Carburettor (73). Propeller: Propeller, Fixed Pitch (61). Airframe: Vacuum Pump (37); Emergency Locator Transmitter, its Battery and Fire Extinguisher (25); Mode S Transponder (34); Very High Frequency Radio, 8.33 Kilohertz (23); Landing Light (33). Not recorded: Right Magneto, Vacuum Pump, Emergency Locator Transmitter Battery, Fire Extinguisher.
- The board's template has 41 positions, 29 of them required equipment. Only the 12 tracked are named on the canvas, so only they are in the sample, and which are required equipment is not recorded.
- Major items: the engine, Lycoming O-235-L2C, with no limit recorded; the propeller, 2,000 Hours or 72 Months, Manufacturer Recommendation, with no overhaul date, so its calendar limit cannot be worked out. Both are taken as fitted on 2 May 2019 at 2,150.0 airframe hours (Made Up). G-HKLM has no airframe hours entered.
- Changes embodied: Mode S Transponder, Standard Change, 8 June 2021 (Made Up), and 8.33 Kilohertz Radio, Standard Change, 3 September 2018 (Made Up), each with a mass effect of 0.0 Kilograms (Made Up). The light-emitting diode landing light is fitted with no change recorded, so the Landing Light position needs a recorded change.
- By hand: 6 items open, the 4 positions not recorded, the landing light, and the propeller. The baseline is not signed.

## Management System

- Hazards: 7 open (2026-0001 to 2026-0007); Lucy Grant owns 2026-0004 (from the G-CDEF review on 11 November) and 2026-0005.
- Safety reports: SR-2026-011 to SR-2026-015, 1 to assess.
- Internal audit cycle 1 December 2025 to 30 November 2026: 8 of 10 audits complete.
- Findings: F01 airworthiness directives (closed); F02 G-EJKL certificate of release to service entered after 30 days (closed); F03 contracted maintenance (open, due 23 December 2026); F04 maintenance programmes (awaiting verification, due 2 December 2026); F05 safety risk management (open). Each is due 3 months from when it was raised.
- Actions: 9 (7 from hazards, 3 from findings, F03 also closes hazard 2026-0006).
- Placeholders: [Contracted Maintenance Organisation], [Independent Auditor].

Added on 29 November 2026 for Phase 5 (Decisions.md, Phase 5 Management System), from the Occurrence Reports, Compliance Monitoring, Actions, Hazard Log and Safety Reports boards. Values the boards do not give are made up for the sample and are to be confirmed by Alex King.

- The organisation holds Part-CAO, so its compliance monitoring post is the Quality Manager (CAO.A.100(a)). The person written [Compliance Monitoring Manager] above is the sample's [Quality Manager], and the boards' Compliance Monitoring Manager is read as Quality Manager wherever they speak of this organisation. The Staff board's role and placeholder are corrected to Quality Manager and [Quality Manager]. [Independent Auditor] reports to the Quality Manager.
- A [Safety Manager]: Management, reports to the Accountable Manager, Employed, the person designated under Regulation (EU) No 376/2014 Article 6(1). The boards name the post and no person. The person is added with the Management System part of the sample, not with the people above, so that the Staff board's 14 stay as they are. The tests give the [Safety Manager] and the [Quality Manager] sign-ins with the roles Safety Manager and Compliance Monitoring.
- Occurrence reports, with the times the boards do not give: OR-2026-001 G-BXYZ fuel contamination found on the water drain check, identified 3 June 2026 at 09:40, sent to the Civil Aviation Authority and the owner on 4 June 2026 at 11:15, follow-up sent 1 July 2026, closed. OR-2026-003 G-FMNO suspected unapproved part, owner-supplied alternator, identified 6 November 2026 at 15:20, sent to the Civil Aviation Authority and the owner on 7 November 2026 at 10:05 (as Stores says), item quarantined, follow-up sent 18 November 2026, closed. OR-2026-002 G-DGHI stabilator trim cable frayed at the pulley, identified 14 November 2026 at 10:30, sent to the Civil Aviation Authority, the type certificate holder and the owner on 15 November 2026 at 09:00; follow-up due 14 December 2026 (30 days), Follow-Up Due.
- Safety reports, as the Safety Reports board gives them: SR-2026-011 torque wrench without its calibration label, Near Miss, received 9 September 2026, assessed 10 September, reporter told 11 September, closed; SR-2026-012 poor hangar lighting over the inspection bay, Concern, 29 September, assessed 1 October, told 6 October, closed; SR-2026-013 fuel sample cup left in the cabin, Near Miss, G-BXYZ, 14 October, assessed 15 October, told 16 October, closed; SR-2026-014 logbook hours did not match the technical log, Hazard, 2 November, assessed 4 November into hazard 2026-0007, told 4 November; SR-2026-015 torque value on the work card differed from the maintenance manual, Error, 17 November, to assess. SR-2026-011 and SR-2026-014 were reported by [Planning and Records Name], as the Report a Safety Issue board's Your Reports shows; the others by [Certifying Staff Name], Sam Patel and Chris Moore. The reporter is seen by the Safety Manager only.
- Hazards: the seven of the Hazard Log board, 2026-0001 to 2026-0007, with their risk now and after (severity, likelihood): 0007 (3, 4) to (3, 2); 0003 (4, 2) to (4, 1); 0005 (3, 3) to (3, 1); 0006 (2, 4) to (2, 2); 0002 (3, 2) to (3, 1); 0004 (2, 3) to (2, 1); 0001 (2, 2) to (2, 1). The board's owner Safety Manager is [Safety Manager] and Compliance Monitoring Manager is [Quality Manager]. Second assessments as the board gives them; 0007 and 0006 are not yet verified. 0002's second assessment is by [Accountable Manager].
- Audit cycle 1 December 2025 to 30 November 2026, the ten audits of the board; the auditor of each is [Quality Manager], except the audit of the Compliance Monitoring System, by [Independent Auditor], so that the Quality Manager does not audit their own area. The person responsible for each area is taken as the Continuing Airworthiness Manager for the airworthiness areas, the Maintenance Manager for contracted maintenance, the Safety Manager for safety risk management, the Accountable Manager for staff, training and authorisations, and the Quality Manager for the compliance monitoring system.
- Findings 2026-F01 to 2026-F05 as the board gives them, all Level 2, each due 3 months from when it was raised. F04's action was recorded done on 14 November 2026, so F04 is Awaiting Verification. F01 was verified 3 May 2026 and F02 28 July 2026, both by [Quality Manager].
- Actions: one for each open hazard's further mitigation (7) and one for each open finding's plan (3), the action of F03 being the action of hazard 2026-0006 as well: 9 actions. Each is owned and due as its hazard or finding.

## People

| Name | Role | Licence | Notes |
|---|---|---|---|
| [Accountable Manager] | Accountable Manager | | |
| Lucy Grant | Airworthiness Review Staff, Continuing Airworthiness | | Accepted 9 June 2023; last review 11 November 2026, G-CDEF |
| Chris Moore | Certifying Staff | Part-66 B1.2 | Current |
| Sam Patel | Certifying Staff | Part-66 B1.2 | Recurrent training due 6 December 2026 |
| [Name] | Airworthiness Review Staff | | Recency lapses 2 December 2026 |
| [Name] | Certifying Staff | Part-66 L2 | Lapsed, under 6 months in 2 years; ELA1 Aeroplanes, Wooden Structure |

| [Name] | Nominated Person, Continuing Airworthiness Manager | | |
| [Name] | Nominated Person, Maintenance Manager | | |
| [Name] | Support Staff, Planning and Records | | Joined 1 September 2026; initial Human Factors training due 1 March 2027, booked 14 January 2027; reassessment 18 January 2027 (corrected 29 November 2026, Recurrent Training below) |
| [Name] | Former Airworthiness Review Staff | | Left 30 June 2025 |

Reporting lines: the three managers report to the Accountable Manager. Continuing Airworthiness Manager: Lucy Grant and the review [Name]. Maintenance Manager: Chris Moore, Sam Patel, the L2 [Name], [Contract Engineer] (contracted B1.2, authorisation not yet issued, cover from December 2026), Ellie Ward and the planning and records [Name]. Compliance Monitoring Manager: [Independent Auditor] (contracted). The three managers are written as role placeholders: [Continuing Airworthiness Manager], [Maintenance Manager], [Compliance Monitoring Manager].

Employment: the Part-66 L2 [Name], [Contract Engineer] and [Independent Auditor] are Contracted; everyone else is Employed. Corrected 27 November 2026: this line said only the L2 [Name] was Contracted, against the reporting lines above and the Phase 2 corrections.

Added on 18 November 2026 for the review pages, to be confirmed by Alex King: Lucy Grant's review of G-BXYZ is taken as 2 August 2026, the day its certificate runs from, so that she is recent when she reviews G-CDEF on 11 November 2026. The other review staff member's last review is taken as 2 December 2025, from the lapse date of 2 December 2026. Each certificate in the Fleet table other than G-CDEF's is recorded as issued one year before its valid-to date, with a placeholder reference. G-CDEF's is the first certificate issued in the system: UK.CAO.[Number]-ARC-0001, at 7,720.0 airframe hours.

The tests of the review itself, added on 18 November 2026, take G-EJKL to be reviewed on 18 November 2026 by the other review staff member, who is taken not to be qualified under Part-66 and to be assisted at the survey. By hand: 18 days before 6 December 2026, so the new certificate is valid to 6 December 2027; copy to the Civil Aviation Authority by 28 November 2026; reference UK.CAO.[Number]-ARC-0002 at 11,206.8 airframe hours. This is a test case and not part of the sample; the manufacturer, designation, serial number and organisation address are placeholders.

Added on 19 November 2026 for the seed, to be confirmed by Alex King: the release for the directive inspection of G-ABCD on 20 July 2026 is taken to have gone into the records that day. The right main tyre of G-ABCD is taken to have been replaced by the pilot-owner on 22 October 2026 at 6,390.0 airframe hours, with its release not yet in the records.

Added on 19 November 2026, to be confirmed by Alex King: the certificates of G-DGHI, G-ABCD, G-BXYZ and G-FMNO from before these records are recorded as Lucy Grant's own, from the recency figures below. The sample does not say who issued the earlier certificates of G-EJKL (6 December 2025) and G-CDEF (2 December 2025); they stay recorded from the aircraft records.

Recency figures: experience in the last 2 years is Chris Moore 214 days, Sam Patel 176 days, L2 [Name] 61 days (last maintenance 14 August 2025). Lucy Grant has 5 reviews in 12 months (G-DGHI, G-ABCD, G-BXYZ, G-FMNO, G-CDEF). The lapsing review [Name] has 4 months of continuing airworthiness work; the G-EJKL review by 6 December 2026 keeps them current. Sam Patel’s last completed maintenance in the canvas example is fitting the stabilator trim cable on WP-2026-046. Chris Moore is scheduled to inspect it and has no completed work on that package. The test site seeds WP-2026-048 as its editable planning example. This line is the Recency board's and contradicts the Phase 3 sample above, where Sam Patel installed the trim cable on WP-2026-046 and Chris Moore is only planned for its inspection. WP-2026-046 is not seeded; the seed has only draft WP-2026-048. To be confirmed by Alex King, 27 November 2026.

| Ellie Ward | Mechanic, Trainee | Working toward Part-66 B1.2 | Joined 6 January 2025; on the job training for Cessna/Reims-Cessna 172/F172 Series (Lycoming) on G-BXYZ, 31 of 40 tasks; mentor Sam Patel, assessor Chris Moore |

Training: Sam Patel completed Human Factors on 6 December 2024 and renewal is due 6 December 2026, as shown on the Recurrent Training board. The seed uses [Training Certificate] as the evidence reference; the review [Name] has Human Factors overdue. Placeholders: [Part-147 Organisation], [Training Provider], [Previous Employer], [Base], [Job Card].

### Recurrent Training

Added on 29 November 2026 for the Recurrent Training board (Phase 7 of the canvas build). Each completion has the evidence reference [Training Certificate] and was delivered by [Training Provider]. Today is 18 November 2026; the calendar lead time is 30 days.

| Name | Human Factors | Electrical Wiring Interconnection System | Fuel Tank Safety | Continuation Training |
|---|---|---|---|---|
| Sam Patel | Last 6 December 2024, due 6 December 2026 | Last 22 May 2025, due 22 May 2027 | Phase 2 last 22 May 2025, due 22 May 2027 | Last 6 December 2024, due 6 December 2026 |
| [Review Name] | Last 30 October 2024, due 30 October 2026, overdue | Not Required for Role | Not Required for Role | Not Required for Role |
| Chris Moore | Last 14 August 2025, due 14 August 2027 | Last 14 August 2025, due 14 August 2027 | Phase 2 last 14 August 2025, due 14 August 2027 | Last 14 August 2025, due 14 August 2027 |
| Ellie Ward | Initial 14 February 2025, due 14 February 2027 | Initial 3 March 2025, due 3 March 2027 | Phase 1 3 March 2025, Phase 2 10 November 2025, due 10 November 2027 | Not Required for Role, not certifying staff |
| Lucy Grant | Last 9 June 2025, due 9 June 2027 | Not Required for Role | Not Required for Role | Not Required for Role |
| [Certifying Staff Name] | Last 2 May 2025, due 2 May 2027 | Last 2 May 2025, due 2 May 2027 | Not Required for Role, ELA1 Aeroplanes, Wooden Structure | Last 2 May 2025, due 2 May 2027 |
| [Planning and Records Name] | None yet; first due 1 March 2027, 6 months after joining on 1 September 2026 | Not Required for Role, Planning and Records | Not Required for Role, Planning and Records | Not Required for Role |

- Booked: 1 December 2026, Continuation Training and Human Factors, Sam Patel; 2 December 2026, Human Factors, [Review Name]; 14 January 2027, Human Factors, [Planning and Records Name]. Each with [Training Provider].
- Who each subject is required for, by default: Human Factors, everyone; Electrical Wiring Interconnection System and Fuel Tank Safety, Certifying Staff and Other Staff; Continuation Training, Certifying Staff. A person of another group shows Not Required for Role; a person of a required group shows it only where it is recorded, with the reason.
- The other people of the sample have no training recorded and show Not Recorded, or the date 6 months from joining where a day of joining is recorded.
- Corrected 29 November 2026, Chris Moore's Fuel Tank Safety: the board gave Phase 2 last 20 March 2025, due 20 March 2027, while his other training and the Authorisations board's recurrent training due date are 14 August 2027. Taken as 14 August 2025, due 14 August 2027, so that the Authorisations board holds.
- Corrected 29 November 2026, the planner's dates: the People table gave "initial safety training due 1 March 2027"; the Assessment board books the initial Human Factors course for 14 January 2027 and reassesses on 18 January 2027; the Competency Assessments board gives the support measure no date ("Until Reassessed"). Taken: Human Factors first due 1 March 2027 (AMC4 145.A.30(e), 6 months from joining), course booked 14 January 2027, reassessment 18 January 2027, after the course, and the support measure Working Under Supervision runs until that day. The Recurrent Training board does not list the planner; the system lists everyone.

Roles are written in full: Continuing Airworthiness Manager, Compliance Monitoring Manager, Safety Manager, Maintenance Manager.

Added on 24 November 2026 for the person records, from the Staff board:

| Name | Role | Staff Group | Reports To | Employment | Licence | Sign-In |
|---|---|---|---|---|---|---|
| [Accountable Manager] | Accountable Manager | Management | | Employed | | Administrator |
| [Continuing Airworthiness Manager] | Continuing Airworthiness Manager | Management | Accountable Manager | Employed | | None |
| [Maintenance Manager] | Maintenance Manager | Management | Accountable Manager | Employed | | None |
| [Quality Manager] | Quality Manager | Management | Accountable Manager | Employed | | None |
| Lucy Grant | Airworthiness Review Staff | Airworthiness Review Staff | Continuing Airworthiness Manager | Employed | | Airworthiness Review Staff, Continuing Airworthiness Manager |
| [Review Name] | Airworthiness Review Staff | Airworthiness Review Staff | Continuing Airworthiness Manager | Employed | | Airworthiness Review Staff |
| [Planning and Records Name] | Planning and Records | Other Staff | Maintenance Manager | Employed | | Planning and Records |
| Chris Moore | Certifying Staff | Certifying Staff | Maintenance Manager | Employed | Part-66 B1.2 | None |
| Sam Patel | Certifying Staff | Certifying Staff | Maintenance Manager | Employed | Part-66 B1.2 | None |
| [Certifying Staff Name] | Certifying Staff | Certifying Staff | Maintenance Manager | Contracted | Part-66 L2 | None |
| [Contract Engineer] | Certifying Staff | Certifying Staff | Maintenance Manager | Contracted | Part-66 B1.2 | None |
| Ellie Ward | Mechanic, Trainee | Other Staff | Maintenance Manager | Employed | Working Toward Part-66 B1.2 | None |
| [Independent Auditor] | Auditor | Other Staff | Quality Manager | Contracted | | None |
| [Read Only Name] | | Other Staff | | Employed | | Read Only |
| [Former Review Name] | Airworthiness Review Staff | Airworthiness Review Staff | | Employed | | None |

- The board writes Lucy Grant's sign-in as that of the Continuing Airworthiness Manager's staff; in the system she holds the roles Airworthiness Review Staff and Continuing Airworthiness Manager, as recorded on 18 November 2026. The [Continuing Airworthiness Manager] of the board is a person with no sign-in.
- [Read Only Name] is a sign-in of the sample for the Read Only role. It is not a person of the table above this one.
- [Planning and Records Name] joined 1 September 2026. Ellie Ward joined 6 January 2025. [Former Review Name] left 30 June 2025; the record is kept until 30 June 2027 (CAO.A.045(e), 2 years).
- [Contract Engineer] is written here as Contracted with a Part-66 B1.2 licence, as the Staff board gives. Phase 2 settled the authorisation: none at the sample date (Phase 3 sample, above). The Work Packages board's "Authorised 11 November 2026" is not taken.

## Commercial

- Customers, named apart on 24 November 2026 so that one can be told from another, with the day each became a customer taken as the first of the month the Customers board gives: [Flying Club Name] (Flying Club, G-DGHI, 1 March 2025); [Owner Name G-EJKL] (Pilot-Owner, 1 December 2025); [Owner Name G-ABCD] (Pilot-Owner, 1 March 2026); [Syndicate Name G-BXYZ] (Syndicate of 6, 1 January 2025); [Owner Name G-FMNO] (Pilot-Owner, 1 May 2024); [Syndicate Name G-CDEF] (Syndicate of 4, 1 April 2024); [Owner Name G-HKLM] (Pilot-Owner, 1 November 2026).
- Customers: 7, one per aircraft. Contracts for G-BXYZ, G-CDEF, G-DGHI, G-HKLM (continuing airworthiness management) and G-ABCD (maintenance programme review and airworthiness review); G-EJKL and G-FMNO have none, work orders only.
- Enquiries: E-2026-036 [Prospective Customer], Robin DR 400 annual, to answer by 19 November; E-2026-035 G-EJKL (quoted); E-2026-034 G-FMNO (accepted); closed E-2026-033 G-DGHI, E-2026-032 G-ABCD, E-2026-031 G-HKLM, E-2026-029 turbine engine overhaul (declined, outside scope).
- Quotes: Q-2026-023 G-EJKL £1,860.00 awaiting acceptance; Q-2026-022 G-FMNO £420.00; Q-2026-021 G-DGHI £980.00; Q-2026-020 G-ABCD £315.00; Q-2026-019 G-CDEF £2,140.00 (invoiced).
- Invoices: INV-2026-0141 G-CDEF £2,140.00 due 5 December; INV-2026-0140 G-BXYZ and INV-2026-0139 G-DGHI quarterly management fees £360.00 (paid); INV-2026-0137 G-FMNO £185.00, 14 days overdue.

## Suppliers

[Parts Distributor], [Engine Overhaul Organisation], [Propeller Organisation], [Calibration Laboratory], [Oil Supplier] (suspended). The Suppliers board shows the illustrative Part-CAO evaluations dated 18 November 2026. The propeller organisation has a next evaluation of 30 November 2026. The oil supplier retains the missing conformity evidence with its suspension and has no next evaluation date in the sample.


## Goods In

Five representative Receiving Inspection board entries are seeded. On 18 November the ELT battery has the supplier and release-document checks recorded and is Awaiting Inspection. The ineligible G-DGHI trim cable is returned on 15 November and its replacement is accepted into Stores on 16 November and creates a linked stock entry with its sample CAA Form 1 reference. The owner-supplied G-FMNO alternator is quarantined on 6 November and references a separate sample authority report dated 7 November. The oil without conformity evidence is inspected on 28 October and returned on 29 October. The delivery-line and receiving-inspector authorisation references are illustrative.

## Stores

Two Stores locations are seeded under the names Goods In recorded: [Serviceable Stores Bay], a serviceable location for components, standard parts and materials, and [Secure Quarantine Store], a secure quarantine location for components. Nothing is posted. The accepted trim cable RX-002 shows Awaiting Stock Posting until a person records a resolution and posts it, and the quarantined alternator RX-004 is a hold with details to verify. The storage conditions are illustrative.

## Tools and Equipment

The marked Part-CAO sample uses fictitious Hangar delegations for Lucy Grant. Grease Gun 0201 has the board's 3 August 2026 service evidence and six-month interval, giving 3 February 2027. Jack 0210 is segregated with a leaking seal and a 12-month service control. Its service completion is missing. Jack Point Adapter 0301 shows inspection before each use.

0142 keeps the board's September despatch and use conflict, uncertain suitability of 0143 for the G-ABCD recheck, and the missing evidence for the G-FMNO no-effect claim. The historical certificate and acceptance still need verification. The propeller balancing kit shows occasional access through [Propeller Organisation] and **Control basis to verify**, with its interval and date blank. The synthetic due-date, calibration and affected-work scenarios are test-only evidence.

Service Providers shows C07 despatched with an expected return of 28 November and a sourced prior label deadline of 20 November. No actual return is recorded. C06 records physical return and the missing-traceability rejection. Its certificate number, hardware identifiers, performing facility and electrical scope are illustrative demo values. C05's synthetic point results and technical decisions stay in test fixtures. The existing 0142 evidence notes preserve the unresolved source chronology and recheck questions.

For a fictitious custody journey, issue a before-use adapter to a named person on an issued test package with a pinned approval. Record an inspection, its single use and a return to quarantine. Attach signed clearance and reconciliation evidence to the test release. The earlier 0142 chronology and the balancing kit conditions remain sourced as recorded.

The marked sample also retains the reported 0142 work claims for G-FMNO (14 May), G-BXYZ (2 August) and G-ABCD (disputed 12 September), with their sources and gaps. These entries require review before technical disposition. A report of a recheck or re-torque needs its own signed evidence and any required logbook, release or notification links.

## Quarantine and Scrap

Added on 29 November 2026 for the Quarantine and Scrap board (Phase 4.5). Every day marked on the board is the board's; the identities are placeholders.

| Item | Class | Reason | Since | Decision | Decided By | Status |
|---|---|---|---|---|---|---|
| Alternator, owner supplied for G-FMNO (RX-004) | Unserviceable | No Information to Determine Status or Eligibility (ML.A.504(a)(3)): Suspected Unapproved Part, CAA Form 1 Does Not Match | 6 November 2026 | Store, Held for the Civil Aviation Authority, 7 November 2026 | Chris Moore | Held in Secure Area |
| Magneto, found in Bay A at the stock check | Unserviceable | No Information to Determine Status or Eligibility: No Release Document | 9 November 2026 | Maintain, To [Engine Overhaul Organisation] for Inspection and CAA Form 1, 10 November 2026 | Chris Moore | Awaiting Despatch |
| Stabilator Trim Cable, removed from G-DGHI, WP-2026-046 | Unsalvageable | Non-Repairable Defect or Malfunction: Frayed at Pulley | 15 November 2026 | Store, Retained for OR-2026-002 Follow-Up, 16 November 2026 | Chris Moore | Held in Secure Area |
| Propeller Spinner, removed from G-CDEF, WP-2026-043 | Unsalvageable | Non-Repairable Defect or Malfunction: Cracked | 2 November 2026 | Mutilate, 2 November 2026; Cut Into Several Pieces, 6 November 2026 | Chris Moore | Mutilated |
| Main Tyre, removed from G-ABCD, pilot-owner maintenance | Unsalvageable | Non-Repairable Defect or Malfunction: Worn Beyond Limit | 22 October 2026 | Mutilate, Owner Agreed, 23 October 2026; Bead and Sidewall Cut Through, 23 October 2026 | Chris Moore | Mutilated |

- Responsibilities, each from 1 January 2026 (made up), under Exposition C.3: Chris Moore for the decision on unserviceable components, for unsalvageable components and their final disposal, and for access to the quarantine store; Sam Patel for access to the quarantine store. Every item is in [Secure Quarantine Store].
- Corrected on 29 November 2026: the board has Sam Patel decide the spinner's mutilation. The board names Chris Moore as the person for unsalvageable disposal, as this file's Stores roles do, so the sample has Chris Moore decide it.
- Returned to Supplier is read from Goods In: the first trim cable assembly (15 November 2026) and the engine oil (29 October 2026). The board's Replaced and Credited are not recorded.

## Alternative Tooling and Tooling Need Evaluations

Added on 29 November 2026 for the Alternative Tooling and Tooling Need Evaluations boards (Phase 4.5).

- Assessments, each by Chris Moore under Part-CAO: 2026-A01 Brake Lining Riveting Tool 0302, Rejected at Validation, Named Tool Bought Instead; 2026-A02 Wheel Bearing Puller 0303, Released; 2026-A03 Magneto Timing Indicator 0304, In Progress, Validation, Technical Specification 2026-TS-03, bought from [Parts Distributor] on 3 November 2026.
- Corrected on 29 November 2026: the board's 2025-A01 is 2026-A01, and its acceptance and release days (June 2026, 10 November 2026) are 18 November 2026. The tool register's sample delegations start on 18 November 2026, so no tool can be registered, and so accepted, before that day. The three tools 0302, 0303 and 0304 are added to the register on that day. 2026-A02 was listed in the exposition on 18 November 2026, so the Civil Aviation Authority is told by 3 December 2026 (CAO.A.105(b), 15 days).
- Evaluation: Piper PA-28 Series (Lycoming), 10 November 2026, by Chris Moore. The six tasks whose tools the register's sample holds: Fastener Torque (0142, Held), Jacking with the adapter (0301, Held), Jacking with the jack (0210, segregated, so Held, Unserviceable), Main Wheel Bearing Removal (2026-A02, Alternative Tool), Magneto Timing (2026-A03, Not Yet Available), Propeller Dynamic Balance (Access Procedure, Loan From [Propeller Organisation]). By hand: 6 tasks, 3 held, 1 by access, 2 not yet available, Gap. The board's compression tester, cable tensiometer and tyre pressure gauge (0170, 0175, 0151) are not in the register's sample, and the board's other type ratings are not evaluated in the sample, so they show Not Evaluated.

## Permits to Fly

Added on 29 November 2026 (Phase 4.5, exposition B.11 and B.12). No board shows a permit to fly; this sample is ours, to be confirmed by Alex King.

- G-DGHI, grounded by its trim cable, is to be flown to [Maintenance Base]. Flight conditions [Form 18b Approval Reference G-DGHI], approved by the Civil Aviation Authority on 16 November 2026 (made up), valid to 30 November 2026, not related to the safety of the design: Stabilator Trim Cable Secured, Trim Fixed Neutral; Day, Visual Conditions, Flight Crew Only, Direct to [Maintenance Base]; Placard and Logbook Entry; substantiation [Substantiation Reference G-DGHI]. Purpose: flying to a location for maintenance, 21.A.701(a)(11).
- Lucy Grant attests conformity and issues UK.CAO.[Number]-PTF-0001 on 18 November 2026, valid to 30 November 2026. The copy goes to the Civil Aviation Authority by 21 November 2026 (21.A.711(f), 3 days) and is recorded as sent on 18 November 2026.

## Fabricated Parts

Added on 29 November 2026 (Phase 4.5, exposition C.8). No board shows fabrication; this sample is ours, from the example exposition's C.8, to be confirmed by Alex King.

- Listed in Combined Airworthiness Exposition Revision 7, C.8, on 30 October 2026 under Part-CAO: Bushes and Sleeves; Control Cables.
- [Bush Part Number] Stabilator Pulley Bush, 2 made by Sam Patel on 16 November 2026 to the Structural Repair Manual, Figure [Number], Revision [Revision] (Type Certificate Holder), [Bronze Specification], Batch [Batch Number], machining and dimensional inspection, marked [Bush Part Number] UK.CAO.[Number], record [Fabrication Record 2026-001]. Inspected by Chris Moore on 17 November 2026: conforms. Held for future work.

## Minimum Equipment Lists

Added on 29 November 2026 (Phase 4.5, exposition D.2). No board shows a minimum equipment list; this sample is ours, to be confirmed by Alex King.

- G-BXYZ, [MEL Reference G-BXYZ], Revision 2, based on [Master List Reference], Revision [Revision], effective 1 October 2026 after a master list change effective 1 September 2026, notified to the Civil Aviation Authority on 2 October 2026, within the 90 days to 30 November 2026.
- Items: 33-1 Landing Light, 2 installed, 1 required, Category C, 10 days, operational procedure Day Only; 23-2 Very High Frequency Radio, 2 installed, 1 required, Category C, 10 days, maintenance procedure Radio Isolated and Placarded.
- No defect of the sample is deferred under the list: G-BXYZ's cabin entry step was deferred by certifying staff.

## Maintenance Check Flights

Added on 29 November 2026 (Phase 4.5, exposition D.13). The sample has none: no board shows one. Tests use G-CDEF with a made-up certificate after incomplete maintenance, Elevator Trim Rigging, Flight Check Outstanding, 12 November 2026.
## Organisation Section

Added 29 November 2026 for the Organisation half of Phase 5 (Approval and Scope, Changes, Oversight), from the boards. To be confirmed by Alex King.

- Approval and Scope, first organisation: the board's five lines of the scope of work, each with no limitation and no day it came into scope recorded. Aircraft, Aeroplanes, 2,730 Kilograms Maximum Take-Off Mass or Less: Maintenance Yes, Management Yes, Review Yes. Aircraft, Sailplanes and Powered Sailplanes: No, Yes, Yes. Engines, Piston Engines, Lycoming and Continental: Yes, Not Applicable, Not Applicable. Components, C14 Landing Gear and C16 Propellers: Yes, Not Applicable, Not Applicable. The board's Engines and Components show a dash for management and review; the system writes Not Applicable.
- Approval and Scope, second organisation (made up): Part-CAMO, Aircraft, Aeroplanes, 2,730 Kilograms Maximum Take-Off Mass or Less, Management Yes, Review No. Part-145, Aircraft, A2 Aeroplanes of 5,700 Kilograms Maximum Take-Off Mass and Below, limitation Piper PA-28 Series (Lycoming); Cessna/Reims-Cessna 172/F172 Series (Lycoming); Base, Maintenance Yes, Review No. Neither approval holds the privileges that need specific approval: Part-CAMO 3 of 6 privileges held, Part-145 5 of 6.
- Changes, first organisation, as at 18 November 2026. The nominated person application was sent on 2 November. The Piper PA-38 scope change was made on 9 November and is due for submission on 24 November. Exposition Revision 7 was made on 30 October and submitted on 5 November. The submission reference is a sample placeholder.

### Oversight

The first organisation's authority audit on 14 March 2025 has two Level 2 findings, closed on 9 June 2025. The product audit of G-CDEF on 2 October 2025 has no findings. The next organisation audit is planned for March 2027. These dates and counts come from the Oversight board. The example finding text, report references, initial deadlines, plan and submission dates are synthetic. The product audit is entered as closed on the day of the audit for this sample. The example owner is another person in the sample organisation and the sample Administrator records verification.
### Competency Assessments

On 18 November 2026 the planner's initial assessment has two scores of 4, on Mandatory Requirements and Maintenance Programmes. Eight of nine applicable Continuing Airworthiness questions have been scored. Their total is 45 and their average is 5.6 to one decimal place. Working Under Supervision runs until 18 January 2027, after Human Factors training on 14 January. The L2 engineer has an assessment booked on 25 November and review staff on 2 December. The latter has two support measures, mentoring and Human Factors training. The earlier periodic records report averages of 6.8 for Ellie Ward, 7.4 for Lucy Grant, 7.9 for Sam Patel and 8.2 for Chris Moore. The source board supplies their summaries and does not provide the earlier item-level scores.
## Licence Training

Added on 29 November 2026 for Phase 7, the Part-66 licence route (REQ-700 to REQ-739), from the Basic Examinations, Experience Logbook, Type Training and On the Job Training boards. Values marked (Made Up) are not on any board and are for Alex King to confirm.

- **Ellie Ward**, Mechanic, Trainee, works toward Part-66 B1.2 with no previous relevant technical training, so 3 years of practical maintenance experience on operating aircraft are needed (66.A.30(a)1(i)). The skilled worker route is not offered by the Civil Aviation Authority at present (its Engineer Experience Requirements page, read 29 November 2026).
- **Licence categories held** (Made Up): Chris Moore B1.2 from 2 June 2014, Sam Patel B1.2 from 9 September 2019, [Certifying Staff Name] L2 from 3 May 2021. Each licence number is UK.66.[Number]. The modules each of them passed were used for the licence issued, so they have no time limit (Appendix II to Part-66, 1.12).
- **Basic examinations**, Ellie Ward, B1.2, examined by [Part-147 Organisation], UK.147.[Number], except Module 10 by the Civil Aviation Authority. Each certificate of recognition is [Reference]. Multi-choice marks as the board: 1 Mathematics 12 October 2023 88%; 2 Physics 7 December 2023 81%; 3 Electrical Fundamentals 15 March 2024 79%; 4 Electronic Fundamentals 20 May 2024 84%; 5 Digital Techniques and Electronic Instrument Systems 9 September 2024 77%; 6 Materials and Hardware 18 November 2024 82%; 7A Maintenance Practices 3 March 2025 86%; 8 Basic Aerodynamics 12 June 2025 90%; 9A Human Factors 8 September 2025 85%; 10 Aviation Legislation 1 December 2025 80%; 16 Piston Engine 14 May 2026 83%. Essay marks (Made Up): 7A 80%, 9A 78%, 10 82%, each at the same sitting. 11B Piston Aeroplane Aerodynamics, Structures and Systems failed 14 October 2026, multi-choice 71%, the first attempt of its set; the retake is booked for 25 November 2026 after retraining by the Part-147 organisation in the failed subjects. 17A Propeller is booked for 9 December 2026. 11 of 13 modules are passed.
- Corrected from the boards: Module 11B is Piston Aeroplane Aerodynamics, Structures and Systems, as Appendix I names it (the board left out Piston). The board's "At Most 3 in 12 Months" is corrected to three consecutive attempts, with a year between sets (Appendix II, 1.13).
- **Employment** (CAP 741 Section 1.3), Ellie Ward: [Previous Employer], 1 April 2024 to 31 December 2024 (the board gives the months; the days are Made Up), Mechanic, Light Aircraft Maintenance, on piston aeroplanes, confirmed by [Previous Employer Manager], Chief Engineer, on 31 December 2024 (Made Up); [Your Organisation] from 6 January 2025, the day she joined, Mechanic, Scheduled Checks and Defect Rectification, on piston aeroplanes, confirmed by [Maintenance Manager] on 3 November 2026 (Made Up). That is 9 and 22 complete months on 18 November 2026: 31 of 36. If she carries on, the 36 are met on 6 April 2027.
- The board's Recent Experience of 22 Months counted the current employer only. The light aircraft maintenance of the previous employer is taken as on piston aeroplanes too, so recent experience is 31 months, 12 of them in the last 12 (66.A.30(d), AMC 66.A.30(d)).
- **Maintenance experience** (CAP 741 Section 3.1), Ellie Ward, as the board, with the activity types of CAP 741 (Made Up where the board gave Perform): 17 November 2026, G-DGHI, Piper PA-28 Series (Lycoming), Chapter 27, Stabilator Trim Cable Replaced, WP-2026-046, Removal or Installation, supervised by Sam Patel, not yet countersigned; 4 November 2026, G-CDEF, Robin DR 400 series (Lycoming), Chapter 61, Propeller Spinner Replaced, WP-2026-043, Removal or Installation, Chris Moore; 2 November 2026, G-CDEF, Chapter 05, 100-Hour Check, WP-2026-043, Functional or Operational Test, Chris Moore (the board's 2 to 4 November is entered on its first day); 3 June 2026, G-BXYZ, Cessna/Reims-Cessna 172/F172 Series (Lycoming), Chapter 28, Fuel Contamination, Water Drain Check and Tank Flush, [Job Card], Service and Ground Handling, Sam Patel; 12 May 2026, G-BXYZ, Chapter 32, Main Wheel Brake Linings Replaced, Brakes Bled, [Job Card], Removal or Installation, Sam Patel; 21 April 2026, G-ABCD, Piper PA-28 Series (Lycoming), Chapter 85, Cylinder Compression Check, [Job Card], Functional or Operational Test, Chris Moore; 9 March 2026, G-EJKL, Cessna/Reims-Cessna 152/F152 Series (Lycoming), Chapter 74, Magneto Timing Check, [Job Card], Functional or Operational Test, Chris Moore. Each countersigned entry is countersigned on the day of the task (Made Up). The board's Line or Base and Duration columns are not in CAP 741 and are not kept.
- The trim cable entry agrees with the Phase 3 sample: Sam Patel installed the trim cable and signed for it; Ellie Ward did the work under his supervision.
- **Type training**: Ellie Ward, Cessna/Reims-Cessna 172/F172 Series (Lycoming), B1.2, Group 3, at [Part-147 Organisation]: theory 9 to 20 March 2026, attendance 100%, examination passed 20 March 2026 at 86%; practical 13 to 24 April 2026, assessed on 24 April 2026 by [Designated Assessor]; certificate of recognition [Reference] issued 24 April 2026. Apply by 9 March 2029. Chris Moore, Grob G115/120 Series (Lycoming), B1.2, Group 3, booked at [Part-147 Organisation]: theory 18 to 22 January 2027, practical 25 to 29 January 2027.
- **On the job training**: Sam Patel is designated as a mentor and Chris Moore as an assessor from 2 March 2026 (Made Up), under [Exposition Reference]. Ellie Ward's programme is On the Job Training Programme, Issue 1, for Cessna/Reims-Cessna 172/F172 Series (Lycoming), B1.2, 40 tasks, at [Your Organisation], [Base], mentor Sam Patel, assessor Chris Moore. 31 tasks are recorded, every one countersigned by Sam Patel on its day: the six of the board on G-BXYZ (7 April, 16 June, 10, 11, 12 and 13 November 2026, each [Job Card]) and 25 more on G-BXYZ from 30 March to 9 November 2026 (Made Up), the first on 30 March 2026. None is before the theory started on 9 March 2026. No mentor recommendation or final assessment is recorded yet.
## Commercial, Enquiries, Quotes and Invoices

Added on 29 November 2026 for the Commercial boards (Phase 8 of the canvas build). The board gives what is in the Commercial section above; the days it does not give are made up here.

| Reference | From | Aircraft Registration | Asked For | Received | Source | Replied | Outcome |
|---|---|---|---|---|---|---|---|
| E-2026-036 | [Prospective Customer] | [Registration] | Annual Check, Robin DR 400 series (Lycoming), Wooden Structure | 17 November 2026 | Marketplace | | Open, Reply by 19 November 2026 |
| E-2026-035 | [Owner Name G-EJKL] | G-EJKL | Annual Check and Right Headset Socket | 10 November 2026 | Existing Customer | 11 November 2026 | Open |
| E-2026-034 | [Owner Name G-FMNO] | G-FMNO | 50-Hour Check | 13 November 2026 | Existing Customer | 16 November 2026 | Open |
| E-2026-033 | [Flying Club Name] | G-DGHI | Stabilator Trim Cable Rectification | 14 November 2026 | Existing Customer | 14 November 2026 | Accepted |
| E-2026-032 | [Owner Name G-ABCD] | G-ABCD | Landing Light Replacement | 11 November 2026 | Existing Customer | 12 November 2026 | Accepted |
| E-2026-031 | [Owner Name G-HKLM] | G-HKLM | Continuing Airworthiness Management | 2 November 2026 | Referral | 3 November 2026 | Contract Signed 9 November 2026 |
| E-2026-029 | [Prospective Customer] | [Registration] | Engine Overhaul, Turbine | 27 October 2026 | Marketplace | 28 October 2026 | Declined 28 October 2026, Outside Scope of Approval |

- E-2026-030 is not in the sample: its number is unused.
- The commercial settings are the defaults: reply within 2 working days, quotes valid 30 days, payment terms 30 days, Value Added Tax at 20%, released work invoiced when the certificate is issued.

| Reference | Aircraft Registration | Enquiry | Work | Sent | Valid To | Accepted | Work Order | Lines |
|---|---|---|---|---|---|---|---|---|
| Q-2026-023 | G-EJKL | E-2026-035 | Annual Check and Right Headset Socket | 17 November 2026 | 17 December 2026 | | | £1,280.00, £120.00, £310.00, £150.00, as the board gives them |
| Q-2026-022 | G-FMNO | E-2026-034 | 50-Hour Check | 16 November 2026 | 16 December 2026 | 16 November 2026 | 50-Hour Check, 16 November 2026 | 50-Hour Check 4 Hours £320.00; Parts and Materials £100.00 |
| Q-2026-021 | G-DGHI | E-2026-033 | Stabilator Trim Cable Rectification | 14 November 2026 | 14 December 2026 | 14 November 2026 | Stabilator Trim Cable Rectification, 14 November 2026 | Rectification 9 Hours £720.00; Parts and Materials £260.00 |
| Q-2026-020 | G-ABCD | E-2026-032 | Landing Light Replacement, Engine Oil and Filter Change | 12 November 2026 | 12 December 2026 | 12 November 2026 | Landing Light Replacement, 12 November 2026 | Landing Light 1.5 Hours £120.00; Oil and Filter 1 Hour £80.00; Parts and Materials £115.00 |
| Q-2026-019 | G-CDEF | None | 100-Hour Check and Propeller Spinner | 20 October 2026 | 19 November 2026 | 21 October 2026 | Made by the acceptance, completed 4 November 2026 with the 100-hour check | 100-Hour Check 20 Hours £1,600.00; Spinner 2 Hours £160.00; Parts and Materials £380.00 |

- The lines other than Q-2026-023's, the days Q-2026-019 was sent and accepted, and its work order are made up to the board's totals.

### Phase 8 Sample Invoices

The Invoices board excludes tax from its figures. The sample uses its 20% rate and 30-day terms. INV-2026-0137 records G-FMNO's receiving inspection on 5 October for £185 net, £222 outstanding. INV-2026-0139 and 0140 record the 1 October £360 net quarterly fees for G-DGHI and G-BXYZ. Bank receipts of £432 settled them on 30 and 28 October. INV-2026-0141 records the accepted £2,140 net G-CDEF quote on 5 November, with its 4 November release and a gross balance of £2,568. On 18 November £2,790 is outstanding, including £222 overdue. Payment methods and the issue dates derived from the board’s due dates are ours.
## Second Organisation, Phase 10

Added on 29 November 2026 for the procedures only a Part-CAMO or a Part-145 holds (Procedures.md, Part-CAMO and Part 145 Procedures). Every value is made up and is to be confirmed by Alex King. The second organisation's maintenance data was none before; it now holds one manual.

- Maintenance data: Piper PA-28 Series Maintenance Manual, by [Type Certificate Holder], Instructions for Continued Airworthiness, for Piper PA-28 Series (Lycoming), [Revision Number] of 1 June 2026. No amendment check is recorded yet, and the Dashboard says so.
- Data inaccuracy report DI-2026-001: the Chapter 27 Stabilator Trim Cable Tension Table gives two tensions for the same temperature band (Ambiguous), found on 10 November 2026 by [Second Certifying Staff Name], internal safety report SR-2026-003; the task held at the rigging check until the author replies. Notified to the author on 11 November 2026 by [Second Continuing Airworthiness Manager], technical query to [Type Certificate Holder], [Query Reference]. Awaiting the Author.

The second organisation recorded an agreement on 12 November 2026 with [Second Inspection Team] for [Inspection Work Order] in [Second Hangar]. The external team releases under UK.145.[External Team]. [Second Maintenance Manager] recorded the configuration hazard, separate work areas and the briefing agreed for both teams.

The second organisation requested [Temporary Records Location] on 14 November 2026 for 18–30 November. [Second Maintenance Manager] recorded continued control of access and inventory during refurbishment. It awaits internal validation.

The second organisation recorded [Repair Design Package] Issue 1 for G-JNOP on 10 November 2026. [Second Continuing Airworthiness Manager] accepted it on 11 November, evidenced by [Design Acceptance Reference] Issue 1. The sample awaits submission.
