from collections.abc import Collection, Mapping
from typing import TYPE_CHECKING, Any, ClassVar

import colander

from .aliases import Factory, JSONSchema, Node, Validator, Widget
from .meta import JSONField, DefinitionsHolder, READONLY_WIDGET
from .validators import NumberRange, MultipleOf, Enum, EnumItems, UniqueItems
from .conditions import Conditions, KEYWORDS as CONDITIONS
from .variants import get_choices
from . import mapping
from .converter import converter

if TYPE_CHECKING:
    from typing_extensions import Self


try:
    import deform.widget

    string_widgets: dict[str, Factory] = {
        "password": deform.widget.PasswordWidget,
        "textarea": deform.widget.TextAreaWidget,
    }
    sequence_widget: Factory | None = deform.widget.SequenceWidget
    enum_widgets: dict[Factory, Factory] = {
        colander.String: deform.widget.SelectWidget,
        colander.List: deform.widget.CheckboxChoiceWidget,
        colander.Integer: deform.widget.SelectWidget,
        colander.Float: deform.widget.SelectWidget,
    }
except ImportError:
    string_widgets = {}
    enum_widgets = {}
    sequence_widget = None


def get_choices_widget(field: JSONField, factory: Factory) -> Widget:
    """Widget of a field that has choices, or None if there is no such widget.
    """
    widget = enum_widgets.get(factory)
    if widget is None or isinstance(widget, colander.deferred):
        return widget

    values = field.attributes["choices"]
    if factory in (colander.Integer, colander.Float):
        # The widget compares strings: 1 is "1" for an Integer, "1.0" for a Float.
        values = [(factory().serialize(None, v), label) for v, label in values]
    if factory is not colander.List and not field.required:
        # Without a blank option, an optional field could not be left empty.
        values = [("", ""), *values]
    return widget(values=values, readonly=field.readonly)


@converter.register("string")
class String(JSONField):
    supported = {"string"}
    allowed = {
        "format",
        "pattern",
        "enum",
        "oneOf",
        "const",
        "minLength",
        "maxLength",
        "writeOnly",
        "default",
        "contentMediaType",
        "contentEncoding",
    }

    formats: ClassVar[dict[str, Factory]] = {
        "date": colander.Date,
        "time": colander.Time,
        "date-time": colander.DateTime,
    }

    # The validators of each format. The ones of the field are a list, set on the
    # instance under the same name.
    validators: ClassVar[  # type: ignore[misc]
        dict[str, list[Validator]]
    ] = {  # type: ignore[assignment]
        "email": [colander.Email()],
        "uuid": [colander.uuid],
        "url": [colander.url],  # non-standard
    }

    widgets: ClassVar[dict[str, Factory]] = string_widgets
    format: str

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.format = self.attributes.pop("format", "default")

    def get_factory(self) -> Factory:
        if self.factory is not None:
            return self.factory
        return self.formats.get(self.format, colander.String)

    def get_widget(self, factory: Factory, options: dict[str, Any]) -> Widget:
        """Format superseedes classical node widget."""
        if "choices" in self.attributes:
            if widget := get_choices_widget(self, factory):
                return widget
        elif widget := self.widgets.get(self.format):
            if isinstance(widget, colander.deferred):
                return widget
            if READONLY_WIDGET:
                return widget(readonly=self.readonly)
            return widget()
        return super().get_widget(factory, options)

    @classmethod
    def extract(
            cls, params: JSONSchema, available: set[str]
    ) -> tuple[list[Validator], dict[str, Any]]:
        validators: list[Validator] = []
        attributes: dict[str, Any] = {}
        if {"minLength", "maxLength"} & available:
            validators.append(
                colander.Length(
                    min=params.get("minLength"), max=params.get("maxLength")
                )
            )
        if "default" in available:
            attributes["default"] = params.get("default")
        if "pattern" in available:
            validators.append(colander.Regex(params["pattern"]))
        if choices := get_choices(params):
            attributes["choices"] = choices
            validators.append(Enum([value for value, label in choices]))
        if "format" in available:
            format = attributes["format"] = params["format"]
            if format == "binary":
                if "contentMediaType" in available:
                    ctype = params["contentMediaType"]
                    if isinstance(ctype, (list, tuple, set)):
                        ctype = ",".join(ctype)
                    kw = attributes.get("render_kw", {})
                    kw["accept"] = ctype
                    attributes["render_kw"] = kw
            elif format_validators := cls.validators.get(format):
                validators.extend(format_validators)
        return validators, attributes


@converter.register("integer")
@converter.register("number")
class Number(JSONField):
    supported = {"integer", "number"}
    allowed = {
        "enum",
        "oneOf",
        "const",
        "format",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "multipleOf",
        "default",
    }

    def get_factory(self) -> Factory:
        if self.factory is not None:
            return self.factory
        if self.type == "integer":
            return colander.Integer
        return colander.Float

    def create_type(self, factory: Factory) -> colander.SchemaType:
        if factory is colander.Integer:
            # By default, colander truncates 1.5 to 1.
            return factory(strict=True)
        return super().create_type(factory)

    def get_widget(self, factory: Factory, options: dict[str, Any]) -> Widget:
        if "choices" in self.attributes:
            if widget := get_choices_widget(self, factory):
                return widget
        return super().get_widget(factory, options)

    @classmethod
    def extract(
            cls, params: JSONSchema, available: set[str]
    ) -> tuple[list[Validator], dict[str, Any]]:
        validators: list[Validator] = []
        attributes: dict[str, Any] = {}
        if "default" in available:
            attributes["default"] = params["default"]
        if {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum"} & available:
            validators.append(
                NumberRange(
                    min=params.get("minimum", None),
                    max=params.get("maximum", None),
                    exclusive_min=params.get("exclusiveMinimum", None),
                    exclusive_max=params.get("exclusiveMaximum", None),
                )
            )
        if "multipleOf" in available:
            validators.append(MultipleOf(params["multipleOf"]))
        if choices := get_choices(params):
            attributes["choices"] = choices
            validators.append(Enum([value for value, label in choices]))
        return validators, attributes


def unchecked_is_missing(value: Any) -> Any:
    """Preparer of the boxes that have to be checked, such as "I accept".

    An unchecked box is submitted as false. Once it is considered missing, the
    field behaves like any other: an error if it is required, nothing if not.
    """
    return colander.null if value is False else value


@converter.register("boolean")
class Boolean(JSONField):
    supported = {"boolean"}
    allowed = {"default", "const"}

    @classmethod
    def extract(
            cls, params: JSONSchema, available: set[str]
    ) -> tuple[list[Validator], dict[str, Any]]:
        validators: list[Validator] = []
        attributes: dict[str, Any] = {}
        if "default" in available:
            attributes["default"] = params["default"]
        if "const" in available:
            validators.append(Enum([params["const"]]))
            if params["const"] is True:
                attributes["preparer"] = unchecked_is_missing
        return validators, attributes

    def get_factory(self) -> Factory:
        if self.factory is not None:
            return self.factory
        return colander.Boolean


@converter.register("array")
class Array(JSONField):
    supported = {"array"}
    allowed = {
        "items",
        "minItems",
        "maxItems",
        "uniqueItems",
        "default",
        "definitions",
    }
    subfield: JSONField | None = None  # the items, unless they are choices

    def __init__(self,
                 *args: Any,
                 subfield: JSONField | None = None,
                 **kwargs: Any) -> None:
        self.subfield = subfield
        super().__init__(*args, **kwargs)

    def get_factory(self) -> Factory:
        if self.factory is not None:
            return self.factory
        elif self.subfield is None:
            if "choices" in self.attributes:
                return colander.List
            raise NotImplementedError(
                "Unsupported array type : 'items' attribute required."
            )
        return colander.SequenceSchema

    def get_widget(self, factory: Factory, options: dict[str, Any]) -> Widget:
        if "choices" in self.attributes:
            if widget := get_choices_widget(self, factory):
                return widget
        return super().get_widget(factory, options)

    def __call__(self) -> Node:
        factory = self.get_factory()
        options = self.get_options()
        if self.subfield is not None:
            subfield = self.subfield()
            if not subfield.name:
                subfield.name = "item"
            if self.protected and sequence_widget is not None:
                # Without the buttons to add and remove items.
                options["widget"] = sequence_widget(readonly=True)
            return factory(subfield, **options)
        widget = self.get_widget(factory, options)
        node: Any = colander.SchemaNode(factory(), widget=widget, **options)
        return node

    @classmethod
    def extract(
            cls, params: JSONSchema, available: set[str]
    ) -> tuple[list[Validator], dict[str, Any]]:
        attributes: dict[str, Any] = {}
        validators: list[Validator] = []
        if {"minItems", "maxItems"} & available:
            validators.append(
                colander.Length(
                    min=params.get("minItems"), max=params.get("maxItems")
                )
            )
            attributes["min_len"] = params.get("minItems", 0)
            if "maxItems" in params:
                attributes["max_len"] = params.get("maxItems")
        if params.get("uniqueItems"):
            validators.append(UniqueItems())
        if "default" in available:
            attributes["default"] = params["default"]
        return validators, attributes

    def set_items(self, items: JSONSchema | bool | None) -> None:
        if not items:
            self.subfield = None
            return

        items, _ = self.resolve(items, "items")
        if choices := get_choices(items):
            self.attributes["choices"] = choices
            self.validators.append(EnumItems([value for value, label in choices]))
        else:
            if "type" not in items:
                raise NotImplementedError(
                    f"Undefined type for the items of {self.name}")
            self.subfield = self.converter.lookup(items["type"]).from_json(
                items,
                name="items",
                required=False,
                # The path of the items is "<array>.items": each array has
                # its own configuration.
                parent=self,
                config=self.config,
            )
            self.subfield.label = "Eintrag"

    @classmethod
    def from_json(cls, params: JSONSchema, **kwargs: Any) -> 'Self':
        node = super().from_json(params, **kwargs)
        node.set_items(params.get("items"))
        return node


@converter.register("object")
class Object(JSONField, DefinitionsHolder):
    ignore = JSONField.ignore | {
        "$id",
        "id",
        "$schema",
        "$comment",
    }
    supported = {"object"}
    allowed = {"required", "properties", "definitions", "$defs"} | CONDITIONS

    # Set by `from_json`, thus never None in a field that can be used.
    fields: dict[str, JSONField] = None  # type: ignore[assignment]
    definitions: dict[str, JSONSchema] | None = None
    conditions: Conditions | None = None
    conditions_class: ClassVar[type[Conditions]] = Conditions

    # Whether an optional object can be left blank despite its required fields.
    # A subclass may refuse it, if its schemas do not list all the objects that
    # have to be filled as `required`.
    can_be_blank: ClassVar[bool] = True

    def get_factory(self) -> Factory:
        if self.factory is not None:
            return self.factory
        return colander.Schema

    def __call__(self, **kwargs: Any) -> Node:
        options = self.get_options()
        factory = self.get_factory()
        node = factory(
            *[subfield() for subfield in self.fields.values()], **(options | kwargs)
        )
        if type(node.typ) is colander.Mapping:
            # A custom factory may come with a type of its own: we keep it.
            node.typ = mapping.Mapping(
                unknown=node.typ.unknown,
                # The form itself and the rows of an array have to be filled.
                optional=(
                    self.can_be_blank
                    and not self.required
                    and isinstance(self.parent, Object)
                ),
                conditions=self.conditions,
            )
        return node

    def set_fields(
            self,
            properties: Mapping[str, JSONSchema | bool],
            requirements: Collection[str]
    ) -> None:
        fields: dict[str, JSONField] = {}
        if includes := self.fieldconf.get("include"):
            include = set(includes)
        else:
            include = set(properties.keys())
        if exclude := self.fieldconf.get("exclude"):
            include = include - set(exclude)
        for property_name, definition in properties.items():
            if property_name not in include:
                continue
            definition, nullable = self.resolve(definition, property_name)
            if type_ := definition.get("type", None):
                field = self.converter.lookup(type_)
                fields[property_name] = field.from_json(
                    definition,
                    name=property_name,
                    # Null is submitted as a blank input.
                    required=property_name in requirements and not nullable,
                    parent=self,
                    config=self.config,
                )
            elif "anyOf" in definition or "oneOf" in definition:
                raise NotImplementedError(
                    f"Property {property_name} has several structures: "
                    "this is not possible in a form."
                )
            else:
                raise NotImplementedError(
                    f"Undefined type for property {property_name}"
                )
        self.fields = fields

    @classmethod
    def from_json(cls, params: JSONSchema, **kwargs: Any) -> 'Self':
        node = super().from_json(params, **kwargs)
        inherited = node.get_definitions(node.parent)
        node.definitions = (
            inherited
            | params.get("definitions", {})
            | params.get("$defs", {})  # the current name of `definitions`
        )
        node.set_fields(
            params.get("properties", {}),
            params.get("required", []),
        )
        # A subclass that enforces a keyword itself lists it in `ignore`.
        rules = {
            keyword: params[keyword]
            for keyword in CONDITIONS - cls.ignore
            if params.get(keyword) is not None  # `false` is a rule too
        }
        # Empty rules check nothing: no need to load `jsonschema` for them.
        if any(rule not in ({}, []) for rule in rules.values()):
            node.conditions = cls.conditions_class(rules, node.definitions)
        return node
