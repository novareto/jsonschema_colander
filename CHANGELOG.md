# Changelog

## 0.4 (2026-12-27)

### Breaking changes

- `enum` is now validated, on strings, numbers and array items.
- `if/then/else`, `allOf`, `dependentSchemas` and `dependentRequired` are now
  enforced.
- Any `anyOf` that is not a type with `null` is refused, it used to be ignored.
- The items of an array are configured with `<array>.items`, it used to be
  `items` for all the arrays.
- Integers refuse `1.5`, it used to be truncated.

### Added

- `oneOf` with `const` and `title` gives choices with labels.
- `anyOf` and `type` with `null` give an optional field.
- `const`, `uniqueItems` and `readOnly` are supported.
- `$defs` is supported. A `$ref` can have a title, or lead to another `$ref`.
  Recursions are reported.
- The messages of the rules can be changed with `conditions_class`.
- The registries of fields can be merged, with `|` and `|=`. The right one
  wins. `Converter.convert` creates a form with the fields of a registry.
- The package is typed.

### Changed

- An optional object left blank no longer blocks the form. A subclass of
  `Object` can refuse it with `can_be_blank = False`.
- An unknown or missing type raises a `NotImplementedError`, instead of a
  `KeyError`. So does a `$ref` to another document: it could use a definition of
  the schema that has the same name.
- An `enum` of numbers is rendered as a select, and an optional select has a
  blank option.

### Fixed

- `if`, `then` and `else` can be `true` or `false`: a `false` was ignored,
  unless it was in an `allOf`. A field defined by a boolean has a clear error.
- `minLength`, `minItems`, `maxLength` and `maxItems` can be used on their own:
  a minimum without a maximum refused any value.
- A default value of `0` is no longer lost on numbers.
- The converter was empty until `jsonschema_colander.types` was imported.

## 0.1 (2024-04-04)

- First release.
