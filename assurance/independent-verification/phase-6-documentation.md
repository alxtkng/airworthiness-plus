# Independent numerical reference · Documentation

Prepared 30 November 2026 from design-system/SampleData.md and the RequiredReading, Manuals and Exposition boards. Reference date 18 November 2026. These are pre-comparison calculations using calendar dates.

| Reading assignment | Acknowledgements | Outstanding | Due |
|---|---:|---:|---|
|Exposition revision 7|11/12 = 91.67%|1|13 Nov, five days overdue|
|N-2026-004|7/12 = 58.33%|5|25 Nov, seven days remaining|
|New starter exposition|0/1 = 0%|1|Before authorisation, no numeric due date|
|Forms issue 12|5/5 = 100%|0|Complete|
|N-2026-003|12/12 = 100%|0|Complete|

Percentages are independently rounded to two decimal places for this table. The five separately scoped assignments total 35 acknowledgements across 42 person-assignment pairs and 7 outstanding pairs. Counting unique people requires their assignments. Exclude the condition-only new-starter entry when computing dated overdue counts.

The Hangar Rules review on 12 December is 24 days away, inside the 30-day look-ahead ending 18 December. The syllabus review on 6 January 2027 is 49 days away. The Grob amendment check on 20 November is two days away. The controlled-document dates and alert window are sample inputs. CAO.A.055(a) requires applicable current maintenance data for maintenance. It supplies no universal 30-day freshness limit. [CAA Part-CAO, CAO.A.055](https://regulatorylibrary.caa.co.uk/1321-2014-PDF/PDF.pdf)

Counting the numbered exposition entries once per chapter gives 13 A + 12 B + 15 C + 13 D + 6 E = 59. The sample's 49 module-linked, 4 text and 6 outstanding also sum to 59. The historic N-2026-001 date of 3 March is 92 days earlier than its linked 3 June occurrence. That pair cannot support a notice issued in response to the occurrence unless one date changes.

## Comparison with the implemented registers

On 30 November 2026 the Documentation implementer compared the independent
reference above with the register views on the combined Documentation branch
at `33d812c`. An isolated PostgreSQL database held the synthetic organisation
and the application date was 18 November 2026. Counts and due labels below
come from the views' context. Percentages were calculated from the displayed
fractions to compare with the reference.

| Required Reading assignment | App acknowledged / assigned | Outstanding | App due label |
|---|---:|---:|---|
| Exposition revision 7, all staff | 11/12 (91.67%) | 1 | 13 November 2026, 5 Days Overdue |
| N-2026-004, all staff | 7/12 (58.33%) | 5 | 25 November 2026, 7 Days |
| Exposition revision 7, new starter | 0/1 (0.00%) | 1 | Before Authorisation Is Issued |
| Company Forms issue 12 | 5/5 (100.00%) | 0 | Complete |
| N-2026-003, all staff | 12/12 (100.00%) | 0 | Complete |

The five assignments match at 35 of 42 acknowledgements with seven outstanding
person-assignment pairs. The register also retains N-2026-001 (12/12) and
N-2026-002 (5/5), bringing the full register to 52 of 59. Its header counts
two current items, one overdue acknowledgement and five awaiting a dated
acknowledgement. The condition-only starter appears separately in the rows.

| Check on 18 November | Application output | Comparison |
|---|---|---|
| Hangar Rules review | 12 December 2026, 24 days, Due Soon | Matches |
| Human Factors Training Syllabus review | 6 January 2027, 49 days, no alert | Matches |
| Organisation look-ahead | 30 days, ending 18 December 2026 | Matches |
| Grob amendment check | 20 November 2026, two days, Due Soon | Matches |
| Part-CAO chapters A through E | 13, 12, 15, 13, 6 | Matches all 59 |
| Part-CAO provision with the six optional procedure routes absent | 49 by module, four exposition text, six outstanding | Matches all 59 |

The notice board gives 3 March 2026 for N-2026-001 and attributes it to
OR-2026-001. The occurrence board gives 3 June 2026 for that occurrence.
The 92-day discrepancy leaves the attribution unverified. Both source dates
are retained. The source boards are `canvas/Notices.dc.html` and
`canvas/Occurrences.dc.html`. The source for the maintenance-data requirement
is [CAA, CAO.A.055(a)](https://regulatorylibrary.caa.co.uk/1321-2014/Content/Document%20Structure/05d%20CAO/2%20Regs/05860_CAOA055_Maintenance_data_and_work_orders.htm).
