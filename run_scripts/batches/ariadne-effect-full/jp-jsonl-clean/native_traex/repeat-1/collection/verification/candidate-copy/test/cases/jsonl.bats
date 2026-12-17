@test "JSONL: evaluates each input line" {
  run bash -c 'printf "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n" | ./jp --jsonl name'
  [ "$status" -eq 0 ]
  [ "$output" == "$(printf '"Ada"\n"Lin"')" ]
}

@test "JSONL: prints null result" {
  run bash -c 'echo "{}" | ./jp --jsonl missing'
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "JSONL: empty input succeeds" {
  run bash -c 'printf "" | ./jp --jsonl @'
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "JSONL: skips blank lines" {
  run bash -c 'printf "\n  \t \n{\"a\":1}\n\n{\"a\":2}\n" | ./jp --jsonl a'
  [ "$status" -eq 0 ]
  [ "$output" == "$(printf '1\n2')" ]
}

@test "JSONL: stop on bad line keeps prior output" {
  run bash -c 'printf "{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n" | ./jp --jsonl name'
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  echo "$output" | grep "invalid JSON"
  out=$(printf '{"name":"Ada"}\n{bad\n{"name":"Lin"}\n' | ./jp --jsonl name 2>/dev/null || true)
  [ "$out" == '"Ada"' ]
}

@test "JSONL: skip continues past bad line" {
  run bash -c 'printf "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n" | ./jp --jsonl --on-error=skip name'
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  out=$(printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' | ./jp --jsonl --on-error=skip name 2>/dev/null || true)
  [ "$out" == "$(printf '"Ada"\n"Lin"')" ]
}

@test "JSONL: overlong line recovery with skip" {
  run bash -c 'printf "12\n345\n6" | ./jp --jsonl --on-error=skip --max-record-bytes=2 @'
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  echo "$output" | grep "record too long"
  out=$(printf '12\n345\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ 2>/dev/null || true)
  [ "$out" == "$(printf '12\n6')" ]
}

@test "JSONL: overlong line recovery with CRLF" {
  run bash -c 'printf "12\r\n345\r\n6" | ./jp --jsonl --on-error=skip --max-record-bytes=2 @'
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  echo "$output" | grep "record too long"
  out=$(printf '12\r\n345\r\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ 2>/dev/null || true)
  [ "$out" == "$(printf '12\n6')" ]
}

@test "JSONL: multiple values on one line is a bad record" {
  run bash -c 'echo "{}{}" | ./jp --jsonl @'
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 1"
  echo "$output" | grep "invalid JSON"
  out=$(echo '{}{}' | ./jp --jsonl @ 2>/dev/null || true)
  [ "$out" == "" ]
}

@test "JSONL: rejects --ast" {
  run ./jp --jsonl --ast @
  [ "$status" -eq 1 ]
  echo "$output" | grep "\-\-ast"
}

@test "JSONL: rejects --unquoted" {
  run ./jp --jsonl -u @
  [ "$status" -eq 1 ]
  echo "$output" | grep "\-\-unquoted"
}

@test "Legacy: rejects --on-error without --jsonl" {
  run ./jp --on-error=skip @
  [ "$status" -eq 1 ]
  echo "$output" | grep "only be used with --jsonl"
}

@test "Legacy: rejects --max-record-bytes without --jsonl" {
  run ./jp --max-record-bytes=10 @
  [ "$status" -eq 1 ]
  echo "$output" | grep "only be used with --jsonl"
}

@test "JSONL: reads input from file" {
  printf '{"name":"Ada"}\n{"name":"Lin"}\n' > "$BATS_TMPDIR/jsonl-input.json"
  run ./jp --jsonl -f "$BATS_TMPDIR/jsonl-input.json" name
  [ "$status" -eq 0 ]
  [ "$output" == "$(printf '"Ada"\n"Lin"')" ]
}

@test "JSONL: reads expression from file" {
  echo 'name' > "$BATS_TMPDIR/jsonl-expr"
  run bash -c 'printf "{\"name\":\"Ada\"}\n" | ./jp --jsonl -e '"$BATS_TMPDIR"'/jsonl-expr'
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "JSONL: compatible with --compact" {
  run bash -c 'echo "{\"foo\":{\"bar\":1}}" | ./jp --jsonl -c foo'
  [ "$status" -eq 0 ]
  [ "$output" == '{"bar":1}' ]
}

@test "Legacy: basic search still works" {
  output=$(echo '{"foo": "bar"}' | ./jp foo)
  [ "$output" == '"bar"' ]
}
