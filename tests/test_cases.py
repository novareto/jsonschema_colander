"""Runs the cases of the `cases` folder: one JSON file is one form.

The ones of `json_schema_org/accepted` are run too. Their schemas are published
on json-schema.org, see their `source`, under the license of their folder.

To add a case, add a file. No python is needed:

    {
        "description": "What the form is about, and what is worth noting.",
        "schema": {...},
        "default": {...},
        "valid": [{"submitted": {...}, "result": {...}}],
        "invalid": [{"submitted": {...}, "errors": {"path.to.field": "..."}}]
    }

  - `default` is what the form displays when it is opened, without the fields
    that are empty.
  - `submitted` is what the browser sends: mostly strings, blank ones included.
  - `result` is what the application gets, written as JSON. It can be left out
    when it is the same as `submitted`.

The schemas of `json_schema_org/refused` cannot be a form. Instead of documents,
these files have the `error` that explains why.
"""
import colander
import datetime
import json
import jsonschema
import pathlib
import pytest
from jsonschema_colander.types import Object


def load(folder):
    """The content of the JSON files of a folder, by name."""
    return {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((pathlib.Path(__file__).parent / folder).glob("*.json"))
    }


PUBLISHED = load("json_schema_org/accepted")
REFUSED = load("json_schema_org/refused")
CASES = {**load("cases"), **PUBLISHED}


def documents(kind):
    """One test per document, named after its file and position."""
    return [
        pytest.param(case["schema"], document, id=f"{name}-{position}")
        for name, case in CASES.items()
        for position, document in enumerate(case[kind], start=1)
    ]


def make_form(schema):
    return Object.from_json(schema, name="")()


def as_json(value):
    """Writes the dates and times the way JSON does."""
    if isinstance(value, dict):
        return {name: as_json(item) for name, item in value.items()}
    if isinstance(value, list):
        return [as_json(item) for item in value]
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    return value


def without_empty(value):
    """Removes the fields that have nothing to display."""
    if isinstance(value, dict):
        items = {name: without_empty(item) for name, item in value.items()}
        return {
            name: item for name, item in items.items()
            if item is not colander.null and item not in ({}, [])
        }
    return value


@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_case_is_well_formed(case):
    """A typo in a file must not go unnoticed."""
    assert set(case) - {"source"} == {
        "description", "schema", "default", "valid", "invalid"}
    assert case["valid"] and case["invalid"]
    for document in case["valid"]:
        assert "submitted" in document
        assert set(document) <= {"submitted", "result"}
    for document in case["invalid"]:
        assert set(document) == {"submitted", "errors"}
    jsonschema.Draft202012Validator.check_schema(case["schema"])


@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_default(case):
    form = make_form(case["schema"])
    assert without_empty(form.serialize()) == case["default"]


@pytest.mark.parametrize("schema,document", documents("valid"))
def test_valid(schema, document):
    result = as_json(make_form(schema).deserialize(document["submitted"]))
    assert result == document.get("result", document["submitted"])

    # What the form accepts has to be valid for JSON Schema too. The only
    # exception is a condition on an unanswered question, which JSON Schema
    # considers as met: see `test_conditions.py`.
    jsonschema.validate(result, schema, jsonschema.Draft202012Validator)


@pytest.mark.parametrize("schema,document", documents("invalid"))
def test_invalid(schema, document):
    with pytest.raises(colander.Invalid) as exc:
        make_form(schema).deserialize(document["submitted"])
    assert exc.value.asdict() == document["errors"]


def test_no_file_is_lost():
    """Two files with the same name, or a folder that is not found."""
    assert PUBLISHED and REFUSED
    assert not set(load("cases")) & set(PUBLISHED)


@pytest.mark.parametrize("case", REFUSED.values(), ids=REFUSED)
def test_refused(case):
    """The schema is valid, but it cannot be a form: the error tells why."""
    assert set(case) == {"description", "source", "schema", "error"}
    jsonschema.Draft202012Validator.check_schema(case["schema"])
    with pytest.raises(NotImplementedError) as exc:
        make_form(case["schema"])
    assert str(exc.value) == case["error"]
