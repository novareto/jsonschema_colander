import abc
from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar

import colander

from .aliases import Config, Factory, JSONSchema, Node, Validator, Widget
from .converter import Converter, converter as default_converter
from .variants import unwrap_nullable

if TYPE_CHECKING:
    from typing_extensions import Self

try:
    from deform.schema import default_widget_makers
    READONLY_WIDGET = True
except ImportError:
    default_widget_makers = {}
    READONLY_WIDGET = False


def ignore_submitted(value: object) -> Any:
    """Preparer of the `readOnly` fields: the browser cannot set their value.

    Colander then uses the `missing` value of the field.
    """
    return colander.null


class Path(str):

    fragments: Sequence[str]

    def __new__(cls, value: 'str | Path') -> 'Path':
        if isinstance(value, Path):
            return value  # idempotency
        string = super().__new__(cls, value)
        string.fragments = string.split('.')
        return string

    def resolve(self, node: Mapping[str, Any]) -> Any:
        for stub in self.fragments:
           node = node[stub]
        return node

    def missing(self, fallback: Any = None) -> colander.deferred:
        """Finds the value of a readonly field in the data bound to the schema.
        The fallback is used if there is no such value.
        """
        @colander.deferred
        def deferred_missing(node: Node, kw: dict[str, Any]) -> Any:
            """in order to work, you need to bind the schema with 'data'.
            'data' being the equivalent of the appstruct.
            """
            if data := kw.get('data'):
                try:
                    return self.resolve(data)
                except (KeyError, TypeError):
                    # TypeError: the path goes through the items of a list.
                    return fallback
            return fallback
        return deferred_missing

    @classmethod
    def create(cls, parent: 'JSONField | None', name: str | None) -> 'Path':
        if parent is None:
            return cls(name or "")
        if name:
            if parent.__path__:
                return cls(f'{parent.__path__}.{name}')
            return cls(name)
        if parent.__path__:
            return cls(parent.__path__)
        raise NameError('Unnamed field with no parent.')


class DefinitionsHolder:
    definitions: dict[str, JSONSchema] | None


class JSONField(abc.ABC):
    supported: ClassVar[set[str]]
    ignore: ClassVar[set[str]] = {
        'name', 'type', 'title', 'description', 'examples', '$comment',
        'readOnly',  # handled here, for all the types
    }
    allowed: ClassVar[set[str]] = {'default'}

    type: str
    name: str | None
    label: str | None
    description: str | None
    validators: list[Validator]
    attributes: dict[str, Any]  # given to the colander node
    required: bool
    readonly: bool  # displayed, but not editable
    protected: bool  # readonly because of the schema: see `get_options`
    __path__: Path
    parent: 'JSONField | None' = None
    factory: Factory | None = None
    config: Config
    fieldconf: Mapping[str, Any]  # the part of `config` about this field
    converter: Converter  # where to find the classes of the children

    # The `$ref`s followed to create the child being built.
    # See `resolve`: this is how recursive definitions are detected.
    expanding: Sequence[str] = ()

    def __init__(self,
                 type: str,
                 name: str | None,
                 required: bool,
                 validators: list[Validator],
                 attributes: dict[str, Any],
                 *,
                 label: str | None = '',
                 description: str | None = '',
                 config: Config | None = None,
                 parent: 'JSONField | None' = None,
                 protected: bool = False,
                 converter: Converter | None = None
                 ) -> None:
        if type not in self.supported:
            raise TypeError(
                f'{self.__class__} does not support the {type} type.')

        self.__path__ = Path.create(parent, name)

        if config is None:
            config = MappingProxyType({})
        elif not isinstance(config, MappingProxyType):
            config = MappingProxyType(config)

        self.config = config
        self.fieldconf = MappingProxyType(self.config.get(self.__path__, {}))

        self.type = type
        self.name = name
        self.label = label or name
        self.description = description
        self.required = required
        # The content of a `readOnly` object or array is `readOnly` too.
        protected = protected or (parent is not None and parent.protected)
        self.readonly = self.fieldconf.get(
            'readonly', self.config.get('readonly', protected)
        )
        # The configuration may open a `readOnly` field, for an administrator
        # for instance.
        self.protected = protected and self.readonly
        self.validators = validators
        if additional := self.fieldconf.get('validators'):
            self.validators.extend(additional)
        self.attributes = attributes
        self.parent = parent

        # Given to the root by `Converter.convert`, then taken from the parent.
        # An empty registry is false: we have to compare with None.
        if converter is None:
            if parent is not None:
                converter = parent.converter
            else:
                converter = default_converter
        self.converter = converter

    def get_definitions(
            self, node: 'JSONField | None') -> dict[str, JSONSchema]:
        """Definitions of the closest holder, going up from the given node.
        """
        while node is not None:
            if isinstance(node, DefinitionsHolder):
                return node.definitions or {}
            node = node.parent
        return {}

    def refuse_boolean(
            self, definition: JSONSchema | bool, name: str) -> JSONSchema:
        """In JSON Schema, `true` and `false` are definitions: they accept
        anything, or nothing. They don't tell which field to display.
        """
        if isinstance(definition, bool):
            raise NotImplementedError(
                f"'{Path.create(self, name)}' is defined by a boolean: "
                "a form needs a type."
            )
        return definition

    def resolve(
            self, definition: JSONSchema | bool, name: str
    ) -> tuple[JSONSchema, bool]:
        """Follows the `$ref` of the child `name`, until there is none left.
        Returns the final definition, and whether it accepts null.

        Keywords next to the `$ref`, such as a title, win over the ones of
        the referenced definition.
        """
        self.expanding = ()
        definition, nullable = unwrap_nullable(
            self.refuse_boolean(definition, name))
        if '$ref' not in definition:
            return definition, nullable  # by far the most common case

        # A definition that is already being expanded higher in the tree
        # contains itself: the form would be infinite.
        followed: list[str] = []
        above: set[str] = set()
        ancestor = self.parent
        while ancestor is not None:
            above.update(ancestor.expanding)
            ancestor = ancestor.parent

        definitions = self.get_definitions(self)
        while ref := definition.get('$ref'):
            if ref in above or ref in followed:
                raise NotImplementedError(f'Recursive reference: {ref}.')
            followed.append(ref)
            if not ref.startswith('#/'):
                # Another document, or an `$anchor`.
                raise NotImplementedError(
                    f'Unsupported reference: {ref}. '
                    'It has to lead to the definitions of the schema.')
            if not definitions:
                raise NotImplementedError('Missing definitions.')
            target = ref.split('/')[-1]
            if target not in definitions:
                raise NotImplementedError(f'Unknown reference: {ref}.')
            referenced = self.refuse_boolean(definitions[target], name)
            siblings = {k: v for k, v in definition.items() if k != '$ref'}
            definition, null = unwrap_nullable({**referenced, **siblings})
            nullable = nullable or null

        self.expanding = followed
        return definition, nullable

    def get_options(self) -> dict[str, Any]:
        missing: Any  # a value, or one of the markers of colander
        if self.protected:
            # Not even required: the user has no way to fill it.
            missing = self.__path__.missing(
                fallback=self.attributes.get('default', colander.drop))
        elif not self.required:
            if self.readonly:
                missing = self.__path__.missing()
            else:
                missing = colander.drop
        else:
            missing = colander.required

        options = {
            **self.attributes,
            'name': self.name,
            'title': self.label,
            'description': self.description,
            'missing': missing
        }
        if self.protected:
            options['preparer'] = ignore_submitted
        if len(self.validators) > 1:
            options['validator'] = colander.All(*self.validators)
        elif len(self.validators) == 1:
            options['validator'] = self.validators[0]
        return options

    @abc.abstractmethod
    def get_factory(self) -> Factory:
        """Returns the colander type needed for the schema node.
        """
        pass

    def create_type(self, factory: Factory) -> colander.SchemaType:
        """Instantiates the colander type returned by `get_factory`.
        """
        return factory()

    def get_widget(self, factory: Factory, options: dict[str, Any]) -> Widget:
        if widget := default_widget_makers.get(factory):
            if isinstance(widget, colander.deferred):
                return widget
            if READONLY_WIDGET:
                return widget(readonly=self.readonly)
            return widget()
        return None

    def __call__(self) -> Node:
        factory = self.get_factory()
        options = self.get_options()
        widget = self.get_widget(factory, options)
        node: Any = colander.SchemaNode(
            self.create_type(factory), widget=widget, **options)
        return node

    @classmethod
    def extract(
            cls, params: JSONSchema, available: set[str]
    ) -> tuple[list[Validator], dict[str, Any]]:
        """Returns the validators and the attributes, from the keywords.
        """
        return [], {}

    @classmethod
    def from_json(
            cls,
            params: JSONSchema,
            *,
            parent: 'JSONField | None' = None,
            name: str | None = None,
            config: Config | None = None,
            required: bool = False,
            converter: Converter | None = None
    ) -> 'Self':
        params, _ = unwrap_nullable(params)
        available = set(params.keys())
        if 'anyOf' in available - cls.ignore - cls.allowed:
            raise NotImplementedError(
                "'anyOf' is only supported to make a field nullable: "
                "a form cannot have several structures."
            )
        if illegal := ((available - cls.ignore) - cls.allowed):
            raise NotImplementedError(
                f'Unsupported attributes: {illegal} for {cls}.')
        if 'type' not in available:
            raise NotImplementedError(
                'The schema has no type: a form needs one.')
        validators, attributes = cls.extract(params, available)
        return cls(
            params['type'],
            name,
            required,
            validators,
            attributes,
            parent=parent,
            config=config,
            label=params.get('title'),
            description=params.get('description'),
            protected=params.get('readOnly', False),
            converter=converter
        )
