import pytest
import colander
from jsonschema_colander.types import Array, Object


def test_array_without_items():

    field = Array.from_json({
        "type": "array",
    }, name='test', required=True)

    with pytest.raises(NotImplementedError) as exc:
        field.get_factory()

    assert str(exc.value) == (
        "Unsupported array type : 'items' attribute required.")


def test_simple_array():

    field = Array.from_json({
        "type": "array",
        "items": {
            "type": "number"
        }
    }, name='test', required=True)

    factory = field.get_factory()
    assert factory == colander.SequenceSchema


def test_array_length():

    field = Array.from_json({
        "type": "array",
        "minItems": 2,
        "maxItems": 3,
        "items": {
            "type": "number"
        }
    }, name='test', required=True)

    schema = field()
    schema.deserialize([1, 2, 3])

    with pytest.raises(colander.Invalid):
        schema.deserialize([1, 4, 5, 9])


def test_complex_array():

    field = Array.from_json({
        "type": "array",
        "default": [[1]],
        "items": {
            "type": "array",
            "items": {
                "type": "number"
            }
        }
    }, name='test')

    field.get_factory() == 1
    schema = field()
    schema.deserialize()


def test_complex_array_of_objects():

    field = Array.from_json({
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "creation-date": {
                    "type": "string",
                    "format": "date"
                },
                "files": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "format": "binary",
                        "contentMediaType": [
                            ".pdf",
                            ".jpg",
                            ".png"
                        ]
                    }
                }
            }
        }
    }, name='test', required=True)

    factory = field.get_factory()
    assert factory == colander.SequenceSchema
    schema = field()
    schema.deserialize([{
        "creation-date": '2022-08-24',
        "files": []
    }])


def test_files_array():
    field = Array.from_json( {
        "type": "array",
        "items": {
            "type": "string",
            "format": "binary",
            "contentMediaType": [
                "image/gif",
                ".jpg",
                ".png"
            ]
        },
        "title": "Some images."
    }, name='test', required=True)

    schema = field()
    schema.deserialize([])


@pytest.mark.parametrize('type_,choices,valid,invalid', [
    ('string', ['foo', 'bar'], ['foo'], ['foo', 'baz']),
    ('integer', [1, 2], ['1', '2'], ['1', '9']),
])
def test_array_of_enum(type_, choices, valid, invalid):
    schema = Array.from_json({
        "type": "array",
        "items": {"type": type_, "enum": choices}
    }, name='test', required=True)()

    assert schema.deserialize(valid) == valid
    assert schema.deserialize([]) == []
    with pytest.raises(colander.Invalid):
        schema.deserialize(invalid)


def test_array_max_len():
    schema = Array.from_json({
        "type": "array",
        "minItems": 1,
        "maxItems": 3,
        "items": {"type": "string"}
    }, name='test')()
    assert (schema.min_len, schema.max_len) == (1, 3)


def test_array_items_config():
    """Each array has its own configuration for its items."""
    items = {
        "type": "object",
        "properties": {"a": {"type": "string"}, "b": {"type": "string"}}
    }
    schema = Object.from_json({
        "type": "object",
        "properties": {
            "first": {"type": "array", "items": items},
            "second": {"type": "array", "items": items},
        }
    }, name='', config={"first.items": {"exclude": ["a"]}})()

    def names(array):
        return [child.name for child in schema[array].children[0]]

    assert names("first") == ["b"]
    assert names("second") == ["a", "b"]


def test_readonly_array_items():
    """The value of a readonly item cannot be found by its path."""
    schema = Object.from_json({
        "type": "object",
        "properties": {
            "rows": {"type": "array", "items": {
                "type": "object", "properties": {"a": {"type": "string"}}
            }}
        }
    }, name='', config={"readonly": True})()
    schema = schema.bind(data={"rows": [{"a": "1"}]})
    assert schema.deserialize({"rows": [{}]}) == {"rows": [{"a": None}]}


@pytest.mark.parametrize('limits,valid,invalid', [
    ({"minItems": 2}, ['a', 'b', 'c'], ['a']),
    ({"maxItems": 2}, ['a'], ['a', 'b', 'c']),
])
def test_array_single_length(limits, valid, invalid):
    schema = Array.from_json({
        "type": "array", "items": {"type": "string"}, **limits
    }, name='test', required=True)()
    assert schema.deserialize(valid) == valid
    with pytest.raises(colander.Invalid):
        schema.deserialize(invalid)


def test_items_defined_by_a_boolean():
    with pytest.raises(NotImplementedError) as exc:
        Array.from_json({"type": "array", "items": True}, name="names")
    assert str(exc.value) == (
        "'names.items' is defined by a boolean: a form needs a type.")


def test_items_without_a_type():
    with pytest.raises(NotImplementedError) as exc:
        Array.from_json(
            {"type": "array", "items": {"title": "Name"}}, name="names")
    assert str(exc.value) == "Undefined type for the items of names"
