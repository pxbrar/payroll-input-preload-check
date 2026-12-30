"""Row checks. These need no Workday file."""

from pathlib import Path

import pytest

from payroll_preload import rules
from payroll_preload.cli import read_rows

SAMPLES = Path(__file__).parent.parent / "samples"

# Every planted mistake in the sample file, as (file line, rule). Nothing else may fire.
PLANTED = {
    (3, "E01"), (4, "E02"), (5, "E03"), (6, "E04"), (7, "E05"), (8, "E06"), (9, "E07"), (10, "E07"),
    (11, "E08"), (12, "E09"), (13, "W01"), (14, "W02"), (15, "W03"), (16, "W03"), (17, "W04"),
}


def test_clean_file_has_no_findings():
    assert rules.check_rows(read_rows(SAMPLES / "payroll_inputs.csv")) == []


def test_every_planted_mistake_is_found_and_nothing_else():
    findings = rules.check_rows(read_rows(SAMPLES / "payroll_inputs_with_errors.csv"))
    assert {(finding.row, finding.code) for finding in findings} == PLANTED


def test_every_rule_is_exercised_by_the_planted_file():
    assert {code for _, code in PLANTED} == set(rules.RULES)


def test_the_clean_row_in_the_planted_file_is_left_alone():
    findings = rules.check_rows(read_rows(SAMPLES / "payroll_inputs_with_errors.csv"))
    assert all(finding.row != 2 for finding in findings)


@pytest.mark.parametrize("text", ["500", "500.00", "-45.00", "0.5", "12.123456", "0"])
def test_numbers_the_schema_accepts(text):
    assert rules.decimal_problem(text, 26, 6) is None


@pytest.mark.parametrize("text", ["1,250.00", "$500", "500 CAD", "(100)", "1e3", "+5", ".5", "5.", "abc", "12.1234567"])
def test_numbers_the_schema_refuses(text):
    assert rules.decimal_problem(text, 26, 6) is not None


def test_trailing_zeros_do_not_count_as_decimal_places():
    assert rules.decimal_problem("12.1234560000", 26, 6) is None


def test_total_digit_limit():
    assert rules.decimal_problem("9" * 26, 26, 6) is None
    assert rules.decimal_problem("9" * 27, 26, 6) is not None


def test_trailing_zeros_before_the_point_still_count_as_digits():
    assert rules.decimal_problem("1" + "0" * 25, 26, 6) is None
    assert rules.decimal_problem("1" + "0" * 26, 26, 6) is not None


def test_leading_zeros_do_not_count_as_digits():
    assert rules.decimal_problem("0" * 30 + "5", 26, 6) is None


@pytest.mark.parametrize("text, expected", [("Y", True), ("y", True), ("N", False), ("n", False), ("", False), ("yes", None), ("1", None)])
def test_flags(text, expected):
    assert rules.parse_flag(text) is expected


@pytest.mark.parametrize("text", ["2027-02-30", "01/15/2027", "2027-1-5", "20270115", ""])
def test_dates_that_are_refused(text):
    assert rules.parse_date(text) is None


def test_ongoing_entry_needs_no_end_date():
    row = rules.clean({"employee_id": "1", "component_type": "deduction", "component_code": "PARKING",
                       "start_date": "2027-01-01", "ongoing": "Y", "amount": "45", "batch_id": "B"})
    assert rules.check_rows([row]) == []


def test_negative_adjustment_is_allowed():
    row = rules.clean({"employee_id": "1", "component_type": "deduction", "component_code": "PARKING",
                       "start_date": "2027-01-01", "end_date": "2027-01-15", "amount": "-45", "adjustment": "Y", "batch_id": "B"})
    assert rules.check_rows([row]) == []


def test_missing_required_column_is_reported(tmp_path):
    path = tmp_path / "inputs.csv"
    path.write_text("employee_id,component_type,start_date\n1,earning,2027-01-01\n", encoding="utf-8")
    with pytest.raises(ValueError, match="component_code"):
        read_rows(path)


def test_column_names_and_values_are_trimmed_and_case_is_ignored(tmp_path):
    path = tmp_path / "inputs.csv"
    path.write_text(
        " Employee_ID ,Component_Type,component_code,start_date,end_date,amount,batch_id\n"
        " 21001 , Earning ,SPOT_BONUS,2027-01-01,2027-01-15, 500.00 ,B\n",
        encoding="utf-8",
    )
    assert rules.check_rows(read_rows(path)) == []
