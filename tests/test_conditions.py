"""Rules between the fields of a form.
"""
import colander
import pytest
import subprocess
import sys
from jsonschema_colander.conditions import Conditions
from jsonschema_colander.types import Object


STRING = {"type": "string"}


def make_schema(properties, **rules):
    return Object.from_json(
        {"type": "object", "properties": properties, **rules}, name='')()


def get_errors(schema, data):
    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize(data)
    return exc.value.asdict()


# "married" requires the name of the partner
MARRIED = {
    "if": {"properties": {"status": {"const": "married"}}},
    "then": {"required": ["partner"]},
}


@pytest.mark.parametrize('rules', [
    MARRIED,
    {"allOf": [MARRIED]},
    {"dependentSchemas": {"status": {"allOf": [MARRIED]}}},
], ids=['if', 'allOf', 'dependentSchemas'])
def test_conditionally_required(rules):
    schema = make_schema({"status": STRING, "partner": STRING}, **rules)

    for valid in (
            {"status": "single"},
            {"status": "married", "partner": "Kim"},
    ):
        assert schema.deserialize(valid) == valid

    # a blank input is not an answer
    for blank in ({}, {"partner": " "}):
        assert get_errors(schema, {"status": "married", **blank}) == {
            "partner": "Required"}


def test_unanswered_question_triggers_nothing():
    """In JSON Schema, the condition would be true."""
    schema = make_schema({"status": STRING, "partner": STRING}, **MARRIED)
    assert schema.deserialize({}) == {}
    assert schema.deserialize({"status": ""}) == {}


def test_else():
    schema = make_schema(
        {"status": STRING, "partner": STRING},
        **MARRIED, **{"else": {"properties": {"partner": {"maxLength": 0}}}}
    )
    assert schema.deserialize({"status": "single"}) == {"status": "single"}
    assert get_errors(schema, {"status": "single", "partner": "Kim"}) == {
        "partner": "Longer than maximum length 0"}


def test_minimum_length_means_required():
    schema = make_schema(
        {"a": STRING, "b": STRING, "c": {"type": "array", "items": STRING}},
        **{
            "if": {"properties": {"a": {"const": "x"}}},
            "then": {"properties": {
                "b": {"minLength": 2}, "c": {"minItems": 2}
            }},
        }
    )
    assert get_errors(schema, {"a": "x", "b": "", "c": []}) == {
        "b": "Required", "c": "Required"}
    assert get_errors(schema, {"a": "x", "b": "1", "c": ["1"]}) == {
        "b": "Shorter than minimum length 2",
        "c": "Shorter than minimum length 2"}


def test_condition_on_checkboxes():
    schema = make_schema(
        {
            "hobbies": {
                "type": "array",
                "items": {"type": "string", "enum": ["music", "other"]}
            },
            "details": STRING
        },
        **{
            "if": {"properties": {"hobbies": {"contains": {"const": "other"}}}},
            "then": {"required": ["details"]},
        }
    )
    assert schema.deserialize({"hobbies": ["music"]}) == {"hobbies": ["music"]}
    assert schema.deserialize({"hobbies": []}) == {"hobbies": []}
    assert get_errors(schema, {"hobbies": ["music", "other"]}) == {
        "details": "Required"}


def test_typed_values():
    """The rules are written with JSON values, the fields hold python ones."""
    schema = make_schema(
        {
            "children": {"type": "integer"},
            "since": {"type": "string", "format": "date"},
            "details": STRING
        },
        allOf=[
            {"if": {"properties": {"children": {"minimum": 3}}},
             "then": {"required": ["details"]}},
            {"if": {"properties": {"since": {"const": "2024-01-31"}}},
             "then": {"required": ["details"]}},
        ]
    )
    schema.deserialize({"children": "2", "since": "2024-02-01"})
    assert get_errors(schema, {"children": "3"}) == {"details": "Required"}
    assert get_errors(schema, {"since": "2024-01-31"}) == {
        "details": "Required"}


def test_rule_applies_to_each_row():
    schema = make_schema(
        {"rows": {"type": "array", "items": {
            "type": "object",
            "properties": {"kind": STRING, "details": STRING}
        }}},
        **{
            "if": {"properties": {"rows": {"items": {
                "properties": {"kind": {"const": "other"}}
            }}}},
            "then": {"properties": {"rows": {"items": {
                "required": ["details"]
            }}}},
        }
    )
    valid = {"rows": [{"kind": "a"}, {"kind": "other", "details": "x"}]}
    assert schema.deserialize(valid) == valid
    assert get_errors(schema, {"rows": [{"kind": "a"}, {"kind": "other"}]}) == {
        "rows.1.details": "Required"}


def test_nested_object():
    address = {"type": "object", "properties": {"city": STRING}}
    schema = make_schema(
        {"moved": STRING, "address": address},
        **{
            "if": {"properties": {"moved": {"const": "yes"}}},
            "then": {"properties": {"address": {"required": ["city"]}}},
        }
    )
    assert get_errors(schema, {"moved": "yes", "address": {"city": ""}}) == {
        "address.city": "Required"}


def test_all_errors_are_reported_at_once():
    schema = make_schema(
        {
            "status": STRING, "partner": STRING,
            "email": {"type": "string", "format": "email"}
        },
        required=["email"], **MARRIED
    )
    assert get_errors(schema, {"status": "married", "email": "nope"}) == {
        "partner": "Required", "email": "Invalid email address"}

    # a field that already has an error keeps it
    schema = make_schema(
        {"status": STRING, "partner": {**STRING, "maxLength": 2}}, **MARRIED)
    assert get_errors(schema, {"status": "married", "partner": "Kim"}) == {
        "partner": "Longer than maximum length 2"}


def test_reference_in_a_rule():
    schema = make_schema(
        {"a": STRING, "b": STRING},
        allOf=[{"$ref": "#/definitions/NeedsB"}],
        definitions={"NeedsB": {"required": ["b"]}}
    )
    assert get_errors(schema, {"a": "1"}) == {"b": "Required"}


def test_empty_rules():
    schema = make_schema({"a": STRING}, allOf=[], dependentSchemas={})
    assert schema.typ.conditions is None


def test_rules_ignored_by_subclass():
    """A subclass can enforce the keywords in its own way."""

    class Custom(Object):
        ignore = Object.ignore | {"if", "then"}

    schema = Custom.from_json({
        "type": "object", "properties": {"status": STRING}, **MARRIED
    }, name='')()
    assert schema.typ.conditions is None


def test_jsonschema_is_only_loaded_when_needed():
    """It is slow to load. A new process is needed to observe the imports."""
    script = """
import sys
from jsonschema_colander.types import Object

form = {"type": "object", "properties": {"a": {"type": "string"}}}
Object.from_json(form, name="")()
assert "jsonschema" not in sys.modules

Object.from_json({**form, "allOf": [{"required": ["a"]}]}, name="")()
assert "jsonschema" in sys.modules
"""
    subprocess.run([sys.executable, "-c", script], check=True)


def test_invalid_row_does_not_hide_the_other_rows():
    schema = make_schema(
        {"rows": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "kind": STRING, "details": STRING, "count": {"type": "integer"}
            }
        }}},
        **{
            "if": {"properties": {"rows": {"items": {
                "properties": {"kind": {"const": "other"}}
            }}}},
            "then": {"properties": {"rows": {"items": {
                "required": ["details"]
            }}}},
        }
    )
    rows = [{"kind": "a", "count": "x"}, {"kind": "other"}]
    assert get_errors(schema, {"rows": rows}) == {
        "rows.0.count": '"x" is not a number',
        "rows.1.details": "Required"}


def test_unchecked_box_is_an_answer():
    """Even when another field is invalid, or everything else is blank."""
    schema = make_schema(
        {
            "agree": {"type": "boolean"}, "reason": STRING,
            "count": {"type": "integer"}
        },
        **{
            "if": {"properties": {"agree": {"const": False}}},
            "then": {"required": ["reason"]},
        }
    )
    assert get_errors(schema, {"agree": "false", "count": "x"}) == {
        "reason": "Required", "count": '"x" is not a number'}

    schema = make_schema(
        {"agree": {"type": "boolean"}, "reason": STRING, "name": STRING},
        required=["name"],
        **{
            "if": {"properties": {"agree": {"const": False}}},
            "then": {"required": ["reason"]},
        }
    )
    assert get_errors(schema, {"agree": "false", "name": ""}) == {
        "reason": "Required", "name": "Required"}


def test_custom_message():

    class GermanConditions(Conditions):
        required_message = "Pflichtangabe"

    class GermanObject(Object):
        conditions_class = GermanConditions

    schema = GermanObject.from_json({
        "type": "object",
        "properties": {"status": STRING, "partner": STRING},
        **MARRIED
    }, name='')()
    assert get_errors(schema, {"status": "married"}) == {
        "partner": "Pflichtangabe"}


IS_MARRIED = MARRIED["if"]


@pytest.mark.parametrize('rules, refused, accepted', [
    # `false` refuses everything, and `true` accepts everything
    ({"if": IS_MARRIED, "then": False}, "married", "single"),
    ({"if": IS_MARRIED, "else": False}, "single", "married"),
    ({"if": IS_MARRIED, "then": True, "else": False}, "single", "married"),
], ids=['then', 'else', 'true'])
@pytest.mark.parametrize('nested', [False, True], ids=['root', 'allOf'])
def test_boolean_consequence(rules, refused, accepted, nested):
    schema = make_schema(
        {"status": STRING}, **({"allOf": [rules]} if nested else rules))
    # Without the submitted data, which `jsonschema` puts in its own message
    assert get_errors(schema, {"status": refused}) == {"": "Invalid value"}
    assert schema.deserialize({"status": accepted}) == {"status": accepted}


@pytest.mark.parametrize('condition, required', [
    (True, "partner"),
    ({}, "partner"),  # the same as true
    (False, "status"),
])
def test_boolean_condition(condition, required):
    schema = make_schema({"status": STRING, "partner": STRING}, **{
        "if": condition,
        "then": {"required": ["partner"]},
        "else": {"required": ["status"]},
    })
    assert get_errors(schema, {}) == {required: "Required"}
