.. _sec.getitem.parts:

Accessing Parts Through Index Numbers
=====================================

.. meta::
   :description lang=en:
      Accessing parts through index numbers

.. versionadded:: 2.10.0

Another way to access parts of a version is to use an index notation. The underlying
:class:`~semver.version.Version` object allows to access its data through
the magic method :meth:`~semver.version.Version.__getitem__`.

For example, the ``major`` part can be accessed by index number 0 (zero).
Likewise the other parts:

.. code-block:: python

    >>> ver = Version.parse("10.3.2-pre.5+build.10")
    >>> ver[0], ver[1], ver[2], ver[3], ver[4]
    (10, 3, 2, 'pre.5', 'build.10')

If you need more than one part at the same time, use the slice notation:

.. code-block:: python

    >>> ver[0:3]
    (10, 3, 2)

Or, as an alternative, you can pass a :func:`slice` object:

.. code-block:: python

    >>> sl = slice(0,3)
    >>> ver[sl]
    (10, 3, 2)

An object that implements the ``__index__`` protocol (but is not itself an
``int``) is also accepted. Its ``__index__()`` result is used exactly like a
plain integer index:

.. code-block:: python

    class IntLike:
        def __index__(self):
            return 1

    ver[IntLike()]  # equivalent to ver[1]

The ``start`` and ``stop`` bounds of a slice may also implement ``__index__``.
They are resolved to integers before slicing, while the step and default
(``None``) bounds keep their usual meaning:

.. code-block:: python

    class Bound:
        def __index__(self):
            return 3

    ver[Bound():5]  # equivalent to ver[3:5]

The step is preserved as-is, and a slice that yields a single part still
returns that part as a scalar rather than a one-element tuple:

.. code-block:: python

    ver[Bound():5:2]  # step kept; 'pre.5' returned as a scalar

Values that are neither integers nor ``__index__``-implementing objects (for
example, ``float``, ``str``, or objects implementing only ``__int__``) raise
an :py:exc:`python:TypeError`.

Negative numbers or undefined parts raise an :py:exc:`python:IndexError` exception:

.. code-block:: python

    >>> ver = Version.parse("10.3.2")
    >>> ver[3]
    Traceback (most recent call last):
    ...
    IndexError: Version part undefined
    >>> ver[-2]
    Traceback (most recent call last):
    ...
    IndexError: Version index cannot be negative
