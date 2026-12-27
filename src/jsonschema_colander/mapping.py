"""The colander type of the objects: a Mapping that knows about forms.
"""
from typing import Any

import colander

from .aliases import Node
from .conditions import Conditions


def is_blank(node: Node, cstruct: Any) -> bool:
    """Tells if nothing was filled in, for a node and all its children.
    """
    if cstruct is None or cstruct is colander.null:
        return True
    if isinstance(cstruct, str) and not cstruct.strip():
        return True
    if isinstance(node.typ, colander.Boolean):
        # An unchecked box is submitted as "false".
        return cstruct in (False, 'false')
    if isinstance(node.typ, colander.Mapping) and hasattr(cstruct, 'get'):
        return all(
            is_blank(child, cstruct.get(child.name)) for child in node.children
        )
    if isinstance(cstruct, (list, tuple)):
        return not cstruct
    return False


def valid_values(node: Node, cstruct: Any) -> Any:
    """Deserializes the fields one by one, leaving out the invalid ones.

    An invalid field does not prevent its siblings from being returned, at any
    level: the other fields of an object, or the other rows of an array.
    """
    if isinstance(node.typ, colander.Mapping) and hasattr(cstruct, 'get'):
        values = {}
        for child in node.children:
            value = cstruct.get(child.name, colander.null)
            if getattr(child.typ, 'optional', False) \
                    and is_blank(child, value):
                continue  # an optional object left blank is a missing one
            values[child.name] = valid_values(child, value)
        return values
    if isinstance(node.typ, colander.Sequence) \
            and isinstance(cstruct, (list, tuple)):
        return [valid_values(node.children[0], item) for item in cstruct]
    try:
        return node.deserialize(cstruct)
    except colander.Invalid:
        return colander.null


class Mapping(colander.Mapping):
    """The name has to stay `Mapping`: templates look at the name of the type
    to recognize the objects, with `field.typ.__class__.__name__`.

    A form always submits all its fields, even the ones left blank.

    An optional object is therefore never absent from the submitted data.
    When it is left blank, its required fields must not block the form: the
    object is then considered missing.

    The rules between the fields are checked here rather than by a validator:
    colander does not run the validator of an object when one of its fields is
    invalid. All the errors are thus displayed at once.
    """

    def __init__(self,
                 unknown: str = 'ignore',
                 optional: bool = False,
                 conditions: Conditions | None = None) -> None:
        super().__init__(unknown)
        self.optional = optional
        self.conditions = conditions

    def deserialize(self, node: Node, cstruct: Any) -> Any:
        try:
            value = super().deserialize(node, cstruct)
        except colander.Invalid as error:
            if self.optional and is_blank(node, cstruct):
                return colander.null
            if self.conditions is not None and hasattr(cstruct, 'get'):
                self.conditions.check(valid_values(node, cstruct), error)
            raise

        if self.conditions is not None and value is not colander.null:
            broken = colander.Invalid(node)
            self.conditions.check(value, broken)
            if broken.msg is not None or broken.children:
                raise broken
        return value
