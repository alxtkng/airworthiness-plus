# Demo Guide

Date: 27 November 2026. Corrected 29 November 2026: the test site runs on Alex King's computer, not Render (ADR-0016). What can be shown on the test site, in what order, signed in as whom.

The test site holds sample data only. No real record is ever entered on it (`test-site.md`).

Today on the test site is the real day, not the sample's 18 November 2026. So day counts differ from `design-system/SampleData.md`, and some items will show as overdue.

## Before the Demo

Do this once, the day before.

1. Start Docker Desktop, then in Terminal, in the repository, `docker compose up --detach`. Open https://localhost:8443 (`test-site.md`, Making It). For someone who is not at this computer, make a demo link (`test-site.md`, A Demo Link) and send it shortly before the demo.
2. Sign in as the Administrator, `accountable.manager@your-organisation.example` (`test-site.md`, Signing In).
3. Open Users, under Organisation.
4. Give Lucy Grant a first password. The page shows it once. Write it down.
5. Do the same for `planning@your-organisation.example` and `reader@your-organisation.example`.
6. Sign out. Sign in as each of them once, set up the authenticator and choose a password.

For the second organisation, do the same with its Administrator, `accountable.manager@second-organisation.example`. Its first password is its own value in `.env`, `AIRWORTHINESS_TEST_SITE_SECOND_ADMINISTRATOR_PASSWORD`, never the first Administrator's. It works for 7 days from the day the second organisation was made.

## The Sample Users

| Organisation | Sign In As | Roles | Use For |
|---|---|---|---|
| [Your Organisation], Part-CAO | `accountable.manager@your-organisation.example` | Administrator | Users, Staff, Settings |
| | `lucy.grant@your-organisation.example` | Continuing Airworthiness Manager, Airworthiness Review Staff | Aircraft, programmes, directives, reviews, customers |
| | `planning@your-organisation.example` | Planning and Records | Hours, work done, maintenance data, customers |
| | `review@your-organisation.example` | Airworthiness Review Staff | Reviews only |
| | `reader@your-organisation.example` | Read Only | Showing that nothing can be changed |
| [Second Organisation], Part-CAMO and Part-145 | `accountable.manager@second-organisation.example` | Administrator | Users, Staff, Settings |
| | `manager@second-organisation.example` | Continuing Airworthiness Manager | Aircraft, customers |
| | `reader@second-organisation.example` | Read Only | Reading |

## Part 1. Foundations (Phase 0)

About 10 minutes. Sign in as Lucy Grant unless a step says otherwise.

### The Dashboard

1. Sign in. The Dashboard opens.
2. Find G-DGHI in Aircraft Restrictions. Read the recorded reason and open its supporting record.
3. Find the next deferred-defect limit in Due and Overdue when it is within the lead time. Open the defect.
4. In Needs Assessment, find an aircraft with no maintenance programme set up and open the programme.
5. Choose Full Register to see Continuing Airworthiness, Planning, People, Documentation and Organisation. Search the Continuing Airworthiness table for G-DGHI and open a row’s details.

Say: the Dashboard works nothing out. It reads the same figures as the pages.

### The Sidebar

1. Point to the groups: Continuing Airworthiness, People, Documentation, Organisation, Commercial.
2. Say: an item appears when its page is built, and only for an approval the organisation holds.

### Staff

1. Open Staff, under People.
2. Point to people with no sign-in, such as Chris Moore. Everyone has a record. Not everyone signs in.
3. Scroll to Former Staff. Open the row. It shows how Record Kept Until was worked out, with CAO.A.045(e).
4. Sign out. Sign in as the Administrator.
5. Open Staff, then Add a Person. Add someone and save.

### Customers

1. Sign in as Lucy Grant. Open Customers, under Commercial.
2. Point to the count of customers and aircraft at the top.
3. Open a customer. Its aircraft are listed.
4. Open Aircraft, then G-EJKL. Scroll to Owner of G-EJKL. Choose another customer and save.
5. Go back to Customers. The aircraft has moved.

### Settings

1. Sign in as the Administrator. Open Settings, at the foot of the sidebar.
2. Show Approvals Held. Record Part-145 with a made-up reference such as UK.145.[Number]. It is added.
3. Show Deferral Limits. Each line gives its point of ML.A.403.
4. Show Alert Lead Times. Change Hours from 10.0 to 15.0 and save.
5. Open the Dashboard. G-ABCD's 50-hour check may now show, if it has under 15.0 hours left.
6. Put Hours back to 10.0.

### Two Organisations

1. Sign out. Sign in as `manager@second-organisation.example`.
2. Show the Dashboard and Aircraft. Only its two aircraft are there: G-JNOP and G-KQRS.
3. Open Settings. It holds Part-CAMO and Part-145.

Say: each organisation sees only its own records. The database enforces it, not only the pages.

## Part 2. The Core Loop (Private Beta)

About 15 minutes. Sign in as Lucy Grant.

1. **Aircraft.** Open Aircraft. Point to what comes first: what needs attention.
2. **One aircraft.** Open G-ABCD. Show the tabs: Record, Maintenance Programme, Maintenance Forecast, Airworthiness Directives, Configuration, Maintenance Data, Airworthiness Review. Open Maintenance Forecast: everything that falls due on the aircraft, the soonest first, with the next 120 days above. Open Configuration: its components, changes and weighing; for G-HKLM, its positions under five filters.
3. **Maintenance Programme.** Open it. Open How It Was Calculated on a task. It shows the rule, the inputs and the source.
4. **Airworthiness Directives.** Open it. Show a directive that is Applicable, one Not Applicable and one still to assess.
5. **Airworthiness Reviews.** Open the Airworthiness Reviews tab of Aircraft. Show G-EJKL's certificate and the 90-day window.
6. **Maintenance Data.** Open Maintenance Data, under Documentation. Show the manual that is not held, at the top.
7. **Records.** Open Records, under Organisation. Show Records Export. Export one aircraft.
8. **Read Only.** Sign in as the reader. Try to open Add an Aircraft. It is refused.

## Part 3. Continuing Airworthiness, the Rest (Phase 1)

Sign in as Lucy Grant. The sample of this part is on the test site from its first start (REQ-294).

### The Fleet

1. Open Aircraft. Next Due and Remaining are two columns. Choose the heading Remaining to sort by it.
2. Choose Due in 30 Days: three aircraft. Choose Unserviceable: G-DGHI alone.
3. Type a registration in the search above the table.

### Transfers and Set Up Configuration

1. Open Aircraft, then the tab Transfers. G-HKLM's transfer started on 9 November 2026 and is 4 of 10 complete.
2. Read down its checklist. Beside Records Received and Checked the records say 14 of 18 Received. Try to record it as Complete: it is refused.
3. Choose Set Up Configuration. Read the six steps down the page: the aircraft, the product structure, the major items, the 12 tracked positions, the changes embodied, and the review.
4. Step 6 lists 6 open items, and there is no button to sign. Record the Right Magneto in step 4: 5 remain.
5. Go back to Transfers. Transfer Out and Record Export leads to the export of an aircraft's complete record.

Say: a baseline is not signed with items still open, and an aircraft does not move to the Fleet with an item of its checklist open. Both rules are ours.

### Maintenance Programmes

1. Open Maintenance Programmes. Every aircraft of the Fleet is listed with its programme and when its annual review is due.
2. G-EJKL says No Maintenance Programme Set Up. Open it: the programme is set up on the aircraft's own page.
3. Go back. G-DGHI has 2 departures. Open it: each says what the manufacturer recommends, what the programme says, the compensating measures and the justification, with the owner copy sent.
4. Go back. G-FMNO's detail says Open, 4 of 6 Complete. Open it and find Annual Review: the six points of AMC1 ML.A.302(c)(9), two still open.
5. Choose Complete the Review with today's date. It is refused, and names the two points. Tick them, save, and complete it: the programme is reviewed today.

Say: the annual review is not completed with a point still open. That rule is ours.

### Aircraft Configuration

1. Open Aircraft Configuration, under Continuing Airworthiness. It opens on Components and Life Limits: 9 tracked in the full sample, the nearest limit first.
2. G-CDEF's own propeller is Off-Wing, due back 25 November 2026. Open it: fitted in 2020, removed at its 6-year limit, and directive applicability to check before refit.
3. Go back. Open the detail of G-CDEF's engine, then How What Remains Was Calculated: 1,780.0 hours since overhaul, 220.0 left, ML.A.503.
4. G-DGHI's engine is On Condition: Review at 9,900.0.
5. Choose Add a Component. Type a name, choose Service Life Limit and 500 hours. Add it, then record its installation on G-ABCD at today's airframe hours.
6. Open the tab Airworthiness Directives. It says G-CDEF's propeller is away, with the applicability check before refit. Sources lists what the organisation checks for new directives, each with when it was last checked and next. Choose Record a Check beside one.
7. Open the Dashboard. The propeller due back is in Continuing Airworthiness.

8. Open the tab Modifications and Repairs. G-BXYZ's service bulletin is awaiting the owner, with its reminder. Below, each change or repair has its approval route and mass effect.
9. G-BXYZ's navigator says Weight Schedule Update. Follow it to Weight and Balance: +1.2 Kilograms since the weighing of 2019.
10. Point to No Reweigh Threshold Set. Sign in as the Administrator, open Settings, set the reweigh threshold to 1.0 Kilograms. G-BXYZ now says Reweigh.
11. As Lucy Grant, choose Record a Weight Schedule Issue: G-BXYZ, Issue 7, today. The navigator's records are Complete.

Say: the reweigh threshold is the organisation's own. No rule read gives one, so there is none until it is set.

Say: the hours of a component are those it had when fitted and what the airframe has flown since. No tolerance is given to a life limit.

### Defects

1. Open Defects, under Continuing Airworthiness. Four are open. G-DGHI comes first: Not Deferrable, Grounded.
2. Point to G-BXYZ: deferred by Sam Patel on 28 October 2026, limit 27 November 2026.
3. Open it. Open How the Limit Was Calculated. Look for the recorded start date, the organisation's 30 days and the ML.A.403 reference.
4. Open Deferral Limits. It is the Settings page, where the 30 days are set.
5. Go back. Choose Record a Defect. Choose G-FMNO, Deferred, Pilot-in-Command. Record it. Set the date first identified a day before the decision. Its limit is 30 days from identification.
6. Open the tab Repeat Defects. Landing light failures on the Piper PA-28: 3 in 12 months, a Repeat, with the action taken.
7. Open the Dashboard. The deferred defects are in Continuing Airworthiness, each with its limit and days remaining.
8. Open G-DGHI under Aircraft. Choose Record as Serviceable. It is refused: a defect that is Not Deferrable is open.

Say: the limit is the organisation's own number of days; the regulation gives none. The rule is ML.A.403.

### Release to Service

1. Open Release to Service. The counts are at the top: 3 issued in the last 30 days, 1 not yet in the records.
2. G-ABCD's tyre comes first: Due 21 November 2026. Open its detail, then How the Release Was Calculated: 30 days, ML.A.305(a).
3. G-CDEF's two certificates were issued by Chris Moore and entered the next day.
4. Choose Record the Certificate for the tyre. Choose Pilot-Owner, type a name and a licence number. Record it. It is now in the records, and gone from the Dashboard.
5. Point to Who May Release, with the point of ML.A.801 for each. The recording page also offers Retain Unverified Historical Evidence for a signed source dated during an earlier grounding period. That entry leaves any outstanding release deadline due.

Say: the system records a certificate that was issued. It does not issue one.

### Contracts

1. Open Contracts. Five contracts: four for every task, and G-ABCD's for the programme review and the airworthiness review. G-HKLM's says Records Transfer.
2. Open G-DGHI's contract. It shows what Appendix I to Part-ML has a contract contain, as it stood when signed.
3. Go back. Three work orders. G-FMNO's says No Contract, Work Order Only, in its detail.
4. Choose Record a Work Order. Choose G-BXYZ, type the work, Owner, a day. It appears under G-BXYZ's contract.

## Part 4. People (Phase 2)

### Staff and Authorisations

1. Open Staff and select Organisation Chart to see the current reporting lines and management personnel.
2. Open a staff record to see any recurrent training evidence. A freshly seeded sample shows Sam Patel’s Human Factors completion and 6 December 2026 renewal date.
3. Use the Administrator role to record a completed course from its reference. Return to Staff to see the latest completion for the subject.
4. Open Authorisations. Use the Recency tab to see review staff recency alongside the most recent attributed work for certifying staff. Open a maintenance authorisation to record assessed work or approved maintenance employment against its scope. The Recency tab shows the resulting duration. Withdraw a mistaken assessment with a reason to retain the evidence and remove it from the total.
5. From Authorisations, open an existing maintenance authorisation. Use a reason and an effective date when withdrawing its evidence. The original authorisation stays visible.
6. For an externally signed release or certifying-staff deferral, identify the named authorisation and confirm its scope. Enter the signed source reference for a legacy record whose authorisation evidence is unavailable. In the aircraft’s Work Done list, follow the release reference to its retained evidence after it leaves the recent-release board.

## Part 5. Planning (Phase 3)

### Work Packages

Sign in as Planning and Records and open **Planning → Work Packages → WP-2026-048**. The draft shows the annual check and right headset socket for G-EJKL and its 32.0 planned hours. Issue requires an agreed order and current maintenance data. Open a package to see the work cards, revision references and release checklist.

### Staffing Plan

Sign in as Planning and Records and open **Planning → Staffing and Capacity → Staffing Plan**. Each approval uses its own plan. In the Part-145 sample organisation the December report preserves 290 hours needed and 192 hours available, a 34% shortfall before cover. The current plan shows 88 hours of forecast contracted cover and a 3% shortfall.

### Staff Roster and Load and Capacity

Sign in as Planning and Records and open **Planning → Staffing and Capacity → Staff Roster**. A maintenance shift on 19 November from 08:00 to 19:00 with a 30-minute break records 10.5 working hours and flags the organisation's 10-hour limit. Record handover notes and sign in as the named recipient to see the acknowledgement action. **Load and Capacity** shows the roster hours and preparation demand, and links to unplanned work. **Settings → Planning** shows and, for the Administrator, edits the calculation inputs.

## Part 6. Logistics (Phase 4)

Sign in as the Continuing Airworthiness Manager and open **Logistics → Suppliers**. Find the propeller organisation and its 30 November 2026 evaluation date, and open the oil supplier to review its suspension evidence. Select **Evaluate a Supplier** to record a new sample supplier, then open that supplier and **Record an Evaluation** to append a decision. The register shows the latest decision and the supplier record retains both evaluations. Use a fictitious supplier on the test site.

On a fictitious supplier record, choose **Record Subcontractor Assessment**. Enter a specialised maintenance scope, the organisation's exposition reference, the qualification evidence and the controls. Part-145 also asks for a pre-audit reference when recording controls. Save and expand the history row to see the supporting evidence. A later suspension remains in this history alongside the earlier assessment.

### Goods In and Receiving Inspection

Open **Logistics → Goods In** as Planning and Records. Select the ELT battery to see two recorded checks and its pending disposition. Compare the two G-DGHI trim cable receipts. One was returned and the replacement was accepted. The oil receipt shows the inspection and return on consecutive dates. Open the owner-supplied alternator to see its failed check and quarantine evidence. On the accepted trim cable receipt, open **View Stores Entry**. Check the recorded location and release evidence, then follow the link back to the receipt. Open **Logistics → Stores → Stock** to find the same entry. Use **Receive an Item** with a fictitious delivery-line reference to try recording a receipt, checks and a disposition.

### Stores Posting and Locations

Open **Logistics → Stores → Stock** as Read Only. The accepted trim cable RX-002 shows **Awaiting Stock Posting** with zero available, and its entry lists the blocking reasons: unit, identity, location and shelf-life basis. The alternator RX-004 is a quarantine hold with details to verify, and RX-003 and RX-005 are returns with nothing credited. As the Continuing Airworthiness Manager, open **Stores Locations** to see the sample's serviceable bay and secure quarantine store, named as Goods In recorded them, or add another. On RX-002 choose **Resolve for Stock**. The form shows what Goods In recorded. Give a fictitious part and serial number, the bay and Not Applicable shelf life, then **Post to Stock**. The entry shows one intake and one available. Use **Move Stock**, **Record a Stock Count** and **Adjust From This Count** to see the count change nothing until the adjustment. Resolve and post RX-004 to the quarantine store to see blocked custody with zero available. The sample also posts engine oil RX-006, 24 L in the serviceable bay, and adds a **Hangar Oil Store**, so **Move Stock** can show 16 L and 8 L with 24 L in total. Bolts RX-007 show 50 on hand with a count of 46 waiting for **Adjust From This Count**. Each Stores action needs a current Stores appointment for the signed-in person: open **Stores Appointments** to see Lucy Grant's fictitious appointments, and record one before acting as another person.

## Tools and Equipment

Open **Logistics → Tools and Equipment** in the fictitious Part-CAO organisation. Open 0201 and compare the accepted service evidence, six-month interval and 3 February 2027 deadline. Open 0210 for its condition restriction and missing service completion, then 0301 for the before-use instruction. The loaned balancing kit has a lender and no established control basis. Open 0142 to see the unresolved source evidence.

As the Administrator, open **Tool Delegations** to review the sample procedure and action coverage. As Lucy Grant, register a fictitious asset at the Hangar, record its control basis, and use **Record Tool Event** to select the matching revision and add completion evidence. Try a restriction, completed repair and authorised return using the fictitious procedure and evidence references. The marked sample site adds missing examples on upgrade. Its existing tool records are preserved.

Open **Tools and Equipment → Service Providers**. Compare C07's expected return, the previously reported deadline and the blank physical return. C06 has a physical return with a missing-traceability rejection and a calibration hold. Its order links to the original certificate revision. Record any trial certificate or point results against a new fictitious order. The order keeps prospective reinstatement separate from the open affected-work case.

On 0142, inspect the three attributed canvas claims and their evidence gaps. The 1 September despatch and disputed 12 September use remain separate. In a fictitious calibration order with an adverse result, follow **Review Affected Work**. With **Assess Affected Work** delegated, record the inclusive window and cited sources, retain a missing-ledger gap, and record its technical disposition and required follow-up. Verify the follow-up against signed evidence. With the separate **Close or Reopen Affected Work** delegation, sign closure and reopen against a late source. Reinstatement on the order remains independent.

On a fictitious calibration order that requires measurement uncertainty, enter an as-found conformity claim without uncertainty. Attempt acceptance and check that the form asks for uncertainty and coverage. Retain the original source and submit the supported evidence as a corrected certificate version.



## What Cannot Be Shown Yet

Choosing the type from the SRG1782 list (REQ-021) and the remaining boards in Phases 4 to 9 of `prompts/canvas-build.md` remain outside this demo. These include further Stores and tooling controls, hazards, audits, training, documents, quotes, invoices and the Marketplace.

## AMOS workflow rehearsal

Open **Maintenance History** from an aircraft or **Work Packages** to search by
aircraft, chapter or section, date and status. Use the **Report Text** and
**Corrective Action** fields to locate the corresponding evidence. From
an aircraft record, open **Damage Register** to follow a drawing marker and its equivalent list entry to the physical reference, repair and follow-up inspection. In **Technical Log**, start with a flight and filter reports by ATA and the linked part. Review the original reporter and the separately recorded recorder and certifier.

In **Stores**, open **Practise Stock Lookup** and compare ZRH Main, ZRH and the network totals. The checkpoint follows the session. With the prepared fictitious lot, use the part-number or specification lookup, reserve against issued work, issue and return it to secure quarantine under the appropriate Stores appointments. The certifying person records any applicable alternate approval separately. In **Dispatch**, move an assignment across shifts, read the conflict reasons and acknowledge an incoming handover as the named recipient.

The structured work-card signing queue needs the synthetic trial setting enabled in an isolated local environment. Follow the mobile journey and review the archived version while independent inspection is outstanding. For the two-organisation stop, fallback and cutover exercises, follow the [parallel handover protocol](amos-parallel-handover.md). The locally tested outcomes and outstanding operational evidence are in the [case matrix](../assurance/amos-evidence-matrix.md).

For a fictitious custody and release journey, issue a test work package and select the governing maintenance approval. Register and issue an adapter with a before-use control. On the issue, record a satisfactory inspection and a signed use for the selected work card and revision. Record the actual return destination and condition. Complete the card, record the certifier’s separate clearance and panel findings, and record the tool-accountability evidence before release.

## Phase 4.5

### Permits to Fly (Phase 4.5, Exposition B.11 and B.12)

Open **Aircraft → Permits to Fly**. UK.CAO.[Number]-PTF-0001 is G-DGHI's ferry permit, issued by Lucy Grant on 18 November 2026 and valid to 30 November 2026, with its copy sent that day. Open its flight conditions to see what 21.A.708 asks for. As the Continuing Airworthiness Manager, **Record Flight Conditions** for a fictitious ferry flight; try a design organisation for conditions not related to the safety of the design. Sign in as Lucy Grant and **Attest Conformity**, then **Issue the Permit**: a permit valid beyond its conditions, or for more than 12 months, is refused. On the permit, the copy to the Civil Aviation Authority is due 3 days after issue. Use **Record What Followed** to record the copy, a revocation and that the authority was told.

### Quarantine and Scrap, Alternative Tooling and Tooling Needs (Phase 4.5)

Open **Logistics → Stores → Quarantine and Scrap** as Read Only. The alternator is Held in Secure Area for the Civil Aviation Authority, the magneto is Awaiting Despatch, and the G-DGHI trim cable is held for the occurrence follow-up. The spinner and tyre are Mutilated, with what was done in the row's detail. Returned to Supplier lists what Goods In returned. Responsibilities names Chris Moore for the decision on unserviceable components and for unsalvageable disposal, and Chris Moore and Sam Patel for access. As Planning and Records, choose **Quarantine an Item**, record a fictitious item with a certified life limit reached, and see it is Unsalvageable. On it, try **Record a Decision** with Sam Patel and read the refusal; Chris Moore may decide. Try Maintain without an extended life limit or approved repair. As the Continuing Airworthiness Manager, **Name a Responsibility** or end one.

Open **Tools and Equipment → Alternative Tooling**. 2026-A01 was Rejected at Validation, 2026-A02 Released with the Civil Aviation Authority told by 3 December 2026, and 2026-A03 is In Progress, Validation. **Start an Assessment** and record its steps in order: acceptance asks for the tool in the register, and release is refused until every step is satisfactory. Open **Tooling Need Evaluations**: Piper PA-28 Series (Lycoming) shows a Gap for the segregated jack and the magneto indicator not yet validated; every other type rating of the fleet is Not Evaluated. Add a task with the Access Procedure and see it refused unless the tool is used only occasionally.

### Fabricated Parts (Phase 4.5, Exposition C.8)

Open **Logistics → Stores → Fabricated Parts**. The exposition allows bushes and sleeves and control cables. The stabilator pulley bush was made by Sam Patel on 16 November 2026 and inspected by Chris Moore the next day: Fit for Use Within the Organisation, not released on a CAA Form 1. As Planning and Records, **Record a Fabricated Part** with a fictitious part, then try **Inspect the Part** as the person who made it, and read the refusal.

### Minimum Equipment Lists (Phase 4.5, Exposition D.2)

Open **Defects → Minimum Equipment Lists**. G-BXYZ's [MEL Reference G-BXYZ], Revision 2, followed a master list change of 1 September 2026 and was notified on 2 October 2026. Open it for the landing light and radio items. As the Continuing Airworthiness Manager, **Record a Minimum Equipment List** for a fictitious revision after a master list change and see the 90-day notice due. On **Defects → Record a Defect**, defer a fictitious landing light defect by the Pilot-in-Command using the list, then return to the list and **Link a Deferral**: a limit beyond the item's 10 days is refused.

### Maintenance Check Flights (Phase 4.5, Exposition D.13)

Open **Aircraft → Maintenance Check Flights** as Planning and Records. **Plan a Maintenance Check Flight** for G-CDEF, chosen after the spinner replacement, on the WP-2026-043 certificate. Try the scenario the data requires before completion on the same certificate and read the refusal: it needs a certificate after incomplete maintenance. Try a diagnosis in flight on G-DGHI with its ferry permit: refused, because the permit is not for troubleshooting or checking systems. **Record the Result**.
## Compliance Monitoring and Actions

Open Compliance Monitoring in the primary sample to see the 2025–2026 audit cycle and its findings. Open 2026-F04 to see its completed action awaiting independent verification. The Actions register also lists work arising from the hazard log.

Open Hazard Log and select 2026-0007. The initial risk is 12 Unacceptable. Its residual risk of 6 Review requires endorsement by the Accountable Manager. The detail also shows the next review and the related action.

Open Occurrence Reports and select OR-2026-002 to see the sending receipts for the trim-cable occurrence. Its initial report reached the authority on 15 November. The follow-up date is 14 December.

Open Safety Reports. SR-2026-015 is awaiting assessment, and SR-2026-014 links to hazard 2026-0007. A reporter can see their submissions and private feedback under Report a Safety Issue. A Safety Manager can assess a report and record feedback.
## Part 7. Organisation (Phase 5)

### Approval and Scope

Sign in as Read Only and open **Organisation → Approval and Scope**. Under Part-CAO, UK.CAO.[Number], the certificate is CAA Form 3-CAO, Unlimited, CAO.A.110(a), with 4 of 4 privileges held, each with its point. The scope of work is the board's five lines, with Not Applicable where management or review does not apply to an engine or a component. Sign in as the Administrator to see **Add to the Scope of Work** and, in the detail of each line, **Remove From the Scope**: add a fictitious component rating and remove it, and it stays under Removed From the Scope. As the second organisation's Administrator the page shows CAA Form 14 for the Part-CAMO, 3 of 6 privileges held, and CAA Form 3-145 for the Part-145, 5 of 6. Tick airworthiness review and permit to fly under the Part-CAMO and **Record Privileges**; tick permit to fly alone to see it refused with CAMO.A.125(f). Airworthiness review is still not offered to the second organisation (Decisions.md, Phase 5 Organisation).
## Part 8. Commercial (Phase 8)

### Enquiries

Sign in as Planning and Records and open **Commercial → Enquiries and Quotes**. E-2026-036, from a prospective customer through the Marketplace, is **To Answer** with Reply by 19 November 2026: received on Tuesday 17 November, answered within the organisation's 2 working days. Expand it to see Not Yet a Customer and Wooden Structure. Under **Closed, Last 90 Days**, E-2026-031 ended with the G-HKLM contract signed on 9 November, and E-2026-029 was declined as outside the scope of approval. Use **Record an Enquiry** for a fictitious enquiry, then record its reply and close it. As the Administrator, open **Settings → Commercial Settings** to see the reply days, quote validity, payment terms, Value Added Tax rate and invoicing on release, each the organisation's own setting.

### Quotes

Open the **Quotes** tab. Q-2026-023 for G-EJKL, £1,860.00, is Awaiting Acceptance and valid to 17 December 2026, the organisation's 30 days from 17 November; open it to see its four lines and the total excluding Value Added Tax. The accepted quotes for G-FMNO, G-DGHI and G-ABCD show the work order each became, and Q-2026-019 the order for G-CDEF's 100-hour check. As Planning and Records, record acceptance of Q-2026-023: the work order appears under **Contracts**, ordered by the owner that day. Back on **Enquiries**, E-2026-035 is now Accepted. Use **Write a Quote** from a fictitious enquiry to price a job line by line.

### Invoices and Payments

Open Invoices in Commercial. Check the G-CDEF release and priced lines on INV-2026-0141, then compare the G-BXYZ contract fee and recorded receipt. Planning and Records can record a partial payment, check the remaining balance and withdraw a receipt entered in error with a dated reason.

Open the G-FMNO owner under Customers. Follow the open 50-hour check to its work order and INV-2026-0137 to the unpaid receiving inspection. Compare its £222 balance with the G-CDEF syndicate’s £2,568 balance.

### Local Marketplace

On the signed-in local test site, open Marketplace, choose a fleet registration and inspect a listed scope. Open Email Draft for an outgoing enquiry and record the correspondence reference after sending through an independently verified contact. A manager can use Add to Suppliers to start the existing evaluation with the listed name.
## Part 10. Help (Phase 9)

Sign in as any role and choose **Help** at the foot of the sidebar.

1. **On This Page** lists the four parts. Choose **Sidebar Items**. Type `Part-145` in the search above the table: the items shown for Part-145 remain. Open **Hazard Log**: it is Not Yet Built, comes with Phase 5, and the board's Part-CAMO and Part-145 is replaced by every approval, decision 5.
2. Open **Release to Service**: Shown For is Part-CAO, Part-145, read from the sidebar itself. Find **Users**. Every role can read its description. The Administrator can follow its link to the page.
3. Choose **Time Limits Used in Alerts**. The lead times are the organisation's own: sign in as the Administrator, change the calendar lead time in **Settings**, and Help shows the new value.
4. In **Limits Held in Airworthiness+**, open **Copy of the Review Certificate to the Civil Aviation Authority**: Within 10 Days, ML.A.903(f), with the board's ML.A.904 listed as corrected. **Occurrence Report** says To Be Confirmed When Phase 5 Lands.
5. **Competency Assessment Scale** says it waits for Phase 7, Training.
## Phase 10, Part-CAMO and Part-145 Procedures

Sign in as the second organisation's Continuing Airworthiness Manager, manager@second-organisation.example, which holds Part-CAMO and Part-145. The first organisation holds Part-CAO alone and is not shown these items.

1. Documentation, Data Inaccuracy Reports. DI-2026-001: the Piper PA-28 Series Maintenance Manual's trim cable tension table, Ambiguous, internal safety report SR-2026-003, Awaiting the Author (145.A.45(c)).
2. Open it, then Record a Follow-Up: Clarified by the Author, with how staff were told. The status becomes Clarified by the Author. A clarification before the author was told is refused with the reason.
3. Sign in as the first organisation's Read Only user and see that Data Inaccuracy Reports is not in the sidebar.
