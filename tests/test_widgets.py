"""Rendering of the forms. These tests only run when deform is installed.
"""
import datetime
import pytest
from jsonschema_colander.types import Object

deform = pytest.importorskip("deform")


def render(definition, value, required=()):
    schema = Object.from_json({
        "type": "object",
        "properties": {"field": definition},
        "required": list(required),
    }, name='')()
    return deform.Form(schema).render({"field": value})


@pytest.mark.parametrize('type_,selected', [
    ('integer', '2'), ('number', '2.0'),
])
def test_number_enum_is_a_select(type_, selected):
    html = render({"type": type_, "enum": [1, 2]}, 2)
    assert '<select' in html
    option = html[:html.index('>2</option>')].rsplit('<option', 1)[1]
    assert f'value="{selected}"' in option
    assert 'selected' in option


def test_labelled_choices():
    html = render({
        "type": "string", "oneOf": [{"const": "de", "title": "Germany"}]
    }, "de")
    assert '>Germany</option>' in html


@pytest.mark.parametrize('required,blank', [((), True), (("field",), False)])
def test_blank_option(required, blank):
    """Only an optional field can be left empty."""
    html = render({"type": "string", "enum": ["a", "b"]}, "a", required)
    assert ('value=""' in html) is blank


# What a form needs to edit a value.
CONTROLS = (
    '<select', 'type="text"', 'type="checkbox"', 'deform-seq-add'
)


@pytest.mark.parametrize('definition,value,shown', [
    ({"type": "string"}, "Kim", "Kim"),
    ({"type": "integer"}, 42, "42"),
    ({"type": "string", "enum": ["Kim", "Lee"]}, "Kim", "Kim"),
    ({"type": "boolean"}, True, "True"),
    (
        {"type": "object", "properties": {"a": {"type": "string"}}},
        {"a": "Kim"}, "Kim"
    ),
    ({"type": "array", "items": {"type": "string"}}, ["Kim"], "Kim"),
    (
        {"type": "array", "items": {"type": "string", "enum": ["Kim"]}},
        ["Kim"], "Kim"
    ),
], ids=['text', 'number', 'select', 'checkbox', 'object', 'array', 'checkboxes'])
def test_readonly(definition, value, shown):
    """The value is displayed, without any way to edit it."""
    editable = render(definition, value)
    assert any(control in editable for control in CONTROLS)

    html = render({**definition, "readOnly": True}, value)
    assert not any(control in html for control in CONTROLS)
    assert shown in html


def test_readonly_submission():
    """The whole cycle: a readonly field is not in the submitted data."""
    schema = Object.from_json({
        "type": "object",
        "properties": {
            "reference": {"type": "string", "readOnly": True},
            "since": {"type": "string", "format": "date", "readOnly": True},
            "people": {
                "type": "array", "readOnly": True, "items": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}},
                    "required": ["name"]
                }
            },
            "comment": {"type": "string"},
        },
        "required": ["reference", "since", "people"],
    }, name='')()
    data = {
        "reference": "A-12", "since": datetime.date(2024, 1, 31),
        "people": [{"name": "Kim"}]
    }
    form = deform.Form(schema.bind(data=data))
    assert form.validate([("comment", "ok")]) == {**data, "comment": "ok"}
