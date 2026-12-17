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

An object implementing ``__index__`` can also be used as an index. Its
``__index__()`` method is called to obtain an integer, which is interpreted
exactly like a plain integer index. For example, an object whose
``__index__()`` returns ``2`` behaves like ``ver[2]``. The ``start`` and
``stop`` of a slice may likewise be objects implementing ``__index__``; each
is converted to the integer returned by ``__index__()``, while the slice
``step`` is left unchanged. The negative index restriction is unchanged.

Objects that only implement ``__int__`` (without ``__index__``) and other
non-index types such as ``str`` or ``float`` are not accepted as an index or
as a slice ``start``/``stop`` and raise a :py:exc:`python:TypeError`.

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
