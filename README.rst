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
``const``                                 Only choice, or a box that has to be
                                          checked if it is ``true``
``uniqueItems``                           Error on the repeated items
``readOnly``                              Displayed, but not editable: see below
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


Readonly fields
---------------

What the browser submits for a ``readOnly`` field is ignored. Its value comes
from the data bound to the schema, or else from its default. If there is none,
the field is left out of the result::

    schema = Object.from_json(json_schema, name="")()
    schema = schema.bind(data={"reference": "A-12"})

The configuration can make the field editable, for an administrator for
instance::

    Object.from_json(json_schema, name="", config={"reference": {"readonly": False}})
