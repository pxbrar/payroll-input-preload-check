"""Reads a Workday Payroll WSDL and exposes what the checks need from it.

Nothing about the request is hard-coded where the schema can answer instead:
the service version, the decimal limits on Amount, Hours and Rate, and the
reference ID types Workday lists for each kind of reference all come from the
file. The validator is the schema embedded in the WSDL, compiled as it is.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

XS = "{http://www.w3.org/2001/XMLSchema}"
WSDL = "{http://schemas.xmlsoap.org/wsdl/}"
WD_NS = "urn:com.workday/bsvc"
WD = f"{{{WD_NS}}}"

SUBMIT = "Submit_Payroll_Input"  # one request per input or small group, answered at once
IMPORT = "Import_Payroll_Input"  # one bulk request, the operation Workday names for EIB uploads
# Both operations carry their inputs in this one type.
DATA_TYPE = "Submit_Payroll_Input_DataType"

# External entities and network access stay off: a WSDL is a downloaded file.
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True)


class SchemaError(Exception):
    """The WSDL is missing, unreadable, or not the Payroll service."""


@dataclass(frozen=True)
class DecimalLimit:
    total_digits: int
    fraction_digits: int


class PayrollSchema:
    def __init__(self, wsdl_path: str | Path):
        self.path = Path(wsdl_path)
        try:
            root = etree.parse(str(self.path), _PARSER).getroot()
        except (OSError, etree.XMLSyntaxError) as exc:
            raise SchemaError(f"Cannot read {self.path}: {exc}") from exc

        schema_el = root.find(f"{WSDL}types/{XS}schema")
        if schema_el is None:
            raise SchemaError(f"{self.path} has no embedded schema. Is it a WSDL?")
        self._schema_el = schema_el

        self.operations = {
            op.get("name")
            for port in root.findall(f"{WSDL}portType")
            for op in port.findall(f"{WSDL}operation")
        }
        if SUBMIT not in self.operations:
            raise SchemaError(f"{self.path} does not define {SUBMIT}. Use the Payroll WSDL.")

        try:
            self._validator = etree.XMLSchema(etree.ElementTree(copy.deepcopy(schema_el)))
        except etree.XMLSchemaParseError as exc:
            raise SchemaError(f"The schema in {self.path} did not compile: {exc}") from exc

        self.version = self._read_version()

    def _read_version(self) -> str:
        for attribute in self._schema_el.findall(f"{XS}attribute"):
            if attribute.get("name") == "version":
                version = attribute.get(f"{WD}fixed")
                if version:
                    return version
        raise SchemaError(f"{self.path} does not state a service version.")

    def _named(self, tag: str, name: str) -> etree._Element:
        for node in self._schema_el.findall(f"{XS}{tag}"):
            if node.get("name") == name:
                return node
        raise SchemaError(f"{self.path} has no {tag} named {name}.")

    def decimal_limit(self, element_name: str) -> DecimalLimit:
        """The totalDigits and fractionDigits the schema puts on a payroll input value."""
        data_type = self._named("complexType", DATA_TYPE)
        for element in data_type.iter(f"{XS}element"):
            if element.get("name") == element_name:
                total = element.find(f".//{XS}totalDigits")
                fraction = element.find(f".//{XS}fractionDigits")
                if total is None or fraction is None:
                    raise SchemaError(f"{element_name} has no digit limits in {self.path}.")
                return DecimalLimit(int(total.get("value")), int(fraction.get("value")))
        raise SchemaError(f"{DATA_TYPE} has no element named {element_name} in {self.path}.")

    def id_types(self, enumeration_name: str) -> list[str]:
        """The reference ID types Workday lists for one kind of reference.

        The XSD types these as plain strings, so a validator accepts any value.
        Workday records the real list in an annotation on the type.
        """
        simple_type = self._named("simpleType", enumeration_name)
        return [node.get("value") for node in simple_type.iter(f"{WD}enumeration")]

    def validate(self, request: etree._Element) -> list[str]:
        """Schema errors for one request element. An empty list means it is valid."""
        if self._validator.validate(request):
            return []
        return [f"line {entry.line}: {entry.message}" for entry in self._validator.error_log]
