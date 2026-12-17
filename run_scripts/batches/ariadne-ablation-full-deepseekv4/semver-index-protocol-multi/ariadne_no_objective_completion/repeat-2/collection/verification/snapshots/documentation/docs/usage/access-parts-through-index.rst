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

Objects that implement the standard indexing protocol (:meth:`object.__index__`)
are accepted as well and behave exactly like the integer they return:

.. code-block:: python

    >>> class Index:
    ...     def __init__(self, value):
    ...         self.value = value
    ...     def __index__(self):
    ...         return self.value
    >>> ver = Version.parse("10.3.2-pre.5+build.10")
    >>> ver[Index(1)]
    3

The start and stop bounds of a :func:`slice` object may likewise be objects
that implement ``__index__``; each bound behaves like the integer it returns:

.. code-block:: python

    >>> ver[slice(Index(0), Index(3))]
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
