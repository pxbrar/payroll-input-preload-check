"""Row checks for a payroll input file. No Workday file is needed to run these.

Each rule has a code, a severity and a stated source, so a reader can tell a
Workday requirement from a precaution this tool adds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

ERROR = "error"
WARNING = "warning"

COLUMNS = (
    "employee_id",
    "position_id",
    "component_type",
    "component_code",
    "start_date",
    "end_date",
    "ongoing",
    "amount",
    "hours",
    "rate",
    "adjustment",
    "currency",
    "batch_id",
    "comment",
)
REQUIRED_COLUMNS = ("employee_id", "component_type", "component_code", "start_date")
VALUE_COLUMNS = ("amount", "hours", "rate")
COMPONENT_TYPES = ("earning", "deduction")

# Digit limits the Payroll schema sets on Amount, Hours and Rate (v46.2 and v47.1).
# The command line replaces these with the limits read from the WSDL it is given.
DEFAULT_TOTAL_DIGITS = 26
DEFAULT_FRACTION_DIGITS = 6

SCHEMA = "Payroll schema"
SCHEMA_DOC = "Payroll schema documentation"
WORKDAY_EXAMPLE = "Workday's payroll-input example"
TOOL = "This tool"

RULES = {
    "E01": (ERROR, "Worker ID is missing", SCHEMA + ": Worker_Reference is required. " + TOOL + " also requires its ID"),
    "E02": (ERROR, "Component type is not earning or deduction", SCHEMA + ": one of Earning_Reference or Deduction_Reference"),
    "E03": (ERROR, "Component code is missing", TOOL + ": a reference with no ID identifies nothing, though the schema allows it"),
    "E04": (ERROR, "Start date is missing or not a date", SCHEMA + ": Start_Date is required, type xsd:date"),
    "E05": (ERROR, "End date is not a date, or is before the start date", SCHEMA + ": End_Date is type xsd:date. " + TOOL + ": not before the start"),
    "E06": (ERROR, "One-time entry has no end date", SCHEMA_DOC + ": one-time entries require a start and an end date"),
    "E07": (ERROR, "Amount, hours or rate is not a number the schema accepts", SCHEMA + ": decimal with digit limits"),
    "E08": (ERROR, "Y/N value is not Y or N", SCHEMA + ": Ongoing_Input and Adjustment are booleans"),
    "E09": (ERROR, "Currency is not a three-letter code", TOOL + ": ISO 4217 shape"),
    "W01": (WARNING, "Row has no amount, hours or rate", TOOL + ": nothing to load"),
    "W02": (WARNING, "Negative value on a row that is not an adjustment", WORKDAY_EXAMPLE + ": only an adjustment may be negative"),
    "W03": (WARNING, "Same worker, component and dates appear more than once", WORKDAY_EXAMPLE + ": check for duplicates before submitting"),
    "W04": (WARNING, "Batch ID is missing or differs from the rest of the file", SCHEMA_DOC + ": inputs are reviewed and deleted by batch ID"),
}

_DECIMAL = re.compile(r"-?\d+(\.\d+)?")
_CURRENCY = re.compile(r"[A-Z]{3}")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True)
class Finding:
    row: int  # line number in the file; the header is line 1
    code: str
    column: str
    message: str

    @property
    def severity(self) -> str:
        return RULES[self.code][0]


def missing_columns(header: list[str]) -> list[str]:
    present = {name.strip().lower() for name in header}
    return [name for name in REQUIRED_COLUMNS if name not in present]


def clean(raw: dict[str, str | None]) -> dict[str, str]:
    """Lower-case the column names and trim every value. Absent columns become empty."""
    trimmed = {(key or "").strip().lower(): (value or "").strip() for key, value in raw.items()}
    return {name: trimmed.get(name, "") for name in COLUMNS}


def parse_date(text: str) -> date | None:
    if not _ISO_DATE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def parse_flag(text: str) -> bool | None:
    """Y or N in either case. Blank counts as N. Anything else is None."""
    value = text.upper()
    if value in ("", "N"):
        return False
    if value == "Y":
        return True
    return None


def decimal_problem(text: str, total_digits: int, fraction_digits: int) -> str | None:
    """Why the schema would refuse this number, or None when it would not."""
    if not _DECIMAL.fullmatch(text):
        return "is not a plain number. Use digits and an optional decimal point, with no currency sign, comma, space or brackets"
    # Count digits the way the schema does: on the value, so "500.00" has no
    # decimal places and "0500" has three digits.
    value = Decimal(text)
    fraction = max(0, -value.normalize().as_tuple().exponent)
    whole = abs(int(value))
    total = max((len(str(whole)) if whole else 0) + fraction, 1)
    if fraction > fraction_digits:
        return f"has {fraction} decimal places and the schema allows {fraction_digits}"
    if total > total_digits:
        return f"has {total} digits and the schema allows {total_digits}"
    return None


def check_rows(
    rows: list[dict[str, str]],
    total_digits: int = DEFAULT_TOTAL_DIGITS,
    fraction_digits: int = DEFAULT_FRACTION_DIGITS,
) -> list[Finding]:
    """Findings for rows already passed through clean(). Row 1 of the data is file line 2."""
    findings: list[Finding] = []
    seen: dict[tuple[str, str, str, str, str], int] = {}
    flagged_first: set[int] = set()

    batches = [row["batch_id"] for row in rows if row["batch_id"]]
    usual_batch = max(set(batches), key=batches.count) if batches else ""

    for line, row in enumerate(rows, start=2):

        def add(code: str, column: str, message: str) -> None:
            findings.append(Finding(line, code, column, message))

        if not row["employee_id"]:
            add("E01", "employee_id", "No worker ID. Workday cannot tell whose pay this is.")

        component_type = row["component_type"].lower()
        if component_type not in COMPONENT_TYPES:
            shown = row["component_type"] or "(blank)"
            add("E02", "component_type", f"'{shown}' is not 'earning' or 'deduction'.")
        if not row["component_code"]:
            add("E03", "component_code", "No earning or deduction code.")

        start = parse_date(row["start_date"])
        if start is None:
            shown = row["start_date"] or "(blank)"
            add("E04", "start_date", f"'{shown}' is not a date. Use YYYY-MM-DD.")

        end = None
        if row["end_date"]:
            end = parse_date(row["end_date"])
            if end is None:
                add("E05", "end_date", f"'{row['end_date']}' is not a date. Use YYYY-MM-DD.")
            elif start is not None and end < start:
                add("E05", "end_date", f"End date {end} is before start date {start}.")

        ongoing = parse_flag(row["ongoing"])
        if ongoing is None:
            add("E08", "ongoing", f"'{row['ongoing']}' is not Y or N.")
        adjustment = parse_flag(row["adjustment"])
        if adjustment is None:
            add("E08", "adjustment", f"'{row['adjustment']}' is not Y or N.")

        if ongoing is False and not row["end_date"]:
            add("E06", "end_date", "A one-time entry needs an end date. Set ongoing to Y if it repeats.")

        negative = False
        for column in VALUE_COLUMNS:
            text = row[column]
            if not text:
                continue
            problem = decimal_problem(text, total_digits, fraction_digits)
            if problem:
                add("E07", column, f"'{text}' {problem}.")
            elif Decimal(text) < 0:
                negative = True

        if not any(row[column] for column in VALUE_COLUMNS):
            add("W01", "amount", "No amount, hours or rate, so this row would load nothing.")
        if negative and adjustment is False:
            add("W02", "adjustment", "Negative value, but adjustment is not Y.")

        if row["currency"] and not _CURRENCY.fullmatch(row["currency"].upper()):
            add("E09", "currency", f"'{row['currency']}' is not a three-letter currency code.")

        if not row["batch_id"]:
            add("W04", "batch_id", "No batch ID, so this input could not be reviewed or deleted with its batch.")
        elif row["batch_id"] != usual_batch:
            add("W04", "batch_id", f"Batch ID '{row['batch_id']}' differs from '{usual_batch}' used by most rows.")

        key = (row["employee_id"], component_type, row["component_code"], row["start_date"], row["end_date"])
        if all(key[:4]):
            if key in seen:
                first = seen[key]
                if first not in flagged_first:
                    findings.append(Finding(first, "W03", "employee_id", f"Same worker, component and dates as line {line}."))
                    flagged_first.add(first)
                add("W03", "employee_id", f"Same worker, component and dates as line {first}.")
            else:
                seen[key] = line

    return sorted(findings, key=lambda finding: (finding.row, finding.code, finding.column))


def has_errors(findings: list[Finding]) -> bool:
    return any(finding.severity == ERROR for finding in findings)
