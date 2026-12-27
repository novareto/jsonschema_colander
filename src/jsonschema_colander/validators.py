import math
from collections.abc import Iterable
from typing import Any

import colander

from .aliases import JSONValue, Node


class NumberRange(colander.Range):

    def __init__(self,
                 min: float | None = None,
                 max: float | None = None,
                 exclusive_min: float | None = None,
                 exclusive_max: float | None = None,
                 min_err: str = colander.Range._MIN_ERR,
                 max_err: str = colander.Range._MAX_ERR) -> None:
        self.exclusive_min = exclusive_min
        self.exclusive_max = exclusive_max
        super().__init__(min=min, max=max, min_err=min_err, max_err=max_err)

    def __call__(self, node: Node, value: float | None) -> None:
        if value is not None and not math.isnan(value):
            if self.min is not None and value < self.min:
                raise colander.Invalid(node, colander._(
                    self.min_err, mapping={
                        'val': value, 'min': self.min
                    }
                ))
            elif self.exclusive_min is not None and \
                 value <= self.exclusive_min:
                raise colander.Invalid(node, colander._(
                    self.min_err, mapping={
                        'val': value, 'min': self.exclusive_min
                    }
                ))
            if self.max is not None and value > self.max:
                raise colander.Invalid(node, colander._(
                    self.max_err, mapping={
                        'val': value, 'max': self.max
                    }
                ))
            elif self.exclusive_max is not None and \
                 value >= self.exclusive_max:
                raise colander.Invalid(node, colander._(
                    self.max_err, mapping={
                        'val': value, 'max': self.exclusive_max
                    }
                ))


class MultipleOf:

    def __init__(self, multiple_of: float) -> None:
        self.multiple_of = multiple_of

    def __call__(self, node: Node, value: float | None) -> None:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return
        remainder = abs(value % self.multiple_of)
        if remainder > 1e-9 and abs(remainder - self.multiple_of) > 1e-9:
            raise colander.Invalid(
                node,
                f"Wert muss ein Vielfaches von {self.multiple_of} sein",
            )


class Enum:
    """Succeeds if the value is one of the choices.

    Choices are JSON values, while the node may hold a python type, such as
    a date. They go through the type of the node before being compared.
    """

    def __init__(self, choices: Iterable[JSONValue]) -> None:
        self.choices = tuple(choices)

    def matches(self, node: Node, value: Any) -> bool:
        if value in self.choices:
            return True  # the usual case: no need to convert the choices
        for choice in self.choices:
            try:
                if value == node.typ.deserialize(node, choice):
                    return True
            except colander.Invalid:
                continue
        return False

    def __call__(self, node: Node, value: Any) -> None:
        if not self.matches(node, value):
            colander.OneOf(self.choices)(node, value)


class EnumItems:
    """Succeeds if every item of the list is one of the choices.

    `colander.List` does not convert its items and the forms submit strings,
    so the comparison is done on strings.
    """

    def __init__(self, choices: Iterable[JSONValue]) -> None:
        self.choices = tuple(choices)

    def __call__(self, node: Node, value: Iterable[Any]) -> None:
        validate = colander.OneOf([str(choice) for choice in self.choices])
        for item in value:
            validate(node, str(item))


class UniqueItems:
    """Succeeds if the list does not contain the same item twice.

    The error is reported on the repeated items, rather than on the list.
    """

    message = colander._('Already in the list')

    def __call__(self, node: Node, value: Iterable[Any]) -> None:
        error = colander.Invalid(node)
        seen: list[Any] = []  # not a set: the items may be objects
        for position, item in enumerate(value):
            if item not in seen:
                seen.append(item)
            elif node.children:
                repeated = colander.Invalid(node.children[0], self.message)
                error.add(repeated, position)
            else:
                error.msg = self.message  # checkboxes: no node for the items
        if error.children or error.msg is not None:
            raise error
