"""The `readOnly` keyword: the field is displayed, but the browser cannot
change its value.
"""
import colander
import pytest
from jsonschema_colander.types import Object


SCHEMA = {
    "type": "object",
    "properties": {
        "reference": {"type": "string", "readOnly": True},
        "status": {"type": "string", "readOnly": True, "default": "draft"},
        "owner": {
            "type": "object",
            "readOnly": True,
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
        "tags": {
            "type": "array", "readOnly": True, "items": {"type": "string"}
        },
        "comment": {"type": "string"},
    },
    "required": ["reference"],
}

FORGED = {
    "reference": "forged", "status": "forged", "owner": {"name": "forged"},
    "tags": ["forged"], "comment": "ok"
}


def test_value_comes_from_the_data():
    data = {
        "reference": "A-12", "status": "sent", "owner": {"name": "Kim"},
        "tags": ["a", "b"], "comment": "old"
    }
    schema = Object.from_json(SCHEMA, name='')().bind(data=data)
    expected = {**data, "comment": "ok"}

    assert schema.deserialize(FORGED) == expected
    # a readonly field is usually not submitted at all
    assert schema.deserialize({"comment": "ok"}) == expected


@pytest.mark.parametrize('namespace', [{}, {"data": {"comment": "old"}}])
def test_without_a_value(namespace):
    """The default is used. Otherwise, the field is left out."""
    schema = Object.from_json(SCHEMA, name='')().bind(**namespace)
    assert schema.deserialize(FORGED) == {"status": "draft", "comment": "ok"}


def test_config_makes_it_editable():
    schema = Object.from_json(
        SCHEMA, name='', config={"reference": {"readonly": False}})()
    schema = schema.bind()
    assert schema.deserialize({"reference": "B-1"}) == {
        "reference": "B-1", "status": "draft"}
    # it is a normal field again, thus required
    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize({"reference": ""})
    assert exc.value.asdict() == {"reference": "Required"}


def test_not_readonly():
    schema = Object.from_json({
        "type": "object",
        "properties": {"a": {"type": "string", "readOnly": False}}
    }, name='')()
    assert schema.deserialize({"a": "1"}) == {"a": "1"}
