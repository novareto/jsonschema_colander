===================
jsonschema_colander
===================

Colander schema from JSONSchema


* Free software: MIT license
* Documentation: FIXME


Supported keywords
------------------

========================================  =====================================
Keyword                                   In the form
========================================  =====================================
``enum``                                  Choices
``oneOf`` with ``const`` and ``title``    Choices with labels
``anyOf`` with ``null``                   Optional field
``type`` with ``null``                    Optional field
``$ref``                                  Followed in ``definitions`` or
                                          ``$defs``, unless it is recursive
``if``, ``then``, ``else``, ``allOf``,    Rules checked between the fields,
``dependentSchemas``,                     with the errors reported on the
``dependentRequired``                     fields concerned
========================================  =====================================

Any other use of ``anyOf`` and ``oneOf`` raises a ``NotImplementedError``, as a
form has a fixed structure.

In the rules, a field left blank is a missing one: it does not trigger any
condition. A condition on the items of an array applies to each item on its own.
