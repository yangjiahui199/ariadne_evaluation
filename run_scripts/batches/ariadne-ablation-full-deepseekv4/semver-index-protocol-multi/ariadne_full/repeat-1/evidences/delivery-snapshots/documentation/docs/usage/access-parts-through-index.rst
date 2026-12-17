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

An index can also be an object implementing the standard ``__index__`` protocol.
Such an object is equivalent to the integer its ``__index__()`` method returns:

.. code-block:: python

    >>> class Index:
    ...     def __init__(self, value):
    ...         self.value = value
    ...     def __index__(self):
    ...         return self.value
    ...
    >>> ver = Version.parse("10.3.2-pre.5+build.10")
    >>> ver[Index(1)]
    3
    >>> ver[Index(3)]
    'pre.5'

A slice's ``start`` and ``stop`` may also be ``__index__`` objects. They are
normalized to the integers they return, while ``step`` is passed through
unchanged. Default boundaries (omitted or ``None``) and the single-element
return rule are preserved:

.. code-block:: python

    >>> ver[slice(Index(0), Index(3))]
    (10, 3, 2)
    >>> ver[slice(None, Index(3))]
    (10, 3, 2)
    >>> ver[slice(Index(3), None)]
    ('pre.5', 'build.10')
    >>> ver[slice(Index(5), Index(0), -2)]
    ('build.10', 2)
    >>> ver[slice(Index(1), Index(2))]
    3

Note that ``__int__`` is not sufficient: an object that implements only
``__int__`` (without ``__index__``) cannot be used as an index and raises a
:class:`TypeError`, just like other non-index values:

.. code-block:: python

    >>> class IntOnly:
    ...     def __init__(self, value):
    ...         self.value = value
    ...     def __int__(self):
    ...         return self.value
    ...
    >>> ver[IntOnly(1)]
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
    >>> ver[Index(-2)]
    Traceback (most recent call last):
    ...
    IndexError: Version index cannot be negative
