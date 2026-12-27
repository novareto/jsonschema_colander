"""The names given to the types used all over the package.

`Any` is only used where nothing more exact can be said.
"""
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # Only read by the type checkers: Deform stays optional.
    import colander
    import deform.widget
    from colander import _SchemaNode

    class Node(_SchemaNode):
        """A `colander.SchemaNode`. That one cannot be used as an annotation: it
        is made by a call, not by a `class` statement. This is its base class,
        with the attribute it does not declare.
        """
        children: list['Node']

    # The widget of a field: a deferred one is only known once it is bound.
    Widget = deform.widget.Widget | colander.deferred | None
else:
    Node = Widget = Any


# The definition of a field. The type of a value depends on its keyword.
JSONSchema = Mapping[str, Any]

# A value found in a JSON document, such as a choice.
JSONValue = dict[str, Any] | list[Any] | str | int | float | bool | None

# The configuration of the fields, by path. The key `readonly`, a boolean, is
# for all of them. See `JSONField.fieldconf`.
Config = Mapping[str, Any]

# What makes a colander type, a node or a widget: usually a class.
Factory = Callable[..., Any]

# Raises `colander.Invalid` if the value is refused.
Validator = Callable[[Node, Any], None]

# The (value, label) pairs of a select, of radio buttons or of checkboxes.
# Without a title, the label is the value itself: it may be a number.
Choices = list[tuple[JSONValue, JSONValue]]
