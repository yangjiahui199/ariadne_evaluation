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

As of the standard index protocol, any object implementing ``__index__`` can
also be used as a direct subscript. Such an object is treated like the integer
returned by its ``__index__`` method, so the following gives the same result as
``ver[0]``:

.. code-block:: python

    >>> class Index:
    ...     def __index__(self):
    ...         return 0
    >>> ver[Index()]
    10

The ``start`` and ``stop`` bounds of a :func:`slice` follow the same index
protocol: an object implementing ``__index__`` is treated like the integer
returned by its method, while the step is preserved as-is:

.. code-block:: python

    >>> class IndexBound:
    ...     def __init__(self, value):
    ...         self.value = value
    ...     def __index__(self):
    ...         return self.value
    >>> ver[slice(IndexBound(0), IndexBound(3))]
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
