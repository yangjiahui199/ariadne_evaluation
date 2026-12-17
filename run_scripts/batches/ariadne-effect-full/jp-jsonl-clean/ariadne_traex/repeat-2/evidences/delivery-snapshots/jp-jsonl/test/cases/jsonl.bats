@test "jsonl skip mode continues past a bad line and reports its physical line" {
  out=$(printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' | ./jp --jsonl --on-error=skip name 2>"$BATS_TMPDIR/err"; printf '%d' $? > "$BATS_TMPDIR/status")
  status=$(cat "$BATS_TMPDIR/status")
  [ "$status" -eq 2 ]
  [ "$out" == $'"Ada"\n"Lin"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "invalid JSON" "$BATS_TMPDIR/err"
}

@test "jsonl default stop mode keeps already emitted results and stops" {
  out=$(printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' | ./jp --jsonl name 2>"$BATS_TMPDIR/err"; printf '%d' $? > "$BATS_TMPDIR/status")
  status=$(cat "$BATS_TMPDIR/status")
  [ "$status" -eq 2 ]
  [ "$out" == '"Ada"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "invalid JSON" "$BATS_TMPDIR/err"
}

@test "jsonl recovers after an overlong record with bounded discard" {
  out=$(printf '12\r\n345\r\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ 2>"$BATS_TMPDIR/err"; printf '%d' $? > "$BATS_TMPDIR/status")
  status=$(cat "$BATS_TMPDIR/status")
  [ "$status" -eq 2 ]
  [ "$out" == $'12\n6' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "too long" "$BATS_TMPDIR/err"
}

@test "jsonl outputs null and exits zero for a missing key" {
  out=$(printf '{}\n' | ./jp --jsonl missing 2>"$BATS_TMPDIR/err")
  status=$?
  [ "$status" -eq 0 ]
  [ "$out" == 'null' ]
  [ ! -s "$BATS_TMPDIR/err" ]
}

@test "jsonl reports a line with multiple JSON values as invalid JSON" {
  out=$(printf '{}{}\n' | ./jp --jsonl missing 2>"$BATS_TMPDIR/err"; printf '%d' $? > "$BATS_TMPDIR/status")
  status=$(cat "$BATS_TMPDIR/status")
  [ "$status" -eq 2 ]
  [ -z "$out" ]
  grep -q "line 1" "$BATS_TMPDIR/err"
  grep -q "invalid JSON" "$BATS_TMPDIR/err"
}

@test "jsonl empty input succeeds" {
  out=$(printf '' | ./jp --jsonl foo 2>"$BATS_TMPDIR/err")
  status=$?
  [ "$status" -eq 0 ]
  [ -z "$out" ]
}

@test "jsonl can be combined with compact" {
  out=$(printf '{"a":[1,2]}\n' | ./jp --jsonl -c a 2>"$BATS_TMPDIR/err")
  status=$?
  [ "$status" -eq 0 ]
  [ "$out" == '[1,2]' ]
}

@test "jsonl conflicts with ast" {
  run ./jp --jsonl --ast foo
  [ "$status" -eq 1 ]
}

@test "jsonl conflicts with unquoted" {
  run ./jp --jsonl --unquoted foo
  [ "$status" -eq 1 ]
}

@test "on-error requires jsonl" {
  run ./jp --on-error=skip foo
  [ "$status" -eq 1 ]
}

@test "max-record-bytes requires jsonl" {
  run ./jp --max-record-bytes=10 foo
  [ "$status" -eq 1 ]
}

@test "jsonl rejects an out-of-range max-record-bytes" {
  run ./jp --jsonl --max-record-bytes=0 foo
  [ "$status" -eq 1 ]
}
