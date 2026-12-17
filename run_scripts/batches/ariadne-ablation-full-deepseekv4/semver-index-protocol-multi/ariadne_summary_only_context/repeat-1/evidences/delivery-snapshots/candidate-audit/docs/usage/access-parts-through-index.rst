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

The subscript follows the standard index protocol. Any object that implements
:meth:`~object.__index__` is converted to an integer through
:func:`operator.index`, so indexing with such an object behaves exactly like
indexing with the integer it produces:

.. code-block:: python

    >>> class Index:
    ...     def __init__(self, value):
    ...         self.value = value
    ...     def __index__(self):
    ...         return self.value
    >>> ver[Index(2)]
    2
    >>> ver[Index(2)] == ver[2]
    True

Objects that are neither integers, slices, nor implement ``__index__`` raise
:py:exc:`python:TypeError`, as required by the standard index protocol.

A slice's ``start`` and ``stop`` bounds are normalized the same way. When either
bound implements ``__index__``, it is converted with :func:`operator.index`
before slicing. A ``None`` bound keeps its default meaning, and ``step`` is
passed through unchanged:

.. code-block:: python

    >>> ver = Version.parse("10.3.2-pre.5+build.10")
    >>> ver[slice(Index(0), Index(3))]
    (10, 3, 2)
    >>> ver[slice(None, Index(2))]
    (10, 3)
    >>> ver[slice(Index(0), Index(1))]
    10

A slice bound resolving to a negative integer raises
:py:exc:`python:IndexError` (``Version index cannot be negative``), and a bound
whose ``__index__`` returns a non-integer raises :py:exc:`python:TypeError`,
consistent with the standard indexing protocol.
