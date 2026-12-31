# SoapUI run

A second check on the generated requests, in a tool integration teams already use: SoapUI validates each request against Workday's Payroll WSDL, and a mock of the Payroll service receives it.

No tenant is involved and nothing is sent to Workday. The mock answers with SoapUI's generated sample response, so a response shows that the mock received the request and nothing more.

Status: **run on 30 December 2026** with SoapUI Open Source 5.10.1 on macOS.

## What you need

- SoapUI Open Source, 5.x.
- Workday's Payroll WSDL at `schemas/v47.1/Payroll.wsdl` (see the README).
- The requests, built with:

```
python -m payroll_preload samples/payroll_inputs.csv --wsdl schemas/v47.1/Payroll.wsdl --out out
```

## Steps

1. **Create the project.** File > New SOAP Project. Name it `Payroll v47.1`. For Initial WSDL, give the full path to `schemas/v47.1/Payroll.wsdl`. Leave "Create sample requests for all operations" unticked: the service has 104 operations and only one is needed.
2. **Create the mock service.** Right-click the `PayrollBinding` interface > Generate SOAP Mock Service. Keep only `Submit_Payroll_Input` selected. Note the path and port, keep "Add Endpoint" ticked, and accept. Start the mock service from its window.
3. **Add a request.** Under `PayrollBinding`, right-click `Submit_Payroll_Input` > New request. SoapUI fills it with its own sample.
4. **Load a generated request.** Right-click inside the request editor > Load from..., and choose `out/requests/0001.xml`. Pasting over the sample did not replace it reliably; loading the file does.
5. **Validate it.** Right-click inside the request editor > Validate. Record what SoapUI reports.
6. **Send it to the mock.** Choose the mock endpoint in the endpoint list and submit the request. Record what comes back.
7. **Repeat** steps 4 to 6 for `0002.xml` to `0006.xml`.
8. **Show that the check can fail.** In one request, change the start date to `01/15/2027` and validate again. Record the message, then undo the change.

## Results

Tool run first, on the same machine: Python 3.13.13 and lxml 6.2.1. Output: `Rows: 6. Errors: 0. Warnings: 0. Requests written: 6.`

| Request | Row it comes from | SoapUI Validate | Sent to the mock |
|---|---|---|---|
| 0001.xml | Spot bonus, amount | Validation OK | `Submit_Payroll_Input_Response` received |
| 0002.xml | Referral bonus, amount | Validation OK | `Submit_Payroll_Input_Response` received |
| 0003.xml | Overtime adjustment, hours and rate, with a position | Validation OK | `Submit_Payroll_Input_Response` received |
| 0004.xml | Ongoing parking deduction, no end date | Validation OK | `Submit_Payroll_Input_Response` received |
| 0005.xml | Negative adjustment to a deduction | Validation OK | `Submit_Payroll_Input_Response` received |
| 0006.xml | Relocation, whole-number amount | Validation OK | `Submit_Payroll_Input_Response` received |

Two controls, to show that SoapUI's validation can fail:

| Control | SoapUI Validate |
|---|---|
| 0001.xml with the start date changed to `01/15/2027` | Refused: `line 9: Invalid date value: 01/15/2027` |
| SoapUI's own sample request, with its `?` placeholders and both an earning and a deduction reference | Refused with 18 errors, including the placeholder dates, booleans and decimals, and `Deduction_Reference` where the schema allows only one of the two |

Run by: Prabhdeep Brar. Date: 30 December 2026. SoapUI version: 5.10.1.
