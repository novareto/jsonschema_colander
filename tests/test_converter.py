import subprocess
import sys

import pytest
from jsonschema_colander.converter import Converter, converter
from jsonschema_colander.types import Array, Object, String


# A string at each level: in the form, in an object, and in a list of objects.
NESTED = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "address": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
        },
        "phones": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"number": {"type": "string"}},
            },
        },
    },
}


class MyString(String):
    pass


@pytest.fixture
def mine():
    return Converter({"string": MyString})


def string_classes(form):
    """The class of the strings of NESTED, at each level.
    """
    return [
        type(form.fields["name"]),
        type(form.fields["address"].fields["city"]),
        type(form.fields["phones"].subfield.fields["number"]),
    ]


def test_register():
    registry = Converter()
    assert registry.register("string")(MyString) is MyString
    assert registry.lookup("string") is MyString


def test_unknown_type():
    with pytest.raises(NotImplementedError, match="Unsupported type: money."):
        converter.lookup("money")


def test_never_empty():
    # In another process: the types are already imported in this one.
    subprocess.run([sys.executable, "-c", (
        "from jsonschema_colander.converter import converter;"
        "converter.lookup('object')"
    )], check=True)


def test_or(mine):
    merged = converter | mine
    assert type(merged) is Converter
    assert merged.lookup("string") is MyString
    assert merged.lookup("object") is converter.lookup("object")


def test_or_keeps_the_operands(mine):
    before = dict(converter)
    merged = converter | mine
    merged.register("integer")(MyString)
    assert converter == before
    assert mine == {"string": MyString}


def test_or_right_wins(mine):
    assert (mine | {"string": String}).lookup("string") is String
    assert ({"string": String} | mine)["string"] is MyString


def test_or_subclass(mine):

    class Fields(Converter):
        pass

    assert type(Fields() | mine) is Fields


def test_ior(mine):
    registry = mine
    registry |= {"string": String, "array": Array}
    assert registry is mine
    assert mine == {"string": String, "array": Array}


def test_wrong_type(mine):
    with pytest.raises(TypeError):
        mine | 3
    with pytest.raises(TypeError):
        mine |= 3


def test_convert_uses_the_registry_at_all_levels(mine):
    form = (converter | mine).convert(NESTED, name="")
    assert string_classes(form) == [MyString] * 3

    # The other forms are not changed.
    default = converter.lookup("string")
    form = converter.lookup("object").from_json(NESTED, name="")
    assert string_classes(form) == [default] * 3


def test_convert_options(mine):
    form = (converter | mine).convert(
        NESTED, name="person", config={"person": {"include": ["name"]}})
    assert form.name == "person"
    assert list(form.fields) == ["name"]


def test_convert_nullable():
    form = converter.convert(
        {"type": ["string", "null"], "title": "Name"}, name="name")
    assert isinstance(form, String)
    assert form.label == "Name"


def test_empty_registry():
    """The children are not looked up elsewhere."""
    with pytest.raises(NotImplementedError, match="Unsupported type: string"):
        Converter({"object": Object, "array": Array}).convert(NESTED, name="")
    with pytest.raises(NotImplementedError, match="Unsupported type: string"):
        Object.from_json(NESTED, name="", converter=Converter())


def test_convert_without_a_type():
    with pytest.raises(NotImplementedError, match="Unsupported type: undefined"):
        converter.convert({"properties": {}}, name="")
