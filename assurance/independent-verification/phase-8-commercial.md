# Independent numerical reference · Commercial

Prepared 30 November 2026 from the five quotes, four invoices and enquiry inputs in design-system/SampleData.md. The comparison date is 18 November 2026. All money is GBP. These are independent expectations before comparison with application output.

| Quote | Addition of net lines | Net | VAT at 20% | Gross | Sent + 30 calendar days |
|---|---|---:|---:|---:|---|
|023|1280 + 120 + 310 + 150|1,860.00|372.00|2,232.00|17 Nov → 17 Dec|
|022|320 + 100|420.00|84.00|504.00|16 Nov → 16 Dec|
|021|720 + 260|980.00|196.00|1,176.00|14 Nov → 14 Dec|
|020|120 + 80 + 115|315.00|63.00|378.00|12 Nov → 12 Dec|
|019|1600 + 160 + 380|2,140.00|428.00|2,568.00|20 Oct → 19 Nov|

Labour lines at £80/hour reconcile for 022 (4 hours), 021 (9), 020 (1.5 + 1) and 019 (20 + 2). Multiplying each sample net by 1/5 gives an exact whole number of pounds in tax. These cases establish no convention for a fractional penny. Record the organisation's chosen consistent invoice rounding method before using such a case. The 20% assumption is specific to supplies in this sample. [HMRC VAT rates](https://www.gov.uk/vat-rates) and [VAT Notice 700, section 17.5](https://www.gov.uk/guidance/vat-guide-notice-700)

| Invoice | Net | Tax | Gross | Due using 30-day terms | Gross outstanding on 18 Nov |
|---|---:|---:|---:|---|---:|
|0137|185.00|37.00|222.00|5 Oct → 4 Nov, 14 days late|222.00|
|0139|360.00|72.00|432.00|1 Oct → 31 Oct, paid 30 Oct|0.00|
|0140|360.00|72.00|432.00|1 Oct → 31 Oct, paid 28 Oct|0.00|
|0141|2,140.00|428.00|2,568.00|5 Nov → 5 Dec, 17 days left|2,568.00|

Net outstanding £2,325.00, net overdue £185.00. Adding VAT produces gross outstanding £2,790.00 and gross overdue £222.00. The 0141 release was 4 November. Its stipulated 5 November issue date controls the 5 December due date. A rule that automatically issues on the release date would instead yield 4 December. Confirm which date the event actually supplies.

Two working days after Tuesday 17 November (036) is Thursday 19 November. Two working days after Friday 13 November (034) is Tuesday 17 November, and Monday's reply was within time. The sample establishes ordinary Monday–Friday dates with no bank holiday in those intervals. These service, payment and quote durations are commercial settings.

## Comparison With the Application

The implementation owner compared the independent expectations above with the sample PostgreSQL records on 30 November 2026. `test_phase_8_independent_reference` checks all five quote totals and validity dates, all four invoice totals, tax, balances and due dates, the two reply deadlines and the £2,790 outstanding and £222 overdue. The values agreed.

The historical sample uses 5 November as its recorded invoice date, giving 5 December. For a newly issued eligible quote-linked release the production workflow uses the certificate's issue date of 4 November and gives 4 December. Both dates are exercised in `test_a_released_accepted_order_is_invoiced_once` and the sample comparison. Decision 7 preserves whole pence. Eligible invoice traders round down once on the total tax under the organisation's recorded convention. The fractional-penny property tests cover that convention independently of the exact-pound sample cases.
