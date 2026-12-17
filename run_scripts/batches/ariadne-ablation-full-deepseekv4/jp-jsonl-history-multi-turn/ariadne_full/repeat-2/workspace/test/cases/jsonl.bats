@test "jsonl: help output mentions --jsonl" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo $output | grep "\-\-jsonl"
}

@test "jsonl: reads and evaluates records from stdin" {
  output=$(printf '{"foo": "bar"}\n{"foo": "baz"}\n' | ./jp --jsonl foo)
  [ "$output" == $'"bar"\n"baz"' ]
}

@test "jsonl: reads and evaluates records from file" {
  printf '{"foo": "bar"}\n{"foo": "baz"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" == $'"bar"\n"baz"' ]
}

@test "jsonl: emits null for null input records" {
  output=$(printf 'null\n{"foo": "bar"}\n' | ./jp --jsonl @)
  [ "$output" == $'null\n{"foo":"bar"}' ]
}

@test "jsonl: skips blank lines but preserves order" {
  output=$(printf '{"a":1}\n\n{"a":2}\n' | ./jp --jsonl @)
  [ "$output" == $'{"a":1}\n{"a":2}' ]
}

@test "jsonl: --unquoted is rejected with --jsonl" {
  run bash -c 'printf "{\"foo\": \"bar\"}\n" | ./jp --jsonl -u foo'
  [ "$status" -eq 1 ]
}

@test "jsonl: --unquoted=false is allowed with --jsonl" {
  output=$(printf '{"foo": "bar"}\n' | ./jp --jsonl --unquoted=false foo)
  [ "$output" == '"bar"' ]
}

@test "jsonl: empty input exits 0 with no output" {
  run bash -c 'printf "" | ./jp --jsonl @'
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "jsonl: bad JSON exits non-zero" {
  run bash -c 'printf "{\"a\":1}\nnot-json\n" | ./jp --jsonl @'
  [ "$status" -ne 0 ]
}

@test "jsonl: help output mentions --on-error" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo $output | grep "\-\-on-error"
}

@test "jsonl: invalid --on-error value exits 1" {
  run bash -c 'printf "{\"a\":1}\n" | ./jp --jsonl --on-error=foo @'
  [ "$status" -eq 1 ]
}

@test "jsonl: default stop preserves output and reports line number" {
  run bash -c 'printf "{\"a\":1}\n\nnot-json\n{\"a\":3}\n" | ./jp --jsonl @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == '{"a":1}' ]
  grep -q "line 3" "$BATS_TMPDIR/err"
}

@test "jsonl: stop reports multiple JSON values with line number" {
  run bash -c 'printf "{\"a\":1} {\"b\":2}\n" | ./jp --jsonl @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  grep -q "line 1" "$BATS_TMPDIR/err"
}

@test "jsonl: stop reports trailing garbage with line number" {
  run bash -c 'printf "{\"a\":1} garbage\n" | ./jp --jsonl @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  grep -q "line 1" "$BATS_TMPDIR/err"
}

@test "jsonl: skip skips bad record and continues, exits 2" {
  run bash -c 'printf "{\"a\":1}\nnot-json\n{\"a\":3}\n" | ./jp --jsonl --on-error=skip @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == $'{"a":1}\n{"a":3}' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
}

@test "jsonl: skip with all valid records exits 0" {
  input=$(printf '{"a":1}\n{"a":2}\n')
  output=$(printf '%s' "$input" | ./jp --jsonl --on-error=skip @)
  code=$?
  [ "$code" -eq 0 ]
  [ "$output" == $'{"a":1}\n{"a":2}' ]
}

@test "jsonl: help output mentions --max-record-bytes" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo $output | grep "\-\-max-record-bytes"
}

@test "jsonl: invalid --max-record-bytes values exit 1" {
  for v in 0 -5 67108865 abc; do
    run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --max-record-bytes=$v @"
    [ "$status" -eq 1 ]
  done
}

@test "jsonl: --max-record-bytes allows length N and rejects N+1" {
  run bash -c 'printf "\"abc\"\n" | ./jp --jsonl --max-record-bytes=5 @'
  [ "$status" -eq 0 ]
  [ "$output" == '"abc"' ]

  run bash -c 'printf "\"abc\"\n" | ./jp --jsonl --max-record-bytes=4 @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  grep -q "line 1" "$BATS_TMPDIR/err"
}

@test "jsonl: --max-record-bytes does not count CRLF terminator" {
  run bash -c 'printf "\"abc\"\r\n" | ./jp --jsonl --max-record-bytes=5 @'
  [ "$status" -eq 0 ]
  [ "$output" == '"abc"' ]
}

@test "jsonl: blank line is length-checked" {
  run bash -c 'printf "1\n   \n2\n" | ./jp --jsonl --max-record-bytes=3 @'
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]

  run bash -c 'printf "1\n   \n2\n" | ./jp --jsonl --max-record-bytes=2 @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  grep -q "line 2" "$BATS_TMPDIR/err"
}

@test "jsonl: overlong record skip drops it and continues" {
  run bash -c 'printf "1\n\"abcd\"\n2\n" | ./jp --jsonl --on-error=skip --max-record-bytes=5 @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n2' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
}

@test "jsonl: legacy mode rejects explicit --on-error" {
  run bash -c 'printf "{\"a\":1}" | ./jp --on-error=skip @'
  [ "$status" -eq 1 ]
}

@test "jsonl: legacy mode rejects explicit --max-record-bytes" {
  run bash -c 'printf "{\"a\":1}" | ./jp --max-record-bytes=1048576 @'
  [ "$status" -eq 1 ]
}

@test "jsonl: reads expression from --expr-file" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  output=$(printf '{"foo": "bar"}\n' | ./jp --jsonl -e "$BATS_TMPDIR/expr")
  [ "$output" == '"bar"' ]
}

@test "jsonl: positional expression and --expr-file are mutually exclusive" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run bash -c 'printf "{\"foo\": \"bar\"}\n" | ./jp --jsonl -e "$1" foo' _ "$BATS_TMPDIR/expr"
  [ "$status" -eq 1 ]
}

@test "jsonl: JMESPath syntax error exits 1 before reading input" {
  run bash -c 'printf "{\"foo\": \"bar\"}\n" | ./jp --jsonl "foo[" 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
  grep -q "foo" "$BATS_TMPDIR/err"
}

@test "jsonl: --ast is rejected with --jsonl" {
  run bash -c 'printf "{\"foo\": \"bar\"}\n" | ./jp --jsonl --ast foo'
  [ "$status" -eq 1 ]
}

@test "jsonl: JP_UNQUOTED with --jsonl is rejected" {
  run bash -c 'printf "{\"foo\": \"bar\"}\n" | JP_UNQUOTED=true ./jp --jsonl foo'
  [ "$status" -eq 1 ]
}

@test "jsonl: help output mentions --query-alias" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo $output | grep "\-\-query-alias"
}

@test "jsonl: --query-alias resolves alias_k037" {
  output=$(printf '{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":"v"}}}\n' | ./jp --jsonl --query-alias alias_k037)
  [ "$output" == '"v"' ]
}

@test "jsonl: --query-alias resolves alias_k081" {
  output=$(printf '{"record":{"payload":{"f_c8720bffcec25512f88bd5f401cb0ed0":"v"}}}\n' | ./jp --jsonl --query-alias alias_k081)
  [ "$output" == '"v"' ]
}

@test "jsonl: --query-alias resolves alias_k109" {
  output=$(printf '{"record":{"payload":{"f_969998fa68ffb5e4c030958b7bf68743":"v"}}}\n' | ./jp --jsonl --query-alias alias_k109)
  [ "$output" == '"v"' ]
}

@test "jsonl: --query-alias unknown alias exits 1" {
  for a in alias_k001 alias_k038 alias_k082 foo ""; do
    run bash -c 'printf "{\"a\":1}\n" | ./jp --jsonl --query-alias="$1"' _ "$a"
    [ "$status" -eq 1 ]
  done
}

@test "jsonl: --query-alias is mutually exclusive with positional" {
  run bash -c 'printf "{\"a\":1}\n" | ./jp --jsonl --query-alias alias_k037 pos'
  [ "$status" -eq 1 ]
}

@test "jsonl: --query-alias is mutually exclusive with --expr-file" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run bash -c 'printf "{\"a\":1}\n" | ./jp --jsonl --query-alias alias_k037 -e "$1"' _ "$BATS_TMPDIR/expr"
  [ "$status" -eq 1 ]
}

@test "jsonl: legacy mode rejects --query-alias" {
  run bash -c 'printf "{\"a\":1}" | ./jp --query-alias alias_k037 @'
  [ "$status" -eq 1 ]
}
