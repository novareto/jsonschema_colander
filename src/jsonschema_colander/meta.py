import abc
import colander
from functools import cached_property
from types import MappingProxyType
import typing as t
from .converter import Converter, converter as default_converter
from .variants import unwrap_nullable

try:
    from deform.schema import default_widget_makers
    READONLY_WIDGET = True
except ImportError:
    default_widget_makers = {}
    READONLY_WIDGET = False


def ignore_submitted(value):
    """Preparer of the `readOnly` fields: the browser cannot set their value.

    Colander then uses the `missing` value of the field.
    """
    return colander.null


class Path(str):

    fragments: t.Sequence[str]

    def __new__(cls, value: t.Union[str, 'Path']):
        if isinstance(value, Path):
            return value  # idempotency
        string = super().__new__(cls, value)
        string.fragments = string.split('.')
        return string

    def resolve(self, node: t.Mapping[str, t.Any]) -> t.Any:
        for stub in self.fragments:
           node = node[stub]
        return node

    def missing(self, fallback=None):
        """Finds the value of a readonly field in the data bound to the schema.
        The fallback is used if there is no such value.
        """
        @colander.deferred
        def deferred_missing(node, kw):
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
    def create(cls, parent, name: str):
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
    definitions: t.Optional[t.Mapping]


class JSONField(abc.ABC):
    supported: t.ClassVar[set]
    ignore: t.ClassVar[set] = {
        'name', 'type', 'title', 'description', 'examples', '$comment',
        'readOnly',  # handled here, for all the types
    }
    allowed: t.ClassVar[set] = {'default'}

    type: str
    name: str
    label: str
    description: str
    validators: t.List
    attributes: t.Dict
    required: bool
    readonly: bool  # displayed, but not editable
    protected: bool  # readonly because of the schema: see `get_options`
    __path__: str
    parent: t.Optional['JSONField'] = None
    factory: t.Optional[t.Callable] = None
    config: t.Optional[t.Mapping] = None
    converter: Converter  # where to find the classes of the children

    # The `$ref`s followed to create the child being built.
    # See `resolve`: this is how recursive definitions are detected.
    expanding: t.Sequence[str] = ()

    def __init__(self,
                 type: str,
                 name: str,
                 required: bool,
                 validators: t.List,
                 attributes: t.Dict,
                 *,
                 label: str = '',
                 description: str = '',
                 config: t.Optional[t.Mapping] = None,
                 parent: t.Optional['JSONField'] = None,
                 protected: bool = False,
                 converter: t.Optional[Converter] = None
                 ):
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
        if validators := self.fieldconf.get('validators'):
            self.validators.extend(validators)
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

    def get_definitions(self, node):
        """Definitions of the closest holder, going up from the given node.
        """
        while node is not None:
            if isinstance(node, DefinitionsHolder):
                return node.definitions or {}
            node = node.parent
        return {}

    def resolve(self, definition: t.Mapping) -> t.Tuple[t.Mapping, bool]:
        """Follows the `$ref` of a child definition, until there is none left.
        Returns the final definition, and whether it accepts null.

        Keywords next to the `$ref`, such as a title, win over the ones of
        the referenced definition.
        """
        self.expanding = ()
        definition, nullable = unwrap_nullable(definition)
        if '$ref' not in definition:
            return definition, nullable  # by far the most common case

        # A definition that is already being expanded higher in the tree
        # contains itself: the form would be infinite.
        followed = []
        above = set()
        ancestor = self.parent
        while ancestor is not None:
            above.update(ancestor.expanding)
            ancestor = ancestor.parent

        definitions = self.get_definitions(self)
        while ref := definition.get('$ref'):
            if ref in above or ref in followed:
                raise NotImplementedError(f'Recursive reference: {ref}.')
            followed.append(ref)
            if not definitions:
                raise NotImplementedError('Missing definitions.')
            name = ref.split('/')[-1]
            if name not in definitions:
                raise NotImplementedError(f'Unknown reference: {ref}.')
            siblings = {k: v for k, v in definition.items() if k != '$ref'}
            definition, null = unwrap_nullable(
                {**definitions[name], **siblings})
            nullable = nullable or null

        self.expanding = followed
        return definition, nullable

    def get_options(self):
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
    def get_factory(self):
        """Returns the colander type needed for the schema node.
        """
        pass

    def create_type(self, factory):
        """Instantiates the colander type returned by `get_factory`.
        """
        return factory()

    def get_widget(self, factory, options):
        if widget := default_widget_makers.get(factory):
            if isinstance(widget, colander.deferred):
                return widget
            if READONLY_WIDGET:
                return widget(readonly=self.readonly)
            return widget()
        return None

    def __call__(self):
        factory = self.get_factory()
        options = self.get_options()
        widget = self.get_widget(factory, options)
        return colander.SchemaNode(
            self.create_type(factory), widget=widget, **options)

    @classmethod
    def extract(cls, params: dict, available: set) -> t.Tuple[t.List, t.Dict]:
        return [], {}

    @classmethod
    def from_json(
            cls,
            params: dict,
            *,
            parent: t.Optional['JSONField'] = None,
            name: t.Optional[str] = None,
            config: t.Optional[dict] = None,
            required: bool = False,
            converter: t.Optional[Converter] = None
    ):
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
