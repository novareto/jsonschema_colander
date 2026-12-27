"""The registry of the fields: which class handles which type.

Registries can be merged, for a form with its own fields:

    mine = Converter()

    @mine.register('string')
    class MyString(String):
        ...

    schema = (converter | mine).convert(json_schema, name='')()

`|` returns a new registry, and `|=` extends the one on the left. When both
have the same type, the right one wins.
"""
import typing as t
from .variants import unwrap_nullable


class Converter(dict):
    """The class of field of each type of JSON Schema.
    """
    __slots__ = ()

    def register(self, type: str):
        def type_registration(field_class):
            self[type] = field_class
            return field_class
        return type_registration

    def lookup(self, type: str):
        try:
            return self[type]
        except KeyError:
            raise NotImplementedError(f'Unsupported type: {type}.') from None

    def convert(self, schema: t.Mapping, **options):
        """Creates the field of a JSON Schema, with the fields of this registry
        at all the levels. The options are the ones of `JSONField.from_json`.
        """
        schema, _ = unwrap_nullable(schema)
        return self.lookup(schema['type']).from_json(
            schema, converter=self, **options)

    def __or__(self, other: t.Mapping) -> 'Converter':
        if not isinstance(other, dict):
            return NotImplemented
        # Without this method, `dict` would return a plain `dict`.
        new = self.__class__(self)
        new.update(other)
        return new

    # `|=` is the one of `dict`.


# The default registry. Whatever is registered here is used by all the forms
# of the process, except the ones made with another registry.
converter = Converter()
