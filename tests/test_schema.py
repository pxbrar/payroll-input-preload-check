"""Checks against Workday's published Payroll schema.

These need the WSDL, which is not kept in this repository. Put one or more
versions at schemas/<version>/Payroll.wsdl (see the README). Without a WSDL
every test here is skipped, and the run says so.
"""

import copy
from pathlib import Path

import pytest
from lxml import etree

from payroll_preload import builder, cli
from payroll_preload.cli import read_rows
from payroll_preload.schema import WD, PayrollSchema, SchemaError

ROOT = Path(__file__).parent.parent
SAMPLES = ROOT / "samples"
WSDLS = sorted((ROOT / "schemas").glob("*/Payroll.wsdl"))

pytestmark = pytest.mark.skipif(not WSDLS, reason="no Payroll.wsdl under schemas/, so the schema checks cannot run")


@pytest.fixture(scope="module", params=WSDLS, ids=[path.parent.name for path in WSDLS])
def schema(request):
    return PayrollSchema(request.param)


@pytest.fixture(scope="module")
def rows():
    return read_rows(SAMPLES / "payroll_inputs.csv")


def test_version_is_read_from_the_file(schema):
    assert schema.version == schema.path.parent.name


def test_decimal_limits_are_read_from_the_file(schema):
    for element in ("Amount", "Hours", "Rate"):
        limit = schema.decimal_limit(element)
        assert (limit.total_digits, limit.fraction_digits) == (26, 6)


def test_every_id_type_the_tool_writes_is_listed_by_workday(schema):
    assert builder.unsupported_id_types(schema) == []


def test_each_sample_row_builds_a_valid_request(schema, rows):
    for row in rows:
        assert schema.validate(builder.request([row], schema.version)) == []


def test_all_sample_rows_in_one_request_are_valid(schema, rows):
    assert schema.validate(builder.request(rows, schema.version)) == []


NUMBERS = [
    "0", "500", "500.00", "-45.00", "0.5", "12.123456", "12.1234567", "12.1234560000", "0.0000001",
    "9" * 26, "9" * 27, "1" + "0" * 25, "1" + "0" * 26, "9" * 20 + "." + "9" * 6, "9" * 21 + "." + "9" * 6,
    "0" * 30 + "5", "-0.000001",
]


@pytest.mark.parametrize("text", NUMBERS)
def test_the_tool_and_the_schema_agree_on_every_number(schema, rows, text):
    """The row check must refuse exactly the numbers the schema refuses."""
    from payroll_preload import rules

    request = builder.request(rows[:1], schema.version)
    request[0].find(f"{WD}Amount").text = text
    schema_accepts = schema.validate(request) == []
    tool_accepts = rules.decimal_problem(text, 26, 6) is None
    assert tool_accepts == schema_accepts


def _valid(schema, rows):
    return builder.request(rows[:1], schema.version)


def _drop_start_date(request):
    data = request[0]
    data.remove(data.find(f"{WD}Start_Date"))


def _too_many_decimals(request):
    request[0].find(f"{WD}Amount").text = "12.1234567"


def _earning_and_deduction(request):
    data = request[0]
    earning = data.find(f"{WD}Earning_Reference")
    deduction = etree.Element(f"{WD}Deduction_Reference")
    earning.addnext(deduction)


def _wrong_order(request):
    data = request[0]
    start = data.find(f"{WD}Start_Date")
    data.remove(start)
    data.append(start)


def _unknown_element(request):
    etree.SubElement(request[0], f"{WD}Bonus_Reason").text = "not in the schema"


def _no_input_data(request):
    request.remove(request[0])


def _text_in_a_date(request):
    request[0].find(f"{WD}Start_Date").text = "01/15/2027"


def _id_without_a_type(request):
    identifier = request[0].find(f"{WD}Worker_Reference/{WD}ID")
    del identifier.attrib[f"{WD}type"]


@pytest.mark.parametrize(
    "break_it",
    [_drop_start_date, _too_many_decimals, _earning_and_deduction, _wrong_order, _unknown_element,
     _no_input_data, _text_in_a_date, _id_without_a_type],
)
def test_a_broken_request_is_refused(schema, rows, break_it):
    """The validator must be able to fail, or its passes mean nothing."""
    request = copy.deepcopy(_valid(schema, rows))
    assert schema.validate(request) == []
    break_it(request)
    assert schema.validate(request) != []


def test_clean_file_writes_one_valid_request_per_row(schema, rows, tmp_path):
    code = cli.run([str(SAMPLES / "payroll_inputs.csv"), "--wsdl", str(schema.path), "--out", str(tmp_path)])
    assert code == cli.EXIT_OK
    written = sorted((tmp_path / "requests").glob("*.xml"))
    assert len(written) == len(rows)
    for path in written:
        envelope = etree.parse(str(path)).getroot()
        body = envelope.find("{http://schemas.xmlsoap.org/soap/envelope/}Body")
        assert schema.validate(body[0]) == []


def test_rows_per_request_groups_the_rows(schema, rows, tmp_path):
    code = cli.run([str(SAMPLES / "payroll_inputs.csv"), "--wsdl", str(schema.path), "--out", str(tmp_path), "--rows-per-request", "4"])
    assert code == cli.EXIT_OK
    assert len(list((tmp_path / "requests").glob("*.xml"))) == 2


def test_file_with_errors_writes_no_requests(schema, tmp_path):
    code = cli.run([str(SAMPLES / "payroll_inputs_with_errors.csv"), "--wsdl", str(schema.path), "--out", str(tmp_path)])
    assert code == cli.EXIT_ERRORS
    assert not list((tmp_path / "requests").glob("*.xml")) if (tmp_path / "requests").exists() else True
    assert "Do not load this file" in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_bulk_import_request_is_valid(schema, rows):
    assert schema.validate(builder.import_request(rows, schema.version, "2027-01-A")) == []


def test_bulk_import_without_a_default_batch_id_is_refused(schema, rows):
    request = builder.import_request(rows, schema.version, "2027-01-A")
    request.remove(request.find(f"{WD}Default_Batch_ID"))
    assert schema.validate(request) != []


def test_import_writes_one_request_holding_every_row(schema, rows, tmp_path):
    code = cli.run([str(SAMPLES / "payroll_inputs.csv"), "--wsdl", str(schema.path), "--out", str(tmp_path), "--operation", "import"])
    assert code == cli.EXIT_OK
    written = list((tmp_path / "requests").glob("*.xml"))
    assert len(written) == 1
    body = etree.parse(str(written[0])).getroot().find("{http://schemas.xmlsoap.org/soap/envelope/}Body")[0]
    assert body.tag == f"{WD}Import_Payroll_Input_Request"
    assert body.find(f"{WD}Default_Batch_ID").text == "2027-01-A"
    assert len(body.findall(f"{WD}Payroll_Input_Data")) == len(rows)
    assert schema.validate(body) == []


def test_import_without_any_batch_id_is_a_usage_error(schema, tmp_path):
    source = tmp_path / "inputs.csv"
    source.write_text(
        "employee_id,component_type,component_code,start_date,end_date,amount\n"
        "21001,earning,SPOT_BONUS,2027-01-01,2027-01-15,500\n",
        encoding="utf-8",
    )
    code = cli.run([str(source), "--wsdl", str(schema.path), "--out", str(tmp_path / "out"), "--operation", "import"])
    assert code == cli.EXIT_USAGE


def test_requests_from_an_earlier_run_are_removed(schema, tmp_path):
    cli.run([str(SAMPLES / "payroll_inputs.csv"), "--wsdl", str(schema.path), "--out", str(tmp_path)])
    assert list((tmp_path / "requests").glob("*.xml"))
    cli.run([str(SAMPLES / "payroll_inputs_with_errors.csv"), "--wsdl", str(schema.path), "--out", str(tmp_path)])
    assert not list((tmp_path / "requests").glob("*.xml"))


def test_a_file_that_is_not_the_payroll_wsdl_is_refused(tmp_path):
    other = tmp_path / "Other.wsdl"
    other.write_text('<definitions xmlns="http://schemas.xmlsoap.org/wsdl/"><types/></definitions>', encoding="utf-8")
    with pytest.raises(SchemaError):
        PayrollSchema(other)
