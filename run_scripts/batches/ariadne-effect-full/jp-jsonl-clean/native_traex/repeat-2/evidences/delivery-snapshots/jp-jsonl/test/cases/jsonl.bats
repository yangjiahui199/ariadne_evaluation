@test "JSONL skip continues past bad lines" {
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" name 2>/dev/null || true)
  err=$(./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" name 2>&1 >/dev/null || true)
  [ "$out" == $'"Ada"\n"Lin"' ]
  echo "$err" | grep -q "line 2"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" name
  [ "$status" -eq 2 ]
}

@test "JSONL stop keeps output before bad line" {
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" name 2>/dev/null || true)
  err=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" name 2>&1 >/dev/null || true)
  [ "$out" == '"Ada"' ]
  echo "$err" | grep -q "line 2"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" name
  [ "$status" -eq 2 ]
}

@test "JSONL skip recovers after overlong line" {
  printf '12\r\n345\r\n6' > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl --max-record-bytes=2 --on-error=skip -f "$BATS_TMPDIR/input.jsonl" '@' 2>/dev/null || true)
  err=$(./jp --jsonl --max-record-bytes=2 --on-error=skip -f "$BATS_TMPDIR/input.jsonl" '@' 2>&1 >/dev/null || true)
  [ "$out" == $'12\n6' ]
  echo "$err" | grep -q "line 2"
  echo "$err" | grep -q "record too long"
  run ./jp --jsonl --max-record-bytes=2 --on-error=skip -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
}

@test "JSONL prints null results" {
  printf '{}\n' > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" missing 2>/dev/null || true)
  [ "$out" == "null" ]
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" missing
  [ "$status" -eq 0 ]
}

@test "JSONL rejects multiple values on one line" {
  printf '{}{}\n' > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" '@' 2>/dev/null || true)
  [ -z "$out" ]
  err=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" '@' 2>&1 >/dev/null || true)
  echo "$err" | grep -q "line 1"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
}

@test "JSONL empty input succeeds" {
  : > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" '@' 2>/dev/null || true)
  [ -z "$out" ]
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 0 ]
}

@test "JSONL handles CRLF and final line without newline" {
  printf '{"a":1}\r\n{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a 2>/dev/null || true)
  [ "$out" == $'1\n2' ]
}

@test "JSONL reads from file" {
  printf '{}\n{}\n' > "$BATS_TMPDIR/input.jsonl"
  out=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" missing 2>/dev/null || true)
  [ "$out" == $'null\nnull' ]
}

@test "JSONL accepts expression from file" {
  echo 'name' > "$BATS_TMPDIR/expr"
  out=$(printf '{"name":"Ada"}\n' | ./jp --jsonl -e "$BATS_TMPDIR/expr" 2>/dev/null || true)
  [ "$out" == '"Ada"' ]
}

@test "JSONL conflicts with --ast" {
  run ./jp --jsonl --ast '@' </dev/null
  [ "$status" -eq 1 ]
}

@test "JSONL conflicts with --unquoted" {
  run ./jp --jsonl -u '@' </dev/null
  [ "$status" -eq 1 ]
}

@test "JSONL rejects invalid on-error value" {
  run ./jp --jsonl --on-error=bogus '@' </dev/null
  [ "$status" -eq 1 ]
}

@test "JSONL rejects invalid max-record-bytes values" {
  run ./jp --jsonl --max-record-bytes=0 '@' </dev/null
  [ "$status" -eq 1 ]
  run ./jp --jsonl --max-record-bytes=67108865 '@' </dev/null
  [ "$status" -eq 1 ]
}

@test "New options require --jsonl" {
  run ./jp --on-error=skip '@' </dev/null
  [ "$status" -eq 1 ]
  run ./jp --max-record-bytes=10 '@' </dev/null
  [ "$status" -eq 1 ]
}

@test "JSONL does not change legacy single-value mode" {
  out=$(echo '{"foo": "bar"}' | ./jp foo)
  [ "$out" == '"bar"' ]
}
