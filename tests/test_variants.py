"""`anyOf`, `oneOf` and lists of types.
"""
import colander
import pytest
from jsonschema_colander.types import Array, Number, Object, String


NULL = {"type": "null"}


def make_field(definition, **params):
    return Object.from_json({
        "type": "object",
        "properties": {"field": definition},
        "required": ["field"],
        **params
    }, name='').fields["field"]


@pytest.mark.parametrize('definition', [
    {"type": ["string", "null"]},
    {"anyOf": [{"type": "string"}, NULL]},
    {"oneOf": [NULL, {"type": "string"}]},
    {"anyOf": [{"$ref": "#/$defs/Text"}, NULL]},
    {"$ref": "#/$defs/NullableText"},
])
def test_nullable(definition):
    """Something or null: the field can be left blank, even if required."""
    field = make_field(
        {**definition, "title": "Title", "default": None},
        **{"$defs": {
            "Text": {"type": "string"},
            "NullableText": {"type": ["string", "null"]},
        }}
    )
    assert isinstance(field, String)
    assert field.label == "Title"
    assert field.required is False
    assert "default" not in field.attributes


@pytest.mark.parametrize('definition', [
    {"anyOf": [{"type": "string"}, {"type": "integer"}]},
    {"oneOf": [{"type": "string"}, {"type": "integer"}, NULL]},
    {"type": ["string", "integer"]},
    {"type": "string", "anyOf": [{"minLength": 1}, {"pattern": "^a"}]},
    {"type": "string", "oneOf": [{"minLength": 1}, {"pattern": "^a"}]},
])
def test_several_structures(definition):
    with pytest.raises(NotImplementedError):
        make_field(definition)


def test_any_of_on_the_form():
    with pytest.raises(NotImplementedError) as exc:
        Object.from_json({
            "type": "object",
            "properties": {"a": {"type": "string"}},
            "anyOf": [{"required": ["a"]}, {"required": ["b"]}],
        }, name='')
    assert "a form cannot have several structures" in str(exc.value)


def test_labelled_choices():
    field = String.from_json({
        "type": "string",
        "oneOf": [{"const": "de", "title": "Germany"}, {"const": "fr"}]
    }, name='test', required=True)

    # without a title, the value is its own label
    assert field.attributes["choices"] == [("de", "Germany"), ("fr", "fr")]

    schema = field()
    assert schema.deserialize("de") == "de"
    with pytest.raises(colander.Invalid):
        schema.deserialize("Germany")


def test_labelled_numbers():
    schema = Number.from_json({
        "type": "integer",
        "oneOf": [{"const": 1, "title": "One"}, {"const": 2, "title": "Two"}]
    }, name='test', required=True)()
    assert schema.deserialize("2") == 2
    with pytest.raises(colander.Invalid):
        schema.deserialize("3")


def test_labelled_items():
    schema = Array.from_json({
        "type": "array",
        "items": {"type": "string", "oneOf": [{"const": "a", "title": "A"}]}
    }, name='test', required=True)()
    assert schema.deserialize(["a"]) == ["a"]
    with pytest.raises(colander.Invalid):
        schema.deserialize(["b"])
