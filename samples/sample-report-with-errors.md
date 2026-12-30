# Payroll input pre-load check: payroll_inputs_with_errors.csv

**Do not load this file.** 10 of 16 rows have errors.

| | |
|---|---|
| Rows checked | 16 |
| Errors | 10 |
| Warnings | 5 |
| Payroll schema version | v47.1 |
| Requests written, each valid against that schema | 0 |

No requests were written. A payroll file is loaded whole or not at all, so one bad row holds back the rest.

## Errors

| Line | Rule | Column | What is wrong |
|---|---|---|---|
| 3 | E01 | employee_id | No worker ID. Workday cannot tell whose pay this is. |
| 4 | E02 | component_type | 'bonus' is not 'earning' or 'deduction'. |
| 5 | E03 | component_code | No earning or deduction code. |
| 6 | E04 | start_date | '01/15/2027' is not a date. Use YYYY-MM-DD. |
| 7 | E05 | end_date | End date 2027-01-01 is before start date 2027-01-15. |
| 8 | E06 | end_date | A one-time entry needs an end date. Set ongoing to Y if it repeats. |
| 9 | E07 | amount | '1,250.00' is not a plain number. Use digits and an optional decimal point, with no currency sign, comma, space or brackets. |
| 10 | E07 | amount | '12.1234567' has 7 decimal places and the schema allows 6. |
| 11 | E08 | ongoing | 'maybe' is not Y or N. |
| 12 | E09 | currency | 'CA' is not a three-letter currency code. |

## Warnings

| Line | Rule | Column | What is wrong |
|---|---|---|---|
| 13 | W01 | amount | No amount, hours or rate, so this row would load nothing. |
| 14 | W02 | adjustment | Negative value, but adjustment is not Y. |
| 15 | W03 | employee_id | Same worker, component and dates as line 16. |
| 16 | W03 | employee_id | Same worker, component and dates as line 15. |
| 17 | W04 | batch_id | Batch ID '2027-01-B' differs from '2027-01-A' used by most rows. |

## Rules that fired

| Rule | Meaning | Where the rule comes from |
|---|---|---|
| E01 | Worker ID is missing | Payroll schema: Worker_Reference is required. This tool also requires its ID |
| E02 | Component type is not earning or deduction | Payroll schema: one of Earning_Reference or Deduction_Reference |
| E03 | Component code is missing | This tool: a reference with no ID identifies nothing, though the schema allows it |
| E04 | Start date is missing or not a date | Payroll schema: Start_Date is required, type xsd:date |
| E05 | End date is not a date, or is before the start date | Payroll schema: End_Date is type xsd:date. This tool: not before the start |
| E06 | One-time entry has no end date | Payroll schema documentation: one-time entries require a start and an end date |
| E07 | Amount, hours or rate is not a number the schema accepts | Payroll schema: decimal with digit limits |
| E08 | Y/N value is not Y or N | Payroll schema: Ongoing_Input and Adjustment are booleans |
| E09 | Currency is not a three-letter code | This tool: ISO 4217 shape |
| W01 | Row has no amount, hours or rate | This tool: nothing to load |
| W02 | Negative value on a row that is not an adjustment | Workday's payroll-input example: only an adjustment may be negative |
| W03 | Same worker, component and dates appear more than once | Workday's payroll-input example: check for duplicates before submitting |
| W04 | Batch ID is missing or differs from the rest of the file | Payroll schema documentation: inputs are reviewed and deleted by batch ID |

