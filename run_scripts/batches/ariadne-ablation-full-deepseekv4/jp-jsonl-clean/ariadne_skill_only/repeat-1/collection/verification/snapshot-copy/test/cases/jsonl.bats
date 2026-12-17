# JSON Lines streaming mode tests.

@test "jsonl emits one compact result per record" {
  output=$(printf '{"foo":"a"}\n{"foo":"b"}\n' | ./jp --jsonl foo)
  [ "$output" = '"a"
"b"' ]
}

@test "jsonl emits null result with zero exit" {
  run bash -c 'printf "%s\n" "{\"a\":1}" | ./jp --jsonl missing'
  [ "$status" -eq 0 ]
  [ "$output" = "null" ]
}

@test "jsonl empty input exits zero" {
  run bash -c './jp --jsonl foo </dev/null'
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "jsonl handles crlf and final line without newline" {
  output=$(printf '{"foo":"a"}\r\n{"foo":"b"}' | ./jp --jsonl foo)
  [ "$output" = '"a"
"b"' ]
}

@test "jsonl skips blank lines" {
  output=$(printf '{"foo":"a"}\n\n   \n{"foo":"b"}\n' | ./jp --jsonl foo)
  [ "$output" = '"a"
"b"' ]
}

@test "jsonl stop on bad line reports line and exits two" {
  run bash -c 'printf "%s\n" "{\"foo\":\"a\"}" "not json" "{\"foo\":\"c\"}" | ./jp --jsonl foo'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q '"a"'
  echo "$output" | grep -q 'line 2: invalid-json'
  ! echo "$output" | grep -q '"c"'
}

@test "jsonl skip on bad line continues and exits two" {
  run bash -c 'printf "%s\n" "{\"foo\":\"a\"}" "not json" "{\"foo\":\"c\"}" | ./jp --jsonl --on-error=skip foo'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q '"a"'
  echo "$output" | grep -q '"c"'
  echo "$output" | grep -q 'line 2: invalid-json'
}

@test "jsonl skip over-length recovery exits two" {
  run bash -c 'printf "%s\n" "{\"foo\":\"a\"}" "123456789012" "{\"foo\":\"c\"}" | ./jp --jsonl --on-error=skip --max-record-bytes=11 foo'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q '"a"'
  echo "$output" | grep -q '"c"'
  echo "$output" | grep -q 'line 2: over-length'
}

@test "jsonl multi-value bad line has empty stdout and exits two" {
  err="$BATS_TMPDIR/jp-jsonl-multi.err"
  run bash -c 'exec 2>"$1"; printf "%s\n" "{\"foo\":\"a\"} {\"foo\":\"b\"}" | ./jp --jsonl foo' _ "$err"
  [ "$status" -eq 2 ]
  [ -z "$output" ]
  grep -q 'line 1: invalid-json' "$err"
}

@test "jsonl evaluation error is a bad line" {
  run bash -c 'printf "%s\n" "{\"foo\":5}" "{\"foo\":\"abc\"}" | ./jp --jsonl --on-error=skip "length(foo)"'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q '^3$'
  echo "$output" | grep -q 'line 1: evaluation-error'
}

@test "jsonl emits first record before EOF" {
  run bash -c '
    set -e
    tmp="$(mktemp -d)"
    trap "rm -rf \"$tmp\"" EXIT
    mkfifo "$tmp/in"
    ./jp --jsonl foo < "$tmp/in" > "$tmp/out" &
    jp_pid=$!
    ( printf "{\"foo\":\"a\"}\n"; sleep 1; printf "{\"foo\":\"b\"}\n" ) > "$tmp/in" &
    writer_pid=$!
    emitted=""
    for _ in $(seq 1 50); do
      if grep -q "\"a\"" "$tmp/out" 2>/dev/null; then emitted=1; break; fi
      sleep 0.1
    done
    wait "$writer_pid"
    wait "$jp_pid"
    [ "$emitted" = "1" ]
    [ "$(wc -l < "$tmp/out")" -eq 2 ]
    grep -q "\"b\"" "$tmp/out"
  '
  [ "$status" -eq 0 ]
}

@test "jsonl reads expression from file" {
  echo 'foo.bar' > "$BATS_TMPDIR/expr"
  output=$(printf '{"foo":{"bar":"baz"}}\n' | ./jp --jsonl --expr-file "$BATS_TMPDIR/expr")
  [ "$output" = '"baz"' ]
}

@test "jsonl reads input from file" {
  printf '{"foo":"a"}\n{"foo":"b"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" = '"a"
"b"' ]
}

@test "jsonl rejects on-error without jsonl" {
  run bash -c 'printf "%s\n" "{}" | ./jp --on-error=skip foo'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects max-record-bytes without jsonl" {
  run bash -c 'printf "%s\n" "{}" | ./jp --max-record-bytes=100 foo'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects ast combination" {
  run bash -c 'printf "%s\n" "{}" | ./jp --jsonl --ast foo'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects unquoted combination" {
  run bash -c 'printf "%s\n" "{}" | ./jp --jsonl --unquoted foo'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects invalid on-error value" {
  run bash -c 'printf "%s\n" "{}" | ./jp --jsonl --on-error=bogus foo'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects out of range max-record-bytes" {
  run bash -c 'printf "%s\n" "{}" | ./jp --jsonl --max-record-bytes=0 foo'
  [ "$status" -eq 1 ]
}

@test "jsonl legacy mode still works" {
  output=$(echo '{"foo": "bar"}' | ./jp foo)
  [ "$output" = '"bar"' ]
}
