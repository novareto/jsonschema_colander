"""Rules between the fields of an object: "if A is X, then B is required".

JSON Schema writes them with `if/then/else`, `allOf`, `dependentSchemas` and
`dependentRequired`. They do not change the structure of the form. They are
checked once the fields are deserialized, and the errors are reported on the
fields concerned.

The rules are evaluated by the `jsonschema` library. However, a form is not
quite a JSON document, so the rules are first adapted by `prepare`:

  - A blank input is submitted as an empty string or list, where a JSON
    document would simply not have the key. See `to_json`.

  - In JSON Schema, `if A is X` is true when A is absent. In a form, an
    unanswered question must not trigger anything. See `prepare_condition`.

  - A rule on the items of an array applies to each matching item, on its own.
    See `apply_to_each_item`.
"""
import datetime
from collections.abc import Iterator, Sequence
from typing import TYPE_CHECKING, Any

import colander

from .aliases import JSONSchema, JSONValue

if TYPE_CHECKING:
    from jsonschema import ValidationError  # slow: see `Conditions`


# A rule is a dict, or a boolean: `true` accepts everything, `false` nothing.
Rule = dict[str, Any] | bool

# The way to a field, by the names of the fields and the positions of the rows.
ErrorPath = Sequence[str | int]


KEYWORDS = frozenset((
    'allOf', 'if', 'then', 'else', 'dependentSchemas', 'dependentRequired'
))

# Messages already translated by colander, by JSON Schema keyword.
LENGTH_MESSAGES = {
    'minLength': ('Shorter than minimum length ${min}', 'min'),
    'minItems': ('Shorter than minimum length ${min}', 'min'),
    'maxLength': ('Longer than maximum length ${max}', 'max'),
    'maxItems': ('Longer than maximum length ${max}', 'max'),
}


# Adapting the rules
# ------------------

def prepare(rule: Rule) -> Rule:
    """Adapts a rule, and the ones it contains, to the needs of a form.
    """
    if not isinstance(rule, dict):
        return rule  # `true` and `false` are valid schemas

    if 'if' in rule:
        rule = apply_to_each_item(rule)

    prepared = dict(rule)
    for keyword in ('then', 'else', 'items'):
        if keyword in rule:
            prepared[keyword] = prepare(rule[keyword])
    for keyword in ('properties', 'dependentSchemas'):
        if keyword in rule:
            prepared[keyword] = {
                name: prepare(subrule)
                for name, subrule in rule[keyword].items()
            }
    if 'allOf' in rule:
        prepared['allOf'] = [prepare(subrule) for subrule in rule['allOf']]
    if 'if' in rule:
        prepared['if'] = prepare_condition(rule['if'])

    # Blank inputs are removed from the data, although "" and [] would have
    # been refused by a minimum length: the field is in fact required.
    not_blank = [
        name for name, subrule in rule.get('properties', {}).items()
        if isinstance(subrule, dict)
        and (subrule.get('minLength') or subrule.get('minItems'))
    ]
    if not_blank:
        prepared['required'] = [*rule.get('required', ()), *not_blank]
    return prepared


def prepare_condition(condition: Rule) -> Rule:
    """Adapts the content of an `if`: the fields it names have to be filled.

    On an array, the condition is met as soon as one item matches.
    """
    if not isinstance(condition, dict):
        return condition

    prepared = dict(condition)
    if properties := condition.get('properties'):
        prepared['properties'] = {
            name: prepare_condition(subcondition)
            for name, subcondition in properties.items()
        }
        prepared['required'] = [*condition.get('required', ()), *properties]
    if 'items' in condition:
        prepared['contains'] = prepare_condition(prepared.pop('items'))
    return prepared


def apply_to_each_item(rule: dict[str, Any]) -> dict[str, Any]:
    """Moves the conditions about array items inside of the array.

        if:   {properties: {rows: {items: CONDITION}}}
        then: {properties: {rows: {items: CONSEQUENCE}}}

    Taken literally, this only applies when all the rows match, and then to
    all of them. What the forms mean is: for each row, if CONDITION then
    CONSEQUENCE. This is what is returned:

        if:   {properties: {rows: {items: CONDITION}}}
        then: {properties: {rows: {items: {if: CONDITION, then: CONSEQUENCE}}}}
    """
    condition, consequence = rule['if'], rule.get('then')
    if not isinstance(condition, dict) or not isinstance(consequence, dict):
        return rule

    properties = dict(consequence.get('properties', {}))
    for name, subcondition in condition.get('properties', {}).items():
        array = properties.get(name)
        if isinstance(subcondition, dict) and 'items' in subcondition \
                and isinstance(array, dict) and 'items' in array:
            properties[name] = {
                **array,
                'items': {'if': subcondition['items'], 'then': array['items']}
            }
    if not properties:
        return rule
    return {**rule, 'then': {**consequence, 'properties': properties}}


# Adapting the data
# -----------------

def to_json(value: Any) -> JSONValue:
    """Turns deserialized values back into JSON, without the blank ones.
    """
    if isinstance(value, dict):
        items = ((name, to_json(subvalue)) for name, subvalue in value.items())
        return {name: item for name, item in items if item not in (None, [])}
    if isinstance(value, (list, tuple, set)):
        return [to_json(item) for item in value]
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    if value is colander.null or value is colander.drop:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return value


# Reporting the errors
# --------------------

def get_messages(
        error: 'ValidationError', required: str
) -> Iterator[tuple[ErrorPath, str]]:
    """Yields the path and the message of each field concerned by an error
    of the `jsonschema` library. `required` is the message of missing fields.
    """
    path = tuple(error.absolute_path)
    present: Any = error.instance  # the value of the field or of the object
    # The value of the broken keyword: a list of names for `required`, a dict of
    # them for `dependentRequired`, a number for `minLength`...
    expected: Any = error.validator_value

    if error.validator == 'required':
        missing = [name for name in expected if name not in present]
    elif error.validator == 'dependentRequired':
        missing = [
            name for trigger, names in expected.items() if trigger in present
            for name in names if name not in present
        ]
    else:
        if error.validator is None:
            # The rule is `false`. The message of `jsonschema` would display all
            # the submitted data.
            yield path, colander._('Invalid value')
        elif error.validator in LENGTH_MESSAGES:
            message, key = LENGTH_MESSAGES[error.validator]
            yield path, colander._(message, mapping={key: expected})
        else:
            yield path, error.message
        return

    for name in missing:
        yield (*path, name), required


def report(error: colander.Invalid, path: ErrorPath, message: str) -> bool:
    """Adds a message to the field found at `path`, below the node of `error`.

    Returns False if there is nothing to report: the field is not part of the
    form, or it already has an error.
    """
    if not path:
        if error.msg is not None or error.children:
            return False
        error.msg = message
        return True

    step, *remaining = path
    children = error.node.children
    if isinstance(step, int):
        # An item of an array. All the items share the same node.
        if not children:
            return report(error, (), message)  # checkboxes: no node for items
        position, child = step, children[0]
    else:
        for position, child in enumerate(children):
            if child.name == step:
                break
        else:
            return False

    for suberror in error.children:
        if suberror.pos == position:
            return report(suberror, remaining, message)

    suberror = colander.Invalid(child)
    if not report(suberror, remaining, message):
        return False
    error.add(suberror, position)
    return True


class Conditions:
    """The rules of an object, ready to be checked.

    To change the messages, inherit from this class, and set the result as the
    `conditions_class` of a subclass of `Object`.
    """

    required_message: str = colander._('Required')

    def __init__(self,
                 rules: dict[str, Any],
                 definitions: dict[str, JSONSchema] | None = None) -> None:
        # Imported here because it is slow to load, and most of the memory
        # used by this package: forms without rules do not need it.
        from jsonschema import Draft202012Validator

        self.validator = Draft202012Validator(prepare({
            **rules,
            # The rules may contain references.
            'definitions': definitions or {},
            '$defs': definitions or {},
        }))

    def check(self, value: dict[str, Any], error: colander.Invalid) -> None:
        """Completes `error`, a `colander.Invalid`, with the broken rules.
        """
        for broken in self.validator.iter_errors(to_json(value)):
            for path, message in get_messages(broken, self.required_message):
                report(error, path, message)
