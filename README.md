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
