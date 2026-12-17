``Version`` objects now accept any object implementing ``__index__`` as an
index, and as the ``start`` or ``stop`` of a slice. The integer returned by
``__index__()`` is used, so such an object behaves exactly like a plain
integer index or slice boundary. The slice ``step`` is left unchanged, and
negative indices remain unsupported. Objects that only implement ``__int__``
(without ``__index__``) and other non-index types (such as ``str`` or
``float``) are rejected with ``TypeError``.
