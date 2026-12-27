import pytest
import hamcrest
import colander
from jsonschema_colander.types import String


def test_string_config():
    field = String.from_json({
        "type": "string",
    }, config={
        '': {
            'validators': [colander.url]
        }
    })
    assert field.get_factory() == colander.String
    assert field.validators == [colander.url]


def test_string_format():
    field = String.from_json({
        "type": "string",
        "format": "email"
    }, required=True, name='test')
    assert field.get_factory() == colander.String


def test_email_format():
    field = String.from_json({
        "type": "string",
        "format": "email"
    }, required=True, name='test')
    assert field.get_factory() == colander.String


def test_date_format():
    field = String.from_json({
        "type": "string",
        "format": "date"
    }, name='test', required=True)
    assert field.get_factory() == colander.Date


def test_time_format():
    field = String.from_json({
        "type": "string",
        "format": "time"
    }, name='test', required=True)
    assert field.get_factory() == colander.Time


def test_datetime_format():
    field = String.from_json({
        "type": "string",
        "format": "date-time"
    }, name='test', required=True)
    assert field.get_factory() == colander.DateTime


def test_uuid_format():
     field = String.from_json({
         "format": "uuid",
         "type": "string"
     }, name='test', required=True)

     schema = field()
     schema.deserialize('3e4666bf-d5e5-4aa7-b8ce-cefe41c7568a')

     with pytest.raises(colander.Invalid) as exc:
         schema.deserialize('test')


def test_length():
    field = String.from_json({
        "type": "string",
        "minLength": 1,
        "maxLength": 5
    }, name='test', required=True)

    constraints = field.get_options()
    hamcrest.assert_that(constraints, hamcrest.has_entries({
        'validator': hamcrest.instance_of(colander.Length)
    }))

    assert field.required is True
    assert field.get_factory() == colander.String

    schema = field()
    schema.deserialize('admin')

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize('administrator')
    assert exc.value.asdict() == {'test': 'Longer than maximum length 5'}


@pytest.mark.parametrize('limits,valid,invalid', [
    ({"minLength": 3}, 'administrator', 'ad'),
    ({"maxLength": 5}, 'ad', 'administrator'),
])
def test_single_length(limits, valid, invalid):
    schema = String.from_json(
        {"type": "string", **limits}, name='test', required=True)()
    assert schema.deserialize(valid) == valid
    with pytest.raises(colander.Invalid):
        schema.deserialize(invalid)


def test_pattern():
    field = String.from_json({
        "type": "string",
        "pattern": "^The",
        "default": "The "
    }, name='test', required=True)

    constraints = field.get_options()
    hamcrest.assert_that(constraints, hamcrest.has_entries({
        'validator': hamcrest.instance_of(colander.Regex)
    }))

    assert field.required is True
    assert field.attributes['default']
    assert field.get_factory() == colander.String

    schema = field()
    schema.deserialize('The dagger')

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize('Dagger')
    assert exc.value.asdict() == {
        'test': 'String does not match expected pattern'
    }


def test_enum():
    field = String.from_json({
        "type": "string",
        "enum": ['foo', 'bar']
    }, name='test', required=True)

    assert field.required is True
    assert field.get_factory() == colander.String

    schema = field()
    assert schema.deserialize('foo') == 'foo'

    with pytest.raises(colander.Invalid) as exc:
        schema.deserialize('Dagger')
    assert exc.value.asdict() == {'test': '"Dagger" is not one of foo, bar'}


@pytest.mark.parametrize('format,valid,invalid', [
    ('date', '2024-01-31', '2024-02-01'),
    ('time', '10:30:00', '11:30:00'),
    ('date-time', '2024-01-31T10:30:00Z', '2024-01-31T11:30:00Z'),
])
def test_enum_with_format(format, valid, invalid):
    schema = String.from_json({
        "type": "string",
        "format": format,
        "enum": [valid]
    }, name='test', required=True)()

    schema.deserialize(valid)
    with pytest.raises(colander.Invalid):
        schema.deserialize(invalid)


def test_optional_enum():
    schema = String.from_json({
        "type": "string",
        "enum": ['foo', 'bar']
    }, name='test')()
    assert schema.deserialize('') is colander.drop


def test_unhandled_attribute():
    with pytest.raises(NotImplementedError) as exc:
        String.from_json({
            "type": "string",
            "unknown": ['foo', 'bar'],
            "pattern": "^f"
        }, name='test', required=True)

    assert str(exc.value) == (
        "Unsupported attributes: {'unknown'} for "
        "<class 'jsonschema_colander.types.String'>."
    )
