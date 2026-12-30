"""Command line: check a payroll input file and, if it is clean, build the requests."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from . import builder, report, rules
from .schema import IMPORT, PayrollSchema, SchemaError

EXIT_OK = 0
EXIT_ERRORS = 1
EXIT_USAGE = 2


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = rules.missing_columns(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path} is missing the column(s): {', '.join(missing)}")
        rows = [rules.clean(raw) for raw in reader]
    # A fully blank line in a spreadsheet export is not a payroll input.
    return [row for row in rows if any(row.values())]


def batches(rows: list[dict[str, str]], size: int) -> list[list[dict[str, str]]]:
    return [rows[start : start + size] for start in range(0, len(rows), size)]


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="payroll_preload",
        description="Check a CSV of payroll inputs before it is loaded into Workday.",
    )
    parser.add_argument("csv", type=Path, help="the payroll input file")
    parser.add_argument("--wsdl", type=Path, help="Workday's Payroll WSDL. Without it the rows are checked but no requests are built.")
    parser.add_argument("--out", type=Path, default=Path("out"), help="folder for the report and the requests (default: out)")
    parser.add_argument("--operation", choices=("submit", "import"), default="submit",
                        help="submit: Submit_Payroll_Input, one request per group of rows (default). "
                             "import: Import_Payroll_Input, the bulk operation, one request for the file")
    parser.add_argument("--rows-per-request", type=int, default=1, help="with submit, payroll inputs per request (default: 1)")
    parser.add_argument("--default-batch-id", help="with import, the Default_Batch_ID. Defaults to the batch ID most rows use")
    args = parser.parse_args(argv)

    if args.rows_per_request < 1:
        print("--rows-per-request must be 1 or more.", file=sys.stderr)
        return EXIT_USAGE

    try:
        rows = read_rows(args.csv)
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return EXIT_USAGE

    schema = None
    total_digits, fraction_digits = rules.DEFAULT_TOTAL_DIGITS, rules.DEFAULT_FRACTION_DIGITS
    if args.wsdl:
        try:
            schema = PayrollSchema(args.wsdl)
            limit = schema.decimal_limit("Amount")
            total_digits, fraction_digits = limit.total_digits, limit.fraction_digits
            unsupported = builder.unsupported_id_types(schema)
        except SchemaError as exc:
            print(exc, file=sys.stderr)
            return EXIT_USAGE
        if unsupported:
            print("This schema version does not list an ID type the tool writes:", file=sys.stderr)
            for problem in unsupported:
                print(f"  {problem}", file=sys.stderr)
            return EXIT_USAGE

    findings = rules.check_rows(rows, total_digits, fraction_digits)
    failed = rules.has_errors(findings)

    written = 0
    args.out.mkdir(parents=True, exist_ok=True)
    request_dir = args.out / "requests"
    if request_dir.exists():
        # Requests from an earlier run must not sit beside a report that no longer matches them.
        for stale in request_dir.glob("*.xml"):
            stale.unlink()

    if schema and not failed and rows:
        if args.operation == "import":
            if IMPORT not in schema.operations:
                print(f"{args.wsdl} does not define {IMPORT}.", file=sys.stderr)
                return EXIT_USAGE
            batch_ids = [row["batch_id"] for row in rows if row["batch_id"]]
            default_batch = args.default_batch_id or (max(set(batch_ids), key=batch_ids.count) if batch_ids else "")
            if not default_batch:
                print("Import needs a Default_Batch_ID. Give --default-batch-id or put a batch_id in the file.", file=sys.stderr)
                return EXIT_USAGE
            bodies = [builder.import_request(rows, schema.version, default_batch)]
        else:
            bodies = [builder.request(group, schema.version) for group in batches(rows, args.rows_per_request)]
        documents = []
        for body in bodies:
            problems = schema.validate(body)
            if problems:
                # The row checks passed but the schema refused the request: a fault in this tool.
                print("A built request is not valid against the schema. Nothing was written.", file=sys.stderr)
                for problem in problems:
                    print(f"  {problem}", file=sys.stderr)
                return EXIT_USAGE
            documents.append(builder.to_text(builder.envelope(body)))
        request_dir.mkdir(parents=True, exist_ok=True)
        for number, text in enumerate(documents, start=1):
            (request_dir / f"{number:04d}.xml").write_text(text, encoding="utf-8")
        written = len(documents)

    text = report.render(args.csv.name, len(rows), findings, schema.version if schema else None, written)
    (args.out / "report.md").write_text(text + "\n", encoding="utf-8")

    errors = sum(1 for finding in findings if finding.severity == rules.ERROR)
    warnings = len(findings) - errors
    print(f"Rows: {len(rows)}. Errors: {errors}. Warnings: {warnings}. Requests written: {written}. Report: {args.out / 'report.md'}")
    return EXIT_ERRORS if failed else EXIT_OK


def main() -> None:
    sys.exit(run())
