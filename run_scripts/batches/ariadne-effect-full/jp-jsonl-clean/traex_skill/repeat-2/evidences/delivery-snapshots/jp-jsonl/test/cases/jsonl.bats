@test "JSONL evaluates each line" {
  output=$(printf '{"name":"Ada"}\n{"name":"Lin"}\n' | ./jp --jsonl name 2>/dev/null)
  [ "$output" == $'"Ada"\n"Lin"' ]
}

@test "JSONL prints null for missing result" {
  output=$(printf '{}\n' | ./jp --jsonl missing 2>/dev/null)
  [ "$output" == "null" ]
}

@test "JSONL skip continues past bad line and returns nonzero" {
  status=0
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' \
    | ./jp --jsonl --on-error=skip name > "$BATS_TMPDIR/out" 2> "$BATS_TMPDIR/err" \
    || status=$?
  [ "$status" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == $'"Ada"\n"Lin"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "parse error" "$BATS_TMPDIR/err"
}

@test "JSONL default stop halts at bad line" {
  status=0
  printf '{"name":"Ada"}\n{bad\n{"name":"Lin"}\n' \
    | ./jp --jsonl name > "$BATS_TMPDIR/out" 2> "$BATS_TMPDIR/err" \
    || status=$?
  [ "$status" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == '"Ada"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
}

@test "JSONL skip recovers after over-long record" {
  status=0
  printf '12\r\n345\r\n6' \
    | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ > "$BATS_TMPDIR/out" 2> "$BATS_TMPDIR/err" \
    || status=$?
  [ "$status" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == $'12\n6' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "record too long" "$BATS_TMPDIR/err"
}

@test "JSONL rejects multiple values on one line" {
  status=0
  printf '{}{}\n' | ./jp --jsonl @ > "$BATS_TMPDIR/out" 2> "$BATS_TMPDIR/err" \
    || status=$?
  [ "$status" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == "" ]
  grep -q "line 1" "$BATS_TMPDIR/err"
  grep -q "parse error" "$BATS_TMPDIR/err"
}

@test "JSONL empty input succeeds" {
  printf '' | ./jp --jsonl name > "$BATS_TMPDIR/out" 2>/dev/null
  status=$?
  [ "$status" -eq 0 ]
  [ "$(cat "$BATS_TMPDIR/out")" == "" ]
}

@test "JSONL streams first result before EOF" {
  output=$({ printf '{"name":"Ada"}\n'; sleep 2; printf '{"name":"Lin"}\n'; } \
    | ./jp --jsonl name 2>/dev/null | head -n1)
  [ "$output" == '"Ada"' ]
}

@test "JSONL conflicts with --ast" {
  run ./jp --jsonl --ast foo
  [ "$status" -eq 1 ]
}

@test "JSONL conflicts with --unquoted" {
  run ./jp --jsonl -u foo
  [ "$status" -eq 1 ]
}

@test "--on-error requires --jsonl" {
  run ./jp --on-error=skip foo
  [ "$status" -eq 1 ]
}

@test "--max-record-bytes requires --jsonl" {
  run ./jp --max-record-bytes=100 foo
  [ "$status" -eq 1 ]
}

@test "legacy mode still works" {
  output=$(echo '{"foo": "bar"}' | ./jp foo 2>/dev/null)
  [ "$output" == '"bar"' ]
}
