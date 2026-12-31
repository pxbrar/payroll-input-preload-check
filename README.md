# Payroll input pre-load check

A command-line tool that checks a spreadsheet of one-time earnings and deductions before it is loaded into Workday Payroll, then builds the payroll input requests for it.

A payroll load that fails does so late: at the point of loading, or worse, after it has paid someone twice. This tool moves the failure earlier. It reads the same file a payroll analyst would hand to an EIB, says exactly which rows are wrong and why, and refuses to build anything until the whole file is clean.

It has not been run against a Workday tenant. The section "What is not verified" says where that leaves it.

## What it does

1. **Checks every row** against 13 rules. Each rule says where it comes from: Workday's published Payroll schema, the documentation inside that schema, a published Workday example, or this tool.
2. **Builds the requests** only if no row has an error. A payroll file is loaded whole or not at all.
3. **Validates every request** against the schema embedded in Workday's Payroll WSDL before writing it.
4. **Writes a report** in Markdown, with the file line, the rule and what is wrong.

The service version, the digit limits on amounts, and the reference ID types are read from the WSDL you give it, not written into the code.

## Use it

You need Python 3.10 or later and `lxml`.

```
pip install lxml
python -m payroll_preload samples/payroll_inputs.csv --wsdl schemas/v47.1/Payroll.wsdl --out out
```

| Exit code | Meaning |
|---|---|
| 0 | No errors. Requests are in `out/requests/`, the report in `out/report.md`. Warnings do not block. |
| 1 | At least one row has an error. No requests are written. |
| 2 | The file, the WSDL or an option could not be used. |

Without `--wsdl` the rows are still checked, but no requests are built.

### Two ways to build the requests

Workday's Payroll service has two operations for this, and both carry their inputs in the same schema type:

| `--operation` | Workday operation | Workday's description | What is written |
|---|---|---|---|
| `submit` (default) | `Submit_Payroll_Input` | Add or update payroll input from external systems | One request per row, so one rejected input cannot take others with it. `--rows-per-request` groups them |
| `import` | `Import_Payroll_Input` | Bulk add or update | One request for the whole file. Workday's Payroll course manual names this operation for EIB uploads |

`import` needs a `Default_Batch_ID`, which the schema requires. The tool uses the batch ID most rows carry, or `--default-batch-id`.

### Getting the WSDL

Workday publishes the Payroll WSDL for each web-service version in its public API directory. The file is Workday's, so it is not kept in this repository. Download it and put it at `schemas/<version>/Payroll.wsdl`:

```
https://community.workday.com/sites/default/files/file-hosting/productionapi/Payroll/v47.1/Payroll.wsdl
```

## The input file

A CSV with a header row. Column names are not case-sensitive.

| Column | Required | Goes into |
|---|---|---|
| `employee_id` | yes | `Worker_Reference`, ID type `Employee_ID` |
| `position_id` | no | `Position_Reference`, ID type `Position_ID` |
| `component_type` | yes | `earning` or `deduction`: which of `Earning_Reference` or `Deduction_Reference` is written |
| `component_code` | yes | that reference, ID type `Earning_Code` or `Deduction_Code` |
| `start_date` | yes | `Start_Date`, as YYYY-MM-DD |
| `end_date` | for one-time entries | `End_Date` |
| `ongoing` | no | `Ongoing_Input`: Y or N, blank means N |
| `amount`, `hours`, `rate` | at least one | `Amount`, `Hours`, `Rate` |
| `adjustment` | no | `Adjustment`: Y or N, blank means N |
| `currency` | no | `Currency_Reference`, ID type `Currency_ID` |
| `batch_id` | recommended | `Batch_ID` |
| `comment` | no | `Comment` |

## The rules

Errors block the load. Warnings are for a person to review.

| Rule | What it catches | Where the rule comes from |
|---|---|---|
| E01 | Worker ID is missing | Schema: `Worker_Reference` is required. This tool also requires its ID |
| E02 | Component type is not earning or deduction | Schema: one of `Earning_Reference` or `Deduction_Reference` |
| E03 | Component code is missing | This tool. The schema would accept an empty reference |
| E04 | Start date is missing or not a date | Schema: `Start_Date` is required, type `xsd:date` |
| E05 | End date is not a date, or is before the start date | Schema for the type. This tool for the order |
| E06 | One-time entry has no end date | Schema documentation: one-time entries require a start and an end date |
| E07 | Amount, hours or rate is not a number the schema accepts | Schema: a decimal with at most 26 digits and 6 decimal places |
| E08 | A Y/N value is not Y or N | Schema: `Ongoing_Input` and `Adjustment` are booleans |
| E09 | Currency is not a three-letter code | This tool |
| W01 | Row has no amount, hours or rate | This tool |
| W02 | Negative value on a row that is not an adjustment | Workday's `payroll-input-agent-skill` example |
| W03 | Same worker, component and dates more than once in the file | Workday's `payroll-input-agent-skill` example |
| W04 | Batch ID is missing or differs from the rest of the file | Schema documentation: inputs are reviewed and deleted by batch ID |

## How it was checked

Run on 30 December 2026 against Workday's Payroll WSDL for versions 46.2 and 47.1.

| Check | Result |
|---|---|
| All tests, with both WSDL versions present | 121 passed |
| The clean sample file, 6 rows, as `submit` | 6 requests written, each valid against v46.2 and against v47.1 |
| The same file as `import` | 1 bulk request holding all 6 inputs, valid against both versions |
| The sample file with 15 planted mistakes | Every planted mistake found, on the right line, and nothing else flagged |
| Every rule exercised by the planted file | All 13 |

A check that passes proves little unless it has been shown to fail, so:

- **The schema validator is shown to refuse.** Nine deliberately broken requests are each rejected under both versions: a missing start date, seven decimal places, both an earning and a deduction, elements out of order, an element that is not in the schema, no payroll input at all, text in a date, an ID with no type, and a bulk import with no default batch ID.
- **The tool and the schema agree on numbers.** For 17 values, including the edges at 26 digits and 6 decimal places, the row check refuses exactly the ones the schema refuses.

To repeat it, put the WSDL in `schemas/` as above and run:

```
pip install lxml pytest
python -m pytest -q -rs
```

A GitHub Actions workflow runs the tests on every push. The WSDL is not in the repository, so the schema tests are skipped there and the run prints why. Without the WSDL, 44 tests run and 39 are skipped. The schema results above are from a local run with both WSDL versions present.

`samples/` holds the two input files, a real report for each, and one real request of each kind.

## SoapUI run

I also ran the tool on my own machine and put its six requests through SoapUI Open Source 5.10.1, against a mock of the Payroll service built from the same WSDL, on 30 December 2026:

- All six requests were sent to the mock and each got a `Submit_Payroll_Input_Response` back.
- SoapUI's own Validate reported the first request as valid. The result for the other five was not recorded.
- SoapUI refused two controls: a request with the start date changed to `01/15/2027`, and its own placeholder sample request, with 18 errors.

Steps and the full results table are in [docs/soapui-run.md](docs/soapui-run.md).

## What is not verified

Nothing here has been sent to Workday. A request that is valid against the schema can still be refused by a tenant. Not checked, because each needs a tenant:

- that the worker, the earning or deduction code and the currency exist
- that the worker is eligible for the pay component, and that the pay period is open
- duplicates against inputs already in Workday. The tool only compares rows within the file. Workday's `Get_Submit_Payroll_Inputs` operation is the way to read existing inputs
- Workday's own validations on the business process

The tool also covers only the common fields. Worktags, run categories, additional input details and company references are in the schema and are not written by this tool.

## How it was built

I planned this tool with an AI coding assistant (Claude) and approved the design. The assistant wrote the code and the tests and ran them. I downloaded the two Workday Payroll WSDL files the checks run against, ran the tool on my own machine, and did the SoapUI run.

Still mine to do: a run against a development tenant once I have one.

## Sources

- Workday Payroll web service, versions 46.2 and 47.1: the WSDL and the documentation inside it.
- Workday's Payroll for Administrators course manual, Payroll Input chapter: https://doc.workday.com/workday-education/en-us/course-manuals/payroll-for-administrators/payroll-input.html
- Workday Developer Program examples, `payroll-input-agent-skill` and `soap-version-compare`: https://github.com/Workday/WorkdayDeveloperProgram (Apache-2.0).

All workers, IDs, codes and amounts in `samples/` are invented.
