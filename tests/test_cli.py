"""Command line behaviour that needs no Workday file."""

from pathlib import Path

from payroll_preload import cli

SAMPLES = Path(__file__).parent.parent / "samples"


def test_clean_file_without_a_wsdl_is_checked_but_builds_nothing(tmp_path):
    code = cli.run([str(SAMPLES / "payroll_inputs.csv"), "--out", str(tmp_path)])
    assert code == cli.EXIT_OK
    assert not (tmp_path / "requests").exists()
    assert "not supplied" in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_file_with_errors_exits_1_and_lists_them(tmp_path):
    code = cli.run([str(SAMPLES / "payroll_inputs_with_errors.csv"), "--out", str(tmp_path)])
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert code == cli.EXIT_ERRORS
    assert "Do not load this file" in report
    for rule in ("E01", "E07", "W03"):
        assert rule in report


def test_missing_file_is_a_usage_error(tmp_path):
    assert cli.run([str(tmp_path / "nope.csv"), "--out", str(tmp_path)]) == cli.EXIT_USAGE


def test_missing_wsdl_is_a_usage_error(tmp_path):
    code = cli.run([str(SAMPLES / "payroll_inputs.csv"), "--wsdl", str(tmp_path / "nope.wsdl"), "--out", str(tmp_path)])
    assert code == cli.EXIT_USAGE
