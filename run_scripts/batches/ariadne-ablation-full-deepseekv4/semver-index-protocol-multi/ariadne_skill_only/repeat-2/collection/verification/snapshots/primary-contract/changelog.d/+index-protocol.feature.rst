``Version.__getitem__`` now accepts objects that implement the ``__index__``
protocol in addition to plain integers and slices. Subscripting a
:class:`~semver.Version` with such an object resolves ``obj.__index__()`` and
returns the same value as subscripting with that integer directly. The
existing restriction that negative indices are rejected is preserved.
