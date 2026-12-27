import math
import colander


class NumberRange(colander.Range):

    def __init__(self,
                 min=None,
                 max=None,
                 exclusive_min=None,
                 exclusive_max=None,
                 min_err=colander.Range._MIN_ERR,
                 max_err=colander.Range._MAX_ERR):
        self.exclusive_min = exclusive_min
        self.exclusive_max = exclusive_max
        super().__init__(min=min, max=max, min_err=min_err, max_err=max_err)

    def __call__(self, node, value):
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

    def __init__(self, multiple_of):
        self.multiple_of = multiple_of

    def __call__(self, node, value):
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

    def __init__(self, choices):
        self.choices = tuple(choices)

    def matches(self, node, value):
        for choice in self.choices:
            if value == choice:
                return True
            try:
                if value == node.typ.deserialize(node, choice):
                    return True
            except colander.Invalid:
                continue
        return False

    def __call__(self, node, value):
        if not self.matches(node, value):
            colander.OneOf(self.choices)(node, value)


class EnumItems:
    """Succeeds if every item of the list is one of the choices.

    `colander.List` does not convert its items and the forms submit strings,
    so the comparison is done on strings.
    """

    def __init__(self, choices):
        self.choices = tuple(choices)

    def __call__(self, node, value):
        validate = colander.OneOf([str(choice) for choice in self.choices])
        for item in value:
            validate(node, str(item))


class DependentRequired:
    """Requires some fields when another one is filled.

    An empty value counts as missing, as this is what an empty form
    input submits.
    """

    def __init__(self, dependencies):
        self.dependencies = dependencies

    @staticmethod
    def is_filled(value):
        return value is not None and value is not colander.null \
            and value != "" and value != []

    def __call__(self, node, value):
        names = {child.name for child in node.children}
        missing = {
            name
            for trigger, required in self.dependencies.items()
            if self.is_filled(value.get(trigger))
            for name in required
            # Fields excluded from the form cannot be filled.
            if name in names and not self.is_filled(value.get(name))
        }
        if missing:
            error = colander.Invalid(node)
            for child in node.children:
                if child.name in missing:
                    error[child.name] = colander._("Required")
            raise error
