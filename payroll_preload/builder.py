"""Builds Submit_Payroll_Input requests from rows that passed the checks.

Child elements are written in the order the schema's sequence gives them.
The schema is a sequence, so an element in the wrong place is invalid.
"""

from __future__ import annotations

from lxml import etree

from .rules import parse_flag
from .schema import WD, WD_NS

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"

# The ID type this tool writes for each reference, and the schema type that
# lists the ID types Workday accepts there.
REFERENCE_ID_TYPES = {
    "Worker_Reference": ("Employee_ID", "WorkerReferenceEnumeration"),
    "Position_Reference": ("Position_ID", "Position_ElementReferenceEnumeration"),
    "Earning_Reference": ("Earning_Code", "Earning__All_ReferenceEnumeration"),
    "Deduction_Reference": ("Deduction_Code", "Deduction__All_ReferenceEnumeration"),
    "Currency_Reference": ("Currency_ID", "CurrencyReferenceEnumeration"),
}


def unsupported_id_types(schema) -> list[str]:
    """ID types this tool writes that the given schema version does not list."""
    problems = []
    for reference, (id_type, enumeration) in REFERENCE_ID_TYPES.items():
        listed = schema.id_types(enumeration)
        if id_type not in listed:
            problems.append(f"{reference}: '{id_type}' is not among {listed}")
    return problems


def _child(parent: etree._Element, name: str, text: str | None = None) -> etree._Element:
    element = etree.SubElement(parent, f"{WD}{name}")
    if text is not None:
        element.text = text
    return element


def _reference(parent: etree._Element, name: str, value: str) -> None:
    identifier = _child(_child(parent, name), "ID", value)
    identifier.set(f"{WD}type", REFERENCE_ID_TYPES[name][0])


def _boolean(flag: bool) -> str:
    return "true" if flag else "false"


def input_data(row: dict[str, str]) -> etree._Element:
    """One Payroll_Input_Data element. The row must already be free of errors."""
    data = etree.Element(f"{WD}Payroll_Input_Data", nsmap={"wd": WD_NS})
    if row["batch_id"]:
        _child(data, "Batch_ID", row["batch_id"])
    _child(data, "Ongoing_Input", _boolean(bool(parse_flag(row["ongoing"]))))
    _child(data, "Start_Date", row["start_date"])
    if row["end_date"]:
        _child(data, "End_Date", row["end_date"])
    _reference(data, "Worker_Reference", row["employee_id"])
    if row["position_id"]:
        _reference(data, "Position_Reference", row["position_id"])
    if row["component_type"].lower() == "earning":
        _reference(data, "Earning_Reference", row["component_code"])
    else:
        _reference(data, "Deduction_Reference", row["component_code"])
    for column, name in (("amount", "Amount"), ("hours", "Hours"), ("rate", "Rate")):
        if row[column]:
            _child(data, name, row[column])
    _child(data, "Adjustment", _boolean(bool(parse_flag(row["adjustment"]))))
    if row["comment"]:
        _child(data, "Comment", row["comment"])
    if row["currency"]:
        _reference(data, "Currency_Reference", row["currency"].upper())
    return data


def request(rows: list[dict[str, str]], version: str) -> etree._Element:
    """A Submit_Payroll_Input_Request holding one Payroll_Input_Data per row."""
    root = etree.Element(f"{WD}Submit_Payroll_Input_Request", nsmap={"wd": WD_NS})
    root.set(f"{WD}version", version)
    for row in rows:
        root.append(input_data(row))
    return root


def import_request(rows: list[dict[str, str]], version: str, default_batch_id: str) -> etree._Element:
    """An Import_Payroll_Input_Request: the bulk operation, with every row in one request.

    The schema requires Default_Batch_ID here. A row's own batch ID, when it has
    one, is still written on that row.
    """
    root = etree.Element(f"{WD}Import_Payroll_Input_Request", nsmap={"wd": WD_NS})
    root.set(f"{WD}version", version)
    _child(root, "Default_Batch_ID", default_batch_id)
    for row in rows:
        root.append(input_data(row))
    return root


def envelope(body: etree._Element) -> etree._Element:
    """The request inside a SOAP 1.1 envelope, with no security header.

    Credentials are deliberately left out. Whoever sends the request to a real
    tenant adds them in the sending tool, never in a file.
    """
    root = etree.Element(f"{{{SOAP_NS}}}Envelope", nsmap={"soapenv": SOAP_NS, "wd": WD_NS})
    etree.SubElement(root, f"{{{SOAP_NS}}}Header")
    etree.SubElement(root, f"{{{SOAP_NS}}}Body").append(body)
    return root


def to_text(element: etree._Element) -> str:
    return etree.tostring(element, pretty_print=True, xml_declaration=True, encoding="UTF-8").decode("utf-8")
