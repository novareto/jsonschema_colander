import pytest
import colander
from jsonschema_colander.types import Object, String


def test_object():

    field = Object.from_json({
        "type": "object",
    })
    factory = field.get_factory()
    assert factory == colander.Schema


    field = Object.from_json({
        "type": "object",
        "properties": {
            "fruits": {
                "type": "array",
                "items": {
                    "type": "string"
                }
            }
        }
    }, name='test', required=True)

    factory = field.get_factory()
    assert factory == colander.Schema


def test_ref_object():
    root_field = Object.from_json({
        "type": "object",
        "properties": {
            "name": {
                "title": "Name",
                "type": "string"
            },
            "address": {
                "$ref": "#/definitions/Address"
            },
            "devices": {
                "title": "Devices",
                "type": "array",
                "items": {
                    "$ref": "#/definitions/Device"
                }
            }
        },
        "required": [
            "name",
        ],
        "definitions": {
            "Address": {
                "title": "Address",
                "type": "object",
                "properties": {
                    "street": {
                        "title": "Street",
                        "type": "string"
                    },
                    "city": {
                        "title": "City",
                        "type": "string"
                    },
                    "phone": {
                        "title": "Phone",
                        "type": "string"
                    }
                },
                "required": [
                    "street",
                    "city",
                    "phone"
                ]
            },
            "Device": {
                "title": "Device",
                "type": "object",
                "properties": {
                    "kind": {
                        "title": "Kind",
                        "enum": [
                            "PC",
                            "Laptop"
                        ],
                        "type": "string"
                    }
                },
                "required": [
                    "kind"
                ]
            }
        }
    }, name='test', required=True)
    assert root_field.label == 'test'
    assert not root_field.description
    addr = root_field.fields['address']
    assert addr.label == 'Address'
    assert not addr.required

    schema = addr()
    schema.deserialize({
        'city': 'Boppelsen',
        'phone': '666',
        'street': 'A'
    })

    devices = root_field.fields['devices']
    assert devices.label == 'Devices'
    assert devices.name == 'devices'
    assert not devices.required


DEPENDENT = {
    "type": "object",
    "properties": {
        "card": {"type": "string"},
        "address": {"type": "string"},
        "phone": {"type": "string"},
    },
    "dependentRequired": {"card": ["address", "phone"]},
}


def test_dependent_required():
    schema = Object.from_json(DEPENDENT, name='')()

    full = {"card": "1", "address": "A", "phone": "2"}
    assert schema.deserialize(full) == full
    assert schema.deserialize({"address": "A"}) == {"address": "A"}
    # an empty input does not trigger the rule
    assert schema.deserialize({"card": ""}) == {}

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize({"card": "1", "address": ""})
    assert exc.value.asdict() == {
        "address": "Required", "phone": "Required"}


def test_dependent_required_nested():
    schema = Object.from_json({
        "type": "object",
        "properties": {"payment": DEPENDENT}
    }, name='')()
    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize({"payment": {"card": "1", "phone": "2"}})
    assert exc.value.asdict() == {"payment.address": "Required"}


def test_dependent_required_excluded_field():
    schema = Object.from_json(
        DEPENDENT, name='', config={"": {"exclude": ["phone"]}})()
    schema.deserialize({"card": "1", "address": "A"})


def test_dependent_required_ignored_by_subclass():
    """A subclass can enforce the keyword in its own way."""

    class Custom(Object):
        ignore = Object.ignore | {"dependentRequired"}

    schema = Custom.from_json(DEPENDENT, name='')()
    assert schema.deserialize({"card": "1"}) == {"card": "1"}


PERSON = {
    "type": "object",
    "properties": {
        "partner": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer"},
                "resident": {"type": "boolean"},
            },
            "required": ["name"],
        }
    },
}


def test_optional_object_left_blank():
    schema = Object.from_json(PERSON, name='')()

    # what a form submits when nothing is filled in
    blank = {"partner": {"name": "", "age": "", "resident": "false"}}
    assert schema.deserialize(blank) == {}

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize({"partner": {"name": "", "age": "3"}})
    assert exc.value.asdict() == {"partner.name": "Required"}


def test_required_object_left_blank():
    schema = Object.from_json({**PERSON, "required": ["partner"]}, name='')()
    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize({"partner": {"name": ""}})
    assert exc.value.asdict() == {"partner.name": "Required"}


def test_blank_form():
    """The form itself is not an optional object."""
    schema = Object.from_json(PERSON["properties"]["partner"], name='')()
    with pytest.raises(colander.Invalid):
        schema.deserialize({"name": ""})


def test_ref_siblings_and_chain():
    field = Object.from_json({
        "type": "object",
        "properties": {
            "home": {"$ref": "#/definitions/Address", "title": "Home"},
            "work": {"$ref": "#/definitions/Address"},
        },
        "definitions": {
            "Address": {"$ref": "#/definitions/Text"},
            "Text": {"type": "string", "title": "Text"},
        }
    }, name='')
    assert field.fields["home"].label == "Home"
    assert field.fields["work"].label == "Text"


def test_unknown_ref():
    with pytest.raises(NotImplementedError) as exc:
        Object.from_json({
            "type": "object",
            "properties": {"a": {"$ref": "#/definitions/B"}},
            "definitions": {"A": {"type": "string"}}
        }, name='')
    assert str(exc.value) == "Unknown reference: #/definitions/B."


TREE = {
    "type": "object",
    "properties": {"root": {"$ref": "#/definitions/Node"}},
    "definitions": {
        "Node": {
            "type": "object",
            "properties": {
                "label": {"type": "string"},
                "children": {
                    "type": "array",
                    "items": {"$ref": "#/definitions/Node"}
                }
            }
        }
    }
}


def test_recursive_ref():
    with pytest.raises(NotImplementedError) as exc:
        Object.from_json(TREE, name='')
    assert str(exc.value) == "Recursive reference: #/definitions/Node."

    # excluding the recursive field makes the form finite
    config = {"root": {"exclude": ["children"]}}
    schema = Object.from_json(TREE, name='', config=config)()
    assert [child.name for child in schema["root"]] == ["label"]


def test_type_name():
    """Templates recognize the objects by the name of their type."""
    schema = Object.from_json(PERSON, name='')()
    assert type(schema.typ).__name__ == "Mapping"
    assert type(schema["partner"].typ).__name__ == "Mapping"


def test_subclass_refuses_blank_objects():

    class Strict(Object):
        can_be_blank = False

        def set_fields(self, properties, requirements):
            self.fields = {
                name: Strict.from_json(definition, name=name, parent=self)
                if definition["type"] == "object"
                else String.from_json(definition, name=name, parent=self)
                for name, definition in properties.items()
            }

    schema = Strict.from_json({
        "type": "object",
        "properties": {
            "step": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
            }
        }
    }, name='')()
    assert schema.typ.optional is False
    assert schema["step"].typ.optional is False


@pytest.mark.parametrize("boolean", [True, False])
@pytest.mark.parametrize("definition", [
    lambda boolean: boolean,
    lambda boolean: {"$ref": "#/$defs/anything"},
], ids=["direct", "ref"])
def test_field_defined_by_a_boolean(definition, boolean):
    with pytest.raises(NotImplementedError) as exc:
        Object.from_json({
            "type": "object",
            "properties": {"address": {
                "type": "object",
                "properties": {"city": definition(boolean)},
            }},
            "$defs": {"anything": boolean},
        }, name="")
    assert str(exc.value) == (
        "'address.city' is defined by a boolean: a form needs a type.")


@pytest.mark.parametrize("reference", [
    "https://example.com/address",  # another document
    "address.json#/$defs/address",
    "#address",  # an `$anchor`
])
def test_reference_to_something_else(reference):
    """The definition of the same name must not be used instead."""
    with pytest.raises(NotImplementedError) as exc:
        Object.from_json({
            "type": "object",
            "properties": {"home": {"$ref": reference}},
            "$defs": {"address": {"type": "string"}},
        }, name="")
    assert str(exc.value).startswith(f"Unsupported reference: {reference}. ")
