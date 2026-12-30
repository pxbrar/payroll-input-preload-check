# SoapUI run

A second check on the generated requests, in a tool integration teams already use: SoapUI validates each request against Workday's Payroll WSDL, and a mock of the Payroll service receives it.

No tenant is involved and nothing is sent to Workday.

Status: **not run yet**. The results table at the end is filled in when it has been.

## What you need

- SoapUI Open Source, 5.x.
- Workday's Payroll WSDL at `schemas/v47.1/Payroll.wsdl` (see the README).
- The requests, built with:

```
python -m payroll_preload samples/payroll_inputs.csv --wsdl schemas/v47.1/Payroll.wsdl --out out
```

Menu names below are from SoapUI 5.x and may differ slightly in other versions.

## Steps

1. **Create the project.** File > New SOAP Project. Name it `Payroll v47.1`. For Initial WSDL, browse to `schemas/v47.1/Payroll.wsdl`. Untick the option that creates sample requests for every operation: the service has 104 operations and only one is needed.
2. **Create the mock service.** Right-click the `PayrollBinding` interface > Generate SOAP Mock Service. Keep only `Submit_Payroll_Input` selected. Note the path and port it proposes, tick the options to add the endpoint and to start the mock service, and accept.
3. **Add a request.** Under `PayrollBinding`, right-click `Submit_Payroll_Input` > New request.
4. **Paste a generated request.** Replace the whole content of the request editor with the content of `out/requests/0001.xml`.
5. **Validate it.** Right-click inside the request editor > Validate. Record what SoapUI reports.
6. **Send it to the mock.** Choose the mock endpoint (it starts with `http://localhost`) in the endpoint list and submit the request. Record the HTTP status of the response.
7. **Repeat** steps 4 to 6 for `0002.xml` to `0006.xml`.
8. **Show that the check can fail.** In one request, change the start date to `01/15/2027` and validate again. SoapUI should report an error. Record its message, then undo the change.

## Results

| Request | Row it comes from | SoapUI Validate | Mock response |
|---|---|---|---|
| 0001.xml | Spot bonus, amount | | |
| 0002.xml | Referral bonus, amount | | |
| 0003.xml | Overtime adjustment, hours and rate, with a position | | |
| 0004.xml | Ongoing parking deduction, no end date | | |
| 0005.xml | Negative adjustment to a deduction | | |
| 0006.xml | Relocation, whole-number amount | | |
| Control: 0001.xml with the start date changed to `01/15/2027` | | | not sent |

Run by: Prabhdeep Brar. Date: . SoapUI version: .
