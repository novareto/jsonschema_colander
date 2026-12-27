"""Rendering of the forms. These tests only run when deform is installed.
"""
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
