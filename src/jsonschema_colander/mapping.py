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


class FormMapping(colander.Mapping):
    """A form always submits all its fields, even the ones left blank.

    An optional object is therefore never absent from the submitted data.
    When it is left blank, its required fields must not block the form: the
    object is then considered missing.
    """

    def __init__(self, unknown='ignore', optional=False):
        super().__init__(unknown)
        self.optional = optional

    def deserialize(self, node, cstruct):
        try:
            return super().deserialize(node, cstruct)
        except colander.Invalid:
            if self.optional and is_blank(node, cstruct):
                return colander.null
            raise
