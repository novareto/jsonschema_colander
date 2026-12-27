# jsonschema_colander

Colander schema from JSONSchema, usable by Deform.

```
pip install jsonschema_colander
```

If you come from a former version, read the
[changelog](https://github.com/Novareto/jsonschema_colander/blob/main/CHANGELOG.md).

```python
from jsonschema_colander.types import Object


json_schema = {
    "type": "object",
    "required": ["name"],
    "properties": {
        "name": {"type": "string", "title": "Name"},
        "size": {"type": "string", "enum": ["S", "M", "L"]},
    },
}

schema = Object.from_json(json_schema, name="")()
assert schema.deserialize({"name": "Shirt", "size": "M"}) == {
    "name": "Shirt", "size": "M"}
```

## Supported keywords

| Keyword | In the form |
| --- | --- |
| `enum` | Choices |
| `oneOf` with `const` and `title` | Choices with labels |
| `const` | Only choice, or a box that has to be checked if it is `true` |
| `uniqueItems` | Error on the repeated items |
| `readOnly` | Displayed, but not editable: [see below](#readonly-fields) |
| `anyOf` with `null` | Optional field |
| `type` with `null` | Optional field |
| `$ref` | Followed in `definitions` or `$defs`, unless it is recursive |
| `if`, `then`, `else`, `allOf`, `dependentSchemas`, `dependentRequired` | Rules checked between the fields, with the errors reported on the fields concerned |

Any other use of `anyOf` and `oneOf` raises a `NotImplementedError`, as a form
has a fixed structure.

In the rules, a field left blank is a missing one: it does not trigger any
condition. A condition on the items of an array applies to each item on its own.

## Readonly fields

What the browser submits for a `readOnly` field is ignored. Its value comes
from the data bound to the schema, or else from its default. If there is none,
the field is left out of the result:

```python
schema = Object.from_json(json_schema, name="")()
schema = schema.bind(data={"reference": "A-12"})
```

The configuration can make the field editable, for an administrator for
instance:

```python
Object.from_json(json_schema, name="", config={"reference": {"readonly": False}})
```

## Your own fields

A converter tells which class handles each type. Register yours in a new one,
and merge it with the default one:

```python
import colander
from jsonschema_colander.converter import Converter, converter
from jsonschema_colander.types import String


mine = Converter()


@mine.register("string")
class MyString(String):
    """Our strings know one more `format`."""

    validators = {
        **String.validators,
        "zipcode": [colander.Regex(r"^[0-9]{5}$", "Invalid zip code")],
    }


schema = (converter | mine).convert(json_schema, name="")()
```

When both converters have the same type, the right one wins. `|` returns a new
converter: what is registered later in the default one is not added to it.

`converter |= mine` changes the default converter itself, thus all the forms of
the application.
