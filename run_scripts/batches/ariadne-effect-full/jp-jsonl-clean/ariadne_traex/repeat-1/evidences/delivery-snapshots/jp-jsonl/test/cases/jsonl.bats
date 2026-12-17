@test "jsonl evaluates each record from stdin" {
  output=$(printf '{"name":"Ada"}\n{"name":"Lin"}\n' | ./jp --jsonl name)
  [ "$output" == $'"Ada"\n"Lin"' ]
}

@test "jsonl reads records from a file" {
  printf '{"name":"Ada"}\n{"name":"Lin"}\n' > "$BATS_TMPDIR/input.jsonl"
  output=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" name)
  [ "$output" == $'"Ada"\n"Lin"' ]
}

@test "jsonl handles CRLF and missing trailing newline" {
  output=$(printf '{"a":1}\r\n{"a":2}\r\n{"a":3}' | ./jp --jsonl a)
  [ "$output" == $'1\n2\n3' ]
}

@test "jsonl prints null results" {
  output=$(printf '{}\n' | ./jp --jsonl missing)
  [ "$output" == "null" ]
}

@test "jsonl skips blank lines" {
  output=$(printf '\n  \n{"a":1}\n\t\n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "jsonl stops on a bad record by default" {
  status=0
  printf '{"name":"Ada"}\n{bad\n{"name":"Lin"}\n' | ./jp --jsonl name >"$BATS_TMPDIR/out" 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == '"Ada"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "invalid JSON" "$BATS_TMPDIR/err"
}

@test "jsonl skip continues after a bad record but returns non-zero" {
  status=0
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' | ./jp --jsonl --on-error=skip name >"$BATS_TMPDIR/out" 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == $'"Ada"\n"Lin"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
}

@test "jsonl skip recovers after a too-long record" {
  status=0
  printf '12\r\n345\r\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ >"$BATS_TMPDIR/out" 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == $'12\n6' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "record too long" "$BATS_TMPDIR/err"
}

@test "jsonl rejects multiple JSON values on one line" {
  status=0
  printf '{}{}\n' | ./jp --jsonl @ >"$BATS_TMPDIR/out" 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 2 ]
  [ -z "$(cat "$BATS_TMPDIR/out")" ]
  grep -q "line 1" "$BATS_TMPDIR/err"
  grep -q "invalid JSON" "$BATS_TMPDIR/err"
}

@test "jsonl reports evaluation errors as bad records" {
  status=0
  printf '{"a":1}\n' | ./jp --jsonl 'sort(@)' >"$BATS_TMPDIR/out" 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 2 ]
  grep -q "line 1" "$BATS_TMPDIR/err"
  grep -q "evaluation error" "$BATS_TMPDIR/err"
}

@test "on-error without jsonl is rejected" {
  status=0
  ./jp --on-error=skip name </dev/null >/dev/null 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 1 ]
  grep -q -- "--jsonl" "$BATS_TMPDIR/err"
}

@test "max-record-bytes without jsonl is rejected" {
  status=0
  ./jp --max-record-bytes=5 name </dev/null >/dev/null 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 1 ]
  grep -q -- "--jsonl" "$BATS_TMPDIR/err"
}

@test "jsonl conflicts with --ast" {
  status=0
  ./jp --jsonl --ast foo </dev/null >/dev/null 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 1 ]
  grep -q -- "--ast" "$BATS_TMPDIR/err"
}

@test "jsonl conflicts with --unquoted" {
  status=0
  ./jp --jsonl -u foo </dev/null >/dev/null 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 1 ]
  grep -q -- "--unquoted" "$BATS_TMPDIR/err"
}

@test "jsonl rejects an invalid --on-error value" {
  status=0
  ./jp --jsonl --on-error=bad foo </dev/null >/dev/null 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 1 ]
  grep -q -- "--on-error" "$BATS_TMPDIR/err"
}

@test "jsonl rejects an out-of-range --max-record-bytes value" {
  status=0
  ./jp --jsonl --max-record-bytes=0 foo </dev/null >/dev/null 2>"$BATS_TMPDIR/err" || status=$?
  [ "$status" -eq 1 ]
  grep -q -- "--max-record-bytes" "$BATS_TMPDIR/err"
}
