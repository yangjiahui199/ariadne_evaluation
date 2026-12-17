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

Besides plain integers, any object implementing :meth:`~object.__index__`
can be used as an index. It behaves exactly like the integer returned by
its ``__index__`` method:

.. code-block:: python

    >>> class Index:
    ...     def __init__(self, value):
    ...         self.value = value
    ...     def __index__(self):
    ...         return self.value
    >>> ver = Version.parse("10.3.2-pre.5+build.10")
    >>> ver[Index(0)], ver[Index(4)]
    (10, 'build.10')

If you need more than one part at the same time, use the slice notation:

.. code-block:: python

    >>> ver[0:3]
    (10, 3, 2)

Or, as an alternative, you can pass a :func:`slice` object:

.. code-block:: python

    >>> sl = slice(0,3)
    >>> ver[sl]
    (10, 3, 2)

The ``start`` and ``stop`` bounds of a slice may also be objects implementing
:meth:`~object.__index__`. Each non-``None`` bound is converted with
:func:`operator.index` before slicing, so such an object behaves exactly like
the integer returned by its ``__index__`` method. The ``step`` and the
handling of default (``None`` or omitted) bounds are unchanged:

.. code-block:: python

    >>> class Index:
    ...     def __init__(self, value):
    ...         self.value = value
    ...     def __index__(self):
    ...         return self.value
    >>> ver = Version.parse("10.3.2-pre.5+build.10")
    >>> ver[slice(Index(0), Index(3))]
    (10, 3, 2)
    >>> ver[slice(Index(0), Index(1))]
    10

Indices and slice ``start``/``stop`` bounds are converted exclusively with
:func:`operator.index`, never with :func:`int`. Only objects implementing
:meth:`~object.__index__` (including plain integers) are accepted. An object
that only implements :meth:`~object.__int__` without
:meth:`~object.__index__`, or any other non-index type such as :class:`str`
or :class:`float`, raises a :py:exc:`python:TypeError`:

.. code-block:: python

    >>> class IntOnly:
    ...     def __int__(self):
    ...         return 0
    >>> ver = Version.parse("10.3.2-pre.5+build.10")
    >>> ver[IntOnly()]
    Traceback (most recent call last):
    ...
    TypeError: 'IntOnly' object cannot be interpreted as an integer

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
