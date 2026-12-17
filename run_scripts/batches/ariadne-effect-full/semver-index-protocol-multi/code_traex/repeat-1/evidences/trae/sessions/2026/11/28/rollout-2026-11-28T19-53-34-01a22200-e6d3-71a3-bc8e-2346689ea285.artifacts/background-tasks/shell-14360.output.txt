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

The index may also be any object that implements the :meth:`object.__index__`
protocol, such as :class:`enum.IntEnum`. Such an object is interpreted as the
integer returned by its ``__index__`` method, so it selects the same part as
the equivalent integer:

.. code-block:: python

    >>> import enum
    >>> class Part(enum.IntEnum):
    ...     MAJOR = 0
    ...     MINOR = 1
    ...     PATCH = 2
    >>> ver = Version.parse("10.3.2")
    >>> ver[Part.MAJOR]
    10

The ``start`` and ``stop`` of a :func:`slice` may also implement
``__index__``. They are interpreted as the integer returned by their
``__index__`` method, while the slice ``step`` and default bounds are
preserved:

.. code-block:: python

    >>> ver[Part.MAJOR:Part.PATCH]
    (10, 3)

Objects that only implement :meth:`object.__int__` and other non-index
types (for example ``str``, ``float`` or ``None``) keep raising
:py:exc:`python:TypeError` when used as an index or as a slice boundary:

.. code-block:: python

    >>> ver["x"]
    Traceback (most recent call last):
    ...
    TypeError: 'str' object cannot be interpreted as an integer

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
