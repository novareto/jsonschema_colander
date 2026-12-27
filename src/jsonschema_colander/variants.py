"""`anyOf`, `oneOf` and lists of types, when they make sense in a form.

A form has a fixed structure, so a field cannot be "either this or that". Two
common cases can still be expressed:

  - "something or null", which is an optional field. See `unwrap_nullable`.
  - a list of constants with a title, which are labelled choices.
    See `get_choices`.

Everything else is refused, rather than silently ignored.
"""
from .aliases import Choices, JSONSchema


NULL = {'type': 'null'}


def unwrap_nullable(definition: JSONSchema) -> tuple[JSONSchema, bool]:
    """Returns the definition without its null variant, and whether it had one.

        {type: [string, null]}            ->  {type: string}, True
        {anyOf: [{type: string}, NULL]}   ->  {type: string}, True
    """
    if 'anyOf' not in definition and 'oneOf' not in definition \
            and not isinstance(definition.get('type'), list):
        return definition, False  # by far the most common case

    nullable = False

    types = definition.get('type')
    if isinstance(types, list):
        others = [type_ for type_ in types if type_ != 'null']
        if len(others) != 1:
            raise NotImplementedError(
                f'A field cannot have several types: {types}.')
        nullable = 'null' in types
        definition = {**definition, 'type': others[0]}

    for keyword in ('anyOf', 'oneOf'):
        variants = definition.get(keyword, [])
        others = [variant for variant in variants if variant != NULL]
        if len(others) == 1 and len(variants) == 2:
            nullable = True
            siblings = {k: v for k, v in definition.items() if k != keyword}
            definition = {**others[0], **siblings}

    if nullable and definition.get('default', NULL) is None:
        # A null default is the same as no default at all.
        definition = {k: v for k, v in definition.items() if k != 'default'}

    return definition, nullable


def get_choices(params: JSONSchema) -> Choices:
    """Returns the (value, label) pairs of the choices, if there are any.

        {enum: [a, b]}                    ->  [(a, a), (b, b)]
        {oneOf: [{const: a, title: A}]}   ->  [(a, A)]
        {const: a}                        ->  [(a, a)]
    """
    if 'enum' in params:
        return [(value, value) for value in params['enum']]
    if 'const' in params:
        return [(params['const'], params['const'])]

    choices: Choices = []
    for variant in params.get('oneOf', []):
        if 'const' not in variant:
            raise NotImplementedError(
                "'oneOf' is only supported as a list of choices, "
                "with a 'const' and a 'title'."
            )
        value = variant['const']
        choices.append((value, variant.get('title', value)))
    return choices
