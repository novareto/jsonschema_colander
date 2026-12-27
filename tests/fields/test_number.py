import pytest
import hamcrest
import colander
import jsonschema_colander.validators
from jsonschema_colander.types import Number


def test_max():
    field = Number.from_json({
        "type": "integer",
        "maximum": 20
    }, name='test', required=True)

    constraints = field.get_options()
    hamcrest.assert_that(constraints, hamcrest.has_entries({
        'validator': hamcrest.instance_of(
            jsonschema_colander.validators.NumberRange
        )
    }))

    assert field.required is True
    assert field.get_factory() == colander.Integer
    schema = field()

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize(21)
    assert exc.value.asdict() == {
        'test': '21 is greater than maximum value 20'}

    assert schema.deserialize(12) == 12


def test_min():
    field = Number.from_json({
        "type": "number",
        "minimum": 2.99,
        "default": 5.0
    }, name='test', required=True)
    constraints = field.get_options()
    hamcrest.assert_that(constraints, hamcrest.has_entries({
        'validator': hamcrest.instance_of(
            jsonschema_colander.validators.NumberRange
        )
    }))
    assert field.required is True
    assert field.attributes['default']
    assert field.get_factory() == colander.Float

    schema = field()
    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize(2.10)
    assert exc.value.asdict() == {
        'test': '2.1 is less than minimum value 2.99'}

    assert schema.deserialize(12) == 12


def test_exclusive_minmax():

    field = Number.from_json({
        "type": "integer",
        "exclusiveMinimum": 2,
        "exclusiveMaximum": 15
    }, name='test', required=True)
    constraints = field.get_options()
    hamcrest.assert_that(constraints, hamcrest.has_entries({
        'validator': hamcrest.instance_of(
            jsonschema_colander.validators.NumberRange
        )
    }))
    assert field.required is True
    assert field.get_factory() == colander.Integer

    schema = field()
    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize(1)
    assert exc.value.asdict() == {
        'test': '1 is less than minimum value 2'}

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize(2)
    assert exc.value.asdict() == {
        'test': '2 is less than minimum value 2'}

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize(16)
    assert exc.value.asdict() == {
        'test': '16 is greater than maximum value 15'}

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize(15)
    assert exc.value.asdict() == {
        'test': '15 is greater than maximum value 15'}

    assert schema.deserialize(10) == 10


@pytest.mark.parametrize('type_', ['integer', 'number'])
def test_enum(type_):
    schema = Number.from_json({
        "type": type_,
        "enum": [1, 2]
    }, name='test', required=True)()

    # forms submit strings
    assert schema.deserialize('2') == 2
    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize('9')
    assert 'is not one of 1, 2' in exc.value.asdict()['test']


@pytest.mark.parametrize('type_', ['integer', 'number'])
def test_zero_default(type_):
    schema = Number.from_json({
        "type": type_,
        "default": 0
    }, name='test')()
    assert schema.default == 0
    assert schema.serialize() in ('0', '0.0')


def test_integer_is_not_truncated():
    schema = Number.from_json(
        {"type": "integer"}, name='test', required=True)()
    assert schema.deserialize('3') == 3
    assert schema.deserialize(3.0) == 3
    with pytest.raises(colander.Invalid):
        schema.deserialize(1.5)
