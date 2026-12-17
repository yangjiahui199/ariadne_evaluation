@test "jsonl skip example (acceptance example 1)" {
  input="$BATS_TMPDIR/input"
  err="$BATS_TMPDIR/err"
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' > "$input"
  set +e
  output=$(./jp --jsonl --on-error=skip -f "$input" name 2>"$err")
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" = $'"Ada"\n"Lin"' ]
  grep -q "line 2" "$err"
  grep -q "invalid JSON" "$err"
}

@test "jsonl stop example (acceptance example 1)" {
  input="$BATS_TMPDIR/input"
  err="$BATS_TMPDIR/err"
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' > "$input"
  set +e
  output=$(./jp --jsonl -f "$input" name 2>"$err")
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" = '"Ada"' ]
  grep -q "line 2" "$err"
}

@test "jsonl CRLF too-long example (acceptance example 2)" {
  input="$BATS_TMPDIR/input"
  err="$BATS_TMPDIR/err"
  printf '12\r\n345\r\n6' > "$input"
  set +e
  output=$(./jp --jsonl --on-error=skip --max-record-bytes=2 -f "$input" '@' 2>"$err")
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" = $'12\n6' ]
  grep -q "line 2" "$err"
  grep -q "record too long" "$err"
}

@test "jsonl null output (acceptance example 3)" {
  input="$BATS_TMPDIR/input"
  printf '{}\n' > "$input"
  output=$(./jp --jsonl -f "$input" missing 2>/dev/null)
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" = "null" ]
}

@test "jsonl trailing garbage (acceptance example 3)" {
  input="$BATS_TMPDIR/input"
  err="$BATS_TMPDIR/err"
  printf '{}{}\n' > "$input"
  set +e
  output=$(./jp --jsonl -f "$input" missing 2>"$err")
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" = "" ]
  grep -q "line 1" "$err"
  grep -q "invalid JSON" "$err"
}

@test "jsonl recovers after too-long record" {
  input="$BATS_TMPDIR/input"
  err="$BATS_TMPDIR/err"
  printf '1\n1234567\n2\n' > "$input"
  set +e
  output=$(./jp --jsonl --on-error=skip --max-record-bytes=5 -f "$input" '@' 2>"$err")
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" = $'1\n2' ]
  grep -q "line 2" "$err"
  grep -q "record too long" "$err"
}

@test "jsonl emits result before EOF" {
  fifo="$BATS_TMPDIR/jp-jsonl-pipe-$$"
  rm -f "$fifo"
  mkfifo "$fifo"
  ( printf '{"name":"Ada"}\n'; sleep 2 ) > "$fifo" &
  writer=$!
  output=$(timeout 1 ./jp --jsonl name < "$fifo" 2>/dev/null) || true
  kill "$writer" 2>/dev/null || true
  wait "$writer" 2>/dev/null || true
  rm -f "$fifo"
  [ "$output" = '"Ada"' ]
}

@test "jsonl conflicts with --ast" {
  run ./jp --jsonl --ast foo
  [ "$status" -eq 1 ]
}

@test "jsonl conflicts with --unquoted" {
  run ./jp --jsonl -u foo
  [ "$status" -eq 1 ]
}

@test "jsonl conflicts with JP_UNQUOTED env" {
  JP_UNQUOTED=true run ./jp --jsonl foo
  [ "$status" -eq 1 ]
}

@test "jsonl options rejected without --jsonl" {
  run ./jp --on-error=skip foo
  [ "$status" -eq 1 ]
  run ./jp --max-record-bytes=5 foo
  [ "$status" -eq 1 ]
}

@test "legacy mode unchanged" {
  output=$(echo '{"foo": "bar"}' | ./jp foo 2>/dev/null)
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" = '"bar"' ]
}
