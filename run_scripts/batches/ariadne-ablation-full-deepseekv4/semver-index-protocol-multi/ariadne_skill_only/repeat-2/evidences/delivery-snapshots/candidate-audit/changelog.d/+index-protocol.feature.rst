``Version.__getitem__`` now accepts objects that implement the ``__index__``
protocol in addition to plain integers and slices. Subscripting a
:class:`~semver.Version` with such an object resolves ``obj.__index__()`` and
returns the same value as subscripting with that integer directly. The
``start`` and ``stop`` bounds of a slice may likewise implement ``__index__``
and are resolved to integers, while the slice step and default (``None``)
bounds keep their usual meaning. Values that are neither integers nor
``__index__``-implementing objects (for example, ``float``, ``str``, or
objects implementing only ``__int__``) raise :py:exc:`TypeError`. The existing
restriction that negative indices are rejected is preserved.
