@test "jsonl: basic streaming from stdin" {
  output=$(printf '{"name":"Ada"}\n{"name":"Lin"}\n' | ./jp --jsonl name 2>/dev/null)
  [ "$output" == $'"Ada"\n"Lin"' ]
}

@test "jsonl: skip bad line and continue" {
  run bash -c "printf '{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n' | ./jp --jsonl --on-error=skip name 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == $'"Ada"\n"Lin"' ]
}

@test "jsonl: skip reports physical line number" {
  run bash -c "printf '{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n' | ./jp --jsonl --on-error=skip name 2>&1 >/dev/null"
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "Line 2:"
}

@test "jsonl: default stop keeps previous output" {
  run bash -c "printf '{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n' | ./jp --jsonl name 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl: over-long line skipped with recovery (CRLF)" {
  run bash -c "printf '12\r\n345\r\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 '@' 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == $'12\n6' ]
}

@test "jsonl: over-long line reported" {
  run bash -c "printf '12\r\n345\r\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 '@' 2>&1 >/dev/null"
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "Line 2:"
}

@test "jsonl: null result is printed" {
  run bash -c "printf '{}\n' | ./jp --jsonl missing 2>/dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "jsonl: trailing garbage is a bad line" {
  run bash -c "printf '{}{}\n' | ./jp --jsonl '@' 2>&1 >/dev/null"
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "Line 1:"
}

@test "jsonl: empty input succeeds" {
  run bash -c "printf '' | ./jp --jsonl foo 2>/dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "jsonl: expression from file" {
  echo 'name' > "$BATS_TMPDIR/expr"
  run bash -c "printf '{\"name\":\"Ada\"}\n' | ./jp --jsonl -e \"$BATS_TMPDIR/expr\" 2>/dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl: read input from file" {
  printf '{"name":"Ada"}\n{"name":"Lin"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" name
  [ "$status" -eq 0 ]
  [ "$output" == $'"Ada"\n"Lin"' ]
}

@test "jsonl: compact flag is accepted" {
  run bash -c "printf '{\"name\":\"Ada\"}\n' | ./jp --jsonl -c name 2>/dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl: conflicts with ast" {
  run bash -c "printf '{}\n' | ./jp --jsonl --ast foo 2>/dev/null"
  [ "$status" -eq 1 ]
}

@test "jsonl: conflicts with unquoted" {
  run bash -c "printf '{}\n' | ./jp --jsonl -u foo 2>/dev/null"
  [ "$status" -eq 1 ]
}

@test "on-error without jsonl fails" {
  run bash -c "printf '{}\n' | ./jp --on-error=skip foo 2>/dev/null"
  [ "$status" -eq 1 ]
}

@test "max-record-bytes without jsonl fails" {
  run bash -c "printf '{}\n' | ./jp --max-record-bytes=5 foo 2>/dev/null"
  [ "$status" -eq 1 ]
}

@test "jsonl: invalid on-error value fails" {
  run bash -c "printf '{}\n' | ./jp --jsonl --on-error=bogus foo 2>/dev/null"
  [ "$status" -eq 1 ]
}

@test "jsonl: max-record-bytes below 1 fails" {
  run bash -c "printf '{}\n' | ./jp --jsonl --max-record-bytes=0 foo 2>/dev/null"
  [ "$status" -eq 1 ]
}

@test "jsonl: max-record-bytes above limit fails" {
  run bash -c "printf '{}\n' | ./jp --jsonl --max-record-bytes=67108865 foo 2>/dev/null"
  [ "$status" -eq 1 ]
}

@test "jsonl: whitespace-only line skipped" {
  run bash -c "printf '  \n{\"name\":\"Ada\"}\n' | ./jp --jsonl name 2>/dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl: evaluation error is a bad line" {
  run bash -c "printf '{\"foo\":\"x\"}\n' | ./jp --jsonl --on-error=skip 'sort(foo)' 2>&1 >/dev/null"
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "Line 1:"
}

@test "jsonl: no trailing newline" {
  run bash -c "printf '{\"name\":\"Ada\"}' | ./jp --jsonl name 2>/dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}
