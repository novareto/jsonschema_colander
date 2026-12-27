=======
History
=======

0.4 (unreleased)
----------------

  - ``enum`` is now validated, on strings, numbers and array items
  - ``if/then/else``, ``allOf``, ``dependentSchemas`` and ``dependentRequired``
    are now enforced
  - ``oneOf`` with ``const`` and ``title`` gives choices with labels
  - ``anyOf`` and ``type`` with ``null`` give an optional field. Any other
    ``anyOf`` is refused, it used to be ignored
  - ``const``, ``uniqueItems`` and ``readOnly`` are supported
  - ``$defs`` is supported. A ``$ref`` can have a title, or lead to another
    ``$ref``. Recursions are reported
  - An optional object left blank no longer blocks the form. A subclass of
    ``Object`` can refuse it with ``can_be_blank = False``
  - The messages of the rules can be changed with ``conditions_class``
  - The items of an array are configured with ``<array>.items``, it used to be
    ``items`` for all the arrays
  - ``minLength``, ``minItems``, ``maxLength`` and ``maxItems`` can be used on
    their own: a minimum without a maximum refused any value
  - Integers refuse ``1.5``, it used to be truncated
  - An ``enum`` of numbers is rendered as a select, and an optional select has a
    blank option
  - A default value of ``0`` is no longer lost on numbers


0.1 (04-04-2024)
----------------

  - First release
