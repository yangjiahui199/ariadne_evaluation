@test "jsonl: can search a basic record" {
  output=$(printf '{"name":"Ada"}\n' | ./jp --jsonl name)
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl: emits null for a missing field" {
  output=$(printf '{}\n' | ./jp --jsonl missing)
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" == 'null' ]
}

@test "jsonl: skip skips bad lines and continues" {
  set +e
  output=$(printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' | ./jp --jsonl --on-error=skip name 2>"$BATS_TMPDIR/jsonl-skip.err")
  status=$?
  set -e
  expected=$(printf '"Ada"\n"Lin"')
  [ "$status" -eq 2 ]
  [ "$output" == "$expected" ]
  grep -q "line 2" "$BATS_TMPDIR/jsonl-skip.err"
}

@test "jsonl: stop stops at the first bad line" {
  set +e
  output=$(printf '{"name":"Ada"}\n{bad\n{"name":"Lin"}\n' | ./jp --jsonl name 2>"$BATS_TMPDIR/jsonl-stop.err")
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" == '"Ada"' ]
  grep -q "line 2" "$BATS_TMPDIR/jsonl-stop.err"
}

@test "jsonl: enforces max-record-bytes and recovers in skip mode" {
  set +e
  output=$(printf '12\r\n345\r\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ 2>"$BATS_TMPDIR/jsonl-length.err")
  status=$?
  set -e
  expected=$(printf '12\n6')
  [ "$status" -eq 2 ]
  [ "$output" == "$expected" ]
  grep -q "line 2" "$BATS_TMPDIR/jsonl-length.err"
  grep -q "too long" "$BATS_TMPDIR/jsonl-length.err"
}

@test "jsonl: rejects multiple JSON values on one line" {
  set +e
  output=$(printf '{}{}\n' | ./jp --jsonl @ 2>"$BATS_TMPDIR/jsonl-garbage.err")
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ -z "$output" ]
  grep -q "line 1" "$BATS_TMPDIR/jsonl-garbage.err"
}

@test "jsonl: empty input succeeds" {
  output=$(printf '' | ./jp --jsonl name)
  status=$?
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "jsonl: reads expression from a file" {
  echo 'name' > "$BATS_TMPDIR/jsonl-expr"
  output=$(printf '{"name":"Ada"}\n' | ./jp --jsonl -e "$BATS_TMPDIR/jsonl-expr")
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl: reads input from a file" {
  printf '{"name":"Ada"}\n' > "$BATS_TMPDIR/jsonl-input.jsonl"
  output=$(./jp --jsonl -f "$BATS_TMPDIR/jsonl-input.jsonl" name)
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl: conflicts with --ast" {
  run ./jp --jsonl --ast foo
  [ "$status" -eq 1 ]
}

@test "jsonl: conflicts with --unquoted" {
  run ./jp --jsonl -u name
  [ "$status" -eq 1 ]
}

@test "jsonl: conflicts with JP_UNQUOTED environment variable" {
  run env JP_UNQUOTED=true ./jp --jsonl name
  [ "$status" -eq 1 ]
}

@test "jsonl: on-error requires --jsonl" {
  run ./jp --on-error=skip foo
  [ "$status" -eq 1 ]
}

@test "jsonl: max-record-bytes requires --jsonl" {
  run ./jp --max-record-bytes=2 foo
  [ "$status" -eq 1 ]
}

@test "jsonl: rejects an invalid --on-error value" {
  run ./jp --jsonl --on-error=bogus foo
  [ "$status" -eq 1 ]
}

@test "jsonl: rejects an out-of-range --max-record-bytes" {
  run ./jp --jsonl --max-record-bytes=0 foo
  [ "$status" -eq 1 ]
}

@test "jsonl: a bad expression returns exit code 1" {
  run ./jp --jsonl 'bax[expre]ssion'
  [ "$status" -eq 1 ]
}

@test "jsonl: an unreadable input file returns exit code 1" {
  run ./jp --jsonl -f /nonexistent/jsonl-input.jsonl name
  [ "$status" -eq 1 ]
}
