"""Turns findings into a Markdown report a payroll analyst can act on."""

from __future__ import annotations

from .rules import ERROR, RULES, WARNING, Finding


def render(
    source: str,
    row_count: int,
    findings: list[Finding],
    schema_version: str | None,
    requests_written: int,
) -> str:
    errors = [finding for finding in findings if finding.severity == ERROR]
    warnings = [finding for finding in findings if finding.severity == WARNING]
    bad_rows = {finding.row for finding in errors}

    lines = [f"# Payroll input pre-load check: {source}", ""]
    if errors:
        lines.append(f"**Do not load this file.** {len(bad_rows)} of {row_count} rows have errors.")
    elif warnings:
        lines.append(f"**No errors.** {len(warnings)} warnings to review before loading.")
    else:
        lines.append("**No errors and no warnings.**")
    lines += ["", "| | |", "|---|---|", f"| Rows checked | {row_count} |", f"| Errors | {len(errors)} |", f"| Warnings | {len(warnings)} |"]
    if schema_version:
        lines.append(f"| Payroll schema version | {schema_version} |")
        lines.append(f"| Requests written, each valid against that schema | {requests_written} |")
    else:
        lines.append("| Payroll schema | not supplied, so no requests were built |")
    lines.append("")

    if errors and schema_version:
        lines += ["No requests were written. A payroll file is loaded whole or not at all, so one bad row holds back the rest.", ""]

    for title, group in (("Errors", errors), ("Warnings", warnings)):
        if not group:
            continue
        lines += [f"## {title}", "", "| Line | Rule | Column | What is wrong |", "|---|---|---|---|"]
        lines += [f"| {f.row} | {f.code} | {f.column} | {f.message} |" for f in group]
        lines.append("")

    used = sorted({finding.code for finding in findings})
    if used:
        lines += ["## Rules that fired", "", "| Rule | Meaning | Where the rule comes from |", "|---|---|---|"]
        lines += [f"| {code} | {RULES[code][1]} | {RULES[code][2]} |" for code in used]
        lines.append("")
    return "\n".join(lines)
