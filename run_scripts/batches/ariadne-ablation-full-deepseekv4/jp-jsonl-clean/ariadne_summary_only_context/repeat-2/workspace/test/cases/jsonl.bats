#!/usr/bin/env bats

setup() {
  JP_IN="$BATS_TMPDIR/jsonl-input"
  JP_OUT="$BATS_TMPDIR/jsonl-stdout"
  JP_ERR="$BATS_TMPDIR/jsonl-stderr"
}

# Run jp in --jsonl mode with JP_IN as stdin, capturing stdout and stderr
# separately so tests can assert on both, and returning jp's exit code.
jp_jsonl() {
  ./jp --jsonl "$@" < "$JP_IN" > "$JP_OUT" 2> "$JP_ERR"
}

@test "jsonl: basic streaming query from stdin" {
  printf '{"a":1}\n{"a":2}\n' > "$JP_IN"
  run jp_jsonl a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = $'1\n2' ]
}

@test "jsonl: query from -f/--filename" {
  printf '{"a":1}\n{"a":2}\n' > "$JP_IN"
  run jp_jsonl -f "$JP_IN" a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = $'1\n2' ]
}

@test "jsonl: CRLF line separators" {
  printf '{"a":1}\r\n{"a":2}\r\n' > "$JP_IN"
  run jp_jsonl a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = $'1\n2' ]
}

@test "jsonl: final line without trailing newline" {
  printf '{"a":1}\n{"a":2}' > "$JP_IN"
  run jp_jsonl a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = $'1\n2' ]
}

@test "jsonl: blank lines are skipped" {
  printf '{"a":1}\n\n  \t\n{"a":2}\n' > "$JP_IN"
  run jp_jsonl a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = $'1\n2' ]
}

@test "jsonl: null result is printed" {
  printf '{"a":1}\n{"b":2}\n' > "$JP_IN"
  run jp_jsonl a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = $'1\nnull' ]
}

@test "jsonl: expression syntax error fails before reading input" {
  run ./jp --jsonl 'a[' < /dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "SyntaxError"
}

@test "jsonl: -e/--expr-file combined with --jsonl" {
  printf 'a\n' > "$BATS_TMPDIR/expr"
  printf '{"a":1}\n' > "$JP_IN"
  run jp_jsonl -e "$BATS_TMPDIR/expr" -f "$JP_IN"
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = "1" ]
}

@test "jsonl: -c is allowed and output is compact" {
  printf '{"a":{"b":1}}\n' > "$JP_IN"
  run jp_jsonl -c a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = '{"b":1}' ]
}

@test "jsonl: conflicts with --ast" {
  run ./jp --jsonl --ast a
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "ast"
}

@test "jsonl: conflicts with enabled -u/--unquoted" {
  printf '{"a":"x"}\n' > "$JP_IN"
  run jp_jsonl -u a
  [ "$status" -eq 1 ]
  grep -q "unquoted" "$JP_ERR"
  # Without -u (and no JP_UNQUOTED) there is no conflict.
  run jp_jsonl a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = '"x"' ]
}

@test "jsonl: conflicts with JP_UNQUOTED environment variable" {
  printf '{"a":"x"}\n' > "$JP_IN"
  JP_UNQUOTED=true run jp_jsonl a
  [ "$status" -eq 1 ]
  grep -q "unquoted" "$JP_ERR"
}

@test "jsonl: bad record stops by default (exit 2)" {
  printf '{"a":1}\nnot-json\n{"a":3}\n' > "$JP_IN"
  run jp_jsonl a
  [ "$status" -eq 2 ]
  [ "$(cat "$JP_OUT")" = "1" ]
  grep -q "line 2" "$JP_ERR"
  grep -q "invalid JSON" "$JP_ERR"
}

@test "jsonl: --on-error=skip skips bad records (exit 0)" {
  printf '{"a":1}\nnot-json\n{"a":3}\n' > "$JP_IN"
  run jp_jsonl --on-error=skip a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = $'1\n3' ]
  grep -q "line 2" "$JP_ERR"
}

@test "jsonl: --on-error rejects invalid values" {
  run ./jp --jsonl --on-error=bogus a
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "stop"
  echo "$output" | grep -q "skip"
}

@test "jsonl: --max-record-bytes range validation" {
  run ./jp --jsonl --max-record-bytes=0 a
  [ "$status" -eq 1 ]
  run ./jp --jsonl --max-record-bytes=67108865 a
  [ "$status" -eq 1 ]
  run ./jp --jsonl --max-record-bytes=67108864 a < /dev/null
  [ "$status" -eq 0 ]
}

@test "jsonl: overlong record stops (exit 2)" {
  printf '{"a":1}\n{"a":12345678901234567890}\n' > "$JP_IN"
  run jp_jsonl --max-record-bytes=16 a
  [ "$status" -eq 2 ]
  [ "$(cat "$JP_OUT")" = "1" ]
  grep -q "line 2" "$JP_ERR"
  grep -q "record too long" "$JP_ERR"
}

@test "jsonl: overlong record skipped with bounded discard (exit 0)" {
  printf '{"a":12345678901234567890}\n{"a":2}\n' > "$JP_IN"
  run jp_jsonl --on-error=skip --max-record-bytes=16 a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = "2" ]
  grep -q "line 1" "$JP_ERR"
  grep -q "record too long" "$JP_ERR"
}

@test "jsonl: length checked before blank line classification" {
  spaces=$(printf '%20s' '')
  printf '%s\n{"a":2}\n' "$spaces" > "$JP_IN"
  run jp_jsonl --max-record-bytes=16 a
  [ "$status" -eq 2 ]
  grep -q "line 1" "$JP_ERR"
  grep -q "record too long" "$JP_ERR"

  run jp_jsonl --on-error=skip --max-record-bytes=16 a
  [ "$status" -eq 0 ]
  [ "$(cat "$JP_OUT")" = "2" ]
  grep -q "record too long" "$JP_ERR"
}

@test "jsonl: --on-error and --max-record-bytes require --jsonl" {
  run ./jp --on-error=skip a
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "jsonl"
  run ./jp --max-record-bytes=16 a
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "jsonl"
}
