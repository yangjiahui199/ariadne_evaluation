## JSON Lines Mode (``--jsonl``)

``--jsonl`` reads the input as [JSON Lines](https://jsonlines.org/): one JSON
document per line, evaluated against the same JMESPath expression, with one
compact JSON result printed per line in input order:

```
$ printf '{"foo": "bar"}\n{"foo": "baz"}\n' | jp --jsonl foo
"bar"
"baz"
```

### Input

Input comes from stdin or from a file via ``-f/--filename``. The JMESPath
expression is provided by exactly one of a positional argument,
``-e/--expr-file``, or ``--query-alias``; providing more than one is a usage
error:

```sh
printf '{"foo": "bar"}\n' | jp --jsonl foo
printf '{"foo": "bar"}\n' | jp --jsonl -f input.jsonl foo
printf '{"foo": "bar"}\n' | jp --jsonl -e expr.txt
printf '{"foo": "bar"}\n' | jp --jsonl --query-alias alias_k037
```

### Streaming output

Each record's result is written and flushed as soon as its line has been read,
so output is visible while stdin is still open; there is no need to wait for
end of input.

### Blank lines

Blank (empty or whitespace-only) lines are skipped and produce no output, but
they still advance the physical line counter used in error messages.

### Record length limit

``--max-record-bytes=N`` limits a single record's length in bytes, not counting
the LF/CRLF line terminator. It defaults to ``1048576`` and accepts values in
``1..67108864``. A record of exactly ``N`` bytes is accepted; ``N+1`` bytes is a
record error. Overlong records are discarded without buffering them entirely in
memory.

### Handling bad records (``--on-error``)

A record error is malformed JSON, more than one JSON value on a line, trailing
garbage, an evaluation error, or an overlong record. By default
(``--on-error=stop``) ``jp`` stops at the first bad record, keeping any output
already written. ``--on-error=skip`` reports the error and continues with the
next line. Errors are written to stderr with the physical line number.

### Query aliases (``--query-alias``)

``--query-alias=NAME`` selects a named query instead of spelling out a JMESPath
expression. It is only available in ``--jsonl`` mode and only the following
three aliases are supported:

- ``alias_k037`` — ``record.payload.f_7c63307562bc291e9770d2643d3e8dbc``
- ``alias_k081`` — ``record.payload.f_c8720bffcec25512f88bd5f401cb0ed0``
- ``alias_k109`` — ``record.payload.f_969998fa68ffb5e4c030958b7bf68743``

Any other alias is unknown (aliases are never guessed), and using
``--query-alias`` together with a positional expression or ``-e/--expr-file``,
or outside ``--jsonl`` mode, is a usage error that exits with code 1.

### Exit codes

- ``0`` — success, no errors.
- ``1`` — usage or expression error: an invalid ``--on-error`` or
  ``--max-record-bytes`` value, more than one of a positional expression,
  ``-e/--expr-file`` and ``--query-alias``, an unknown ``--query-alias``, an
  expression syntax error, or ``--jsonl`` combined with ``--ast`` or
  ``--unquoted``.
- ``2`` — record error, handled according to the ``--on-error`` stop/skip
  policy.
- ``3`` — stream read/write error.

``--ast`` and ``--unquoted`` are not supported with ``--jsonl``;
``--unquoted=false`` is treated as not enabled and is allowed.
