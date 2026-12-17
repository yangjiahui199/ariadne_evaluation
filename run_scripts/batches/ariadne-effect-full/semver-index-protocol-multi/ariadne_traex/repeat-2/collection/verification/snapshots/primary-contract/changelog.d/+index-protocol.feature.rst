``Version`` objects now accept any object implementing ``__index__`` as an
index. The integer returned by ``__index__()`` is used, so such an object
behaves exactly like a plain integer index. Negative indices remain
unsupported.
