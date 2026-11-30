# Independent numerical reference · Management System

Prepared on 30 November 2026 from the Management System inputs in design-system/SampleData.md and the public sources below. No application code, tests, previous calculators or product results consulted. All sample dates below are in 2026.

## Risk matrix

For integer severity and likelihood from 1 through 5 inclusive, multiply the two dimensions and classify the cell using the CAA's example matrix. Below, A means Acceptable, R means Review and U means Unacceptable. No rounding applies. Missing, fractional or out-of-range dimensions have no cell. The matrix is guidance for the organisation's adopted scheme. [CAA CAP 795, chapter 4, printed page 16](https://www.caa.co.uk/publication/download/15068)

| Severity ↓ / likelihood → | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
|1|1 A|2 A|3 A|4 A|5 R|
|2|2 A|4 A|6 R|8 R|10 U|
|3|3 A|6 R|9 R|12 U|15 U|
|4|4 A|8 R|12 U|16 U|20 U|
|5|5 R|10 U|15 U|20 U|25 U|

| Hazard | Initial | After proposed mitigation |
|---|---|---|
|0007|3 × 4 = 12 U|3 × 2 = 6 R|
|0003|4 × 2 = 8 R|4 × 1 = 4 A|
|0005|3 × 3 = 9 R|3 × 1 = 3 A|
|0006|2 × 4 = 8 R|2 × 2 = 4 A|
|0002|3 × 2 = 6 R|3 × 1 = 3 A|
|0004|2 × 3 = 6 R|2 × 1 = 2 A|
|0001|2 × 2 = 4 A|2 × 1 = 2 A|

The initial distribution is 1 unacceptable, 5 review and 1 acceptable. The after-mitigation distribution is 1 review and 6 acceptable. The sample still awaits verification for 0007 and 0006.

## Occurrence clocks

The organisation's 72-hour clock runs from awareness. The 30-day preliminary analysis clock, when an actual or potential safety risk is identified, runs from the reporter's notification. For these rows, identification is taken as both awareness and notification to the organisation. The sample supplies no independent reporter-notification timestamp. A later submission to the CAA does not reset either clock. Dates are local to the UK and none of these intervals cross a change of clocks. [UK Regulation 376/2014, articles 4(8) and 13(4)](https://www.legislation.gov.uk/eur/2014/376/data.html)

| Report | Awareness | Initial limit | Initial dispatch | Elapsed | Time left | Follow-up limit | Follow-up |
|---|---|---|---|---|---|---|---|
|001|3 Jun 09:40|6 Jun 09:40|4 Jun 11:15|25 h 35 min|46 h 25 min|3 Jul|1 Jul, 2 days early|
|003|6 Nov 15:20|9 Nov 15:20|7 Nov 10:05|18 h 45 min|53 h 15 min|6 Dec|18 Nov, 18 days early|
|002|14 Nov 10:30|17 Nov 10:30|15 Nov 09:00|22 h 30 min|49 h 30 min|14 Dec|26 calendar days left on 18 Nov|

At exactly +72 hours the initial report is within the outer limit. One second later exceeds it. The requirement to report as soon as possible also applies. Count calendar dates from the next date for the 30-day limit. The due date itself is within the period. All three submission intervals were calculated to the minute without rounding.

Eight completed audits out of ten gives 80%. Seven hazard actions plus three finding actions with one shared action gives nine distinct actions.
