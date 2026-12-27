"""The colander type of the objects: a Mapping that knows about forms.
"""
import colander


def is_blank(node, cstruct) -> bool:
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


def valid_values(node, cstruct) -> dict:
    """Deserializes the children one by one, leaving out the invalid ones.
    """
    values = {}
    for child in node.children:
        try:
            values[child.name] = child.deserialize(
                cstruct.get(child.name, colander.null))
        except colander.Invalid:
            continue
    return values


class FormMapping(colander.Mapping):
    """A form always submits all its fields, even the ones left blank.

    An optional object is therefore never absent from the submitted data.
    When it is left blank, its required fields must not block the form: the
    object is then considered missing.

    The rules between the fields are checked here rather than by a validator:
    colander does not run the validator of an object when one of its fields is
    invalid. All the errors are thus displayed at once.
    """

    def __init__(self, unknown='ignore', optional=False, conditions=None):
        super().__init__(unknown)
        self.optional = optional
        self.conditions = conditions

    def deserialize(self, node, cstruct):
        try:
            value = super().deserialize(node, cstruct)
        except colander.Invalid as error:
            if self.optional and is_blank(node, cstruct):
                return colander.null
            if self.conditions is not None and hasattr(cstruct, 'get'):
                self.conditions.check(valid_values(node, cstruct), error)
            raise

        if self.conditions is not None and value is not colander.null:
            error = colander.Invalid(node)
            self.conditions.check(value, error)
            if error.msg is not None or error.children:
                raise error
        return value
