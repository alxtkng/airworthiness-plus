# Independent numerical reference · Phase 4.5

Prepared on 30 November 2026 from the six phase-specific sections of design-system/SampleData.md. The following calculations precede any product comparison.

| Sample | Calculation and expected output |
|---|---|
|Alternative tool added to exposition 18 Nov 2026|18 Nov + 15 calendar days = 3 Dec 2026 for a change within CAO.A.105(b). 4 Dec is day 16.|
|Permit issued 18 Nov 2026|18 Nov + 3 days = 21 Nov (Saturday). The 18 Nov dispatch was same day. Both permit and associated conditions are required.|
|Permit issued 18 Nov and valid to 30 Nov|12 days between dates, 13 calendar dates inclusive. The permit cannot support a flight on 1 Dec. The conditions' stated end date also applies.|
|Amended MEL|MMEL effective 1 Sep + 90 days = 30 Nov. 2 Oct notification was 31 days after the start date, with 59 days to spare. A more restrictive timescale can apply.|
|MEL items|For each item 2 installed − 1 required = at most 1 inoperative, subject to all other conditions. No actual MEL deferral is recorded. An illustrative discovery on 18 Nov for a 10-day category C item gives 19–28 Nov inclusive and expiry at the transition to 29 Nov.|
|Fabrication|Two bushes, one batch inspection next calendar day, no installation in the supplied record.|
|Quarantine|Five disposition records, two held secure, one awaiting despatch, two mutilated. For the spinner, decision 2 Nov → physical mutilation 6 Nov = 4 days. For the tyre both occurred 23 Oct = 0 days.|
|Tooling evaluation|Using the 18 Nov released state, the wrench, adapter and released puller give 3 available tools, the loan gives 1 access route, and the segregated jack and unvalidated indicator give 2 unavailable, across 6 tasks. Coverage 4/6 = 66.67% to 2 decimal places.|

**Effective-date discrepancy.** The evaluation is dated 10 November. The puller was first released and registered 18 November. The 18 November readiness calculation above cannot be used as a contemporaneous 10 November assessment without effective-date evidence. The branch also says the three additional tools were registered 18 November. Confirm which state an evaluation dated earlier should show.

The 15-day rule applies to eligible changes. Permit duration depends on its purpose and conditions. Issue for a maintenance ferry is subject to a maximum of 12 months and any earlier end of its valid conditions. The example uses a shorter validity. The MEL is specific to the aircraft and operation. [CAA CAO.A.105](https://regulatorylibrary.caa.co.uk/1321-2014/Content/Document%20Structure/05d%20CAO/2%20Regs/06160_CAOA105_Changes_to_the_organisation.htm), [21.A.711(f)](https://regulatorylibrary.caa.co.uk/748-2012/Content/Regs/05190_21A711_Issue_of_a_permit_to_fly.htm), [21.A.723](https://regulatorylibrary.caa.co.uk/748-2012/Content/Regs/05340_21A723_Duration_and_continued_validity.htm), [UK Air Operations, AMC1 NCO.GEN.155](https://regulatorylibrary.caa.co.uk/965-2012-PDF/PDF.pdf) and [CAA example of the Category C day-count convention](https://www.caa.co.uk/publication/download/12480)

## Comparison With the Implemented Sample

Compared on 30 November 2026 against the sample seeded by the phase on PostgreSQL. The six test modules named below ran 55 checks, all passing. An earlier run reproduced the missing availability date on the evaluation pages.

| Reference case | Product result | Evidence |
|---|---|---|
| Alternative tooling | The 18 November exposition change for 2026-A02 gives 3 December. On 4 December the service reports one day overdue. | `tests/test_tooling_assessments.py` |
| Permit and copy | The G-DGHI copy deadline is 21 November and the recorded dispatch is 18 November. The permit remains in force on 30 November and expires on 1 December. Both the permit-duration limit and the end of the conditions are tested separately. | `tests/test_permits.py` |
| Equipment list and deferrals | The 1 September change gives a 30 November deadline in the pending-notice case. The sample records notification on 2 October. Both listed items have two installed, one required and a ten-day interval. A separate deferral case checks the last permissible day and refuses the following day. | `tests/test_equipment_lists.py` |
| Fabrication | One batch of two stabilator pulley bushes is inspected the day after fabrication. The register shows it fit for use within the organisation. | `tests/test_fabrication.py` |
| Quarantine | The five items have the expected two secure holds, one awaiting despatch and two mutilations. The spinner's decision-to-completion interval is four days and the tyre's is zero. | `tests/test_quarantine.py` |
| Tool availability | Three held, one accessed by loan and two unavailable across six PA-28 tasks on 18 November. The register shows those counts. The four-of-six fraction is a hand calculation, while the application reports the counts and the gap. | `tests/test_tooling_assessments.py` |
| Cross-check on chronological entries | Flight-hour continuity is checked for earlier and later neighbours when a page is transcribed late. The statement retains scheduled tasks and component limits. | `tests/test_technical_log.py` |

### Evaluation Date Correction

The grid and evaluation detail now display the date used to check tool availability. The evaluation record continues to show its original 10 November date. Both pages have regression coverage for the 18 November readiness result.
