@test "jsonl basic query" {
  output=$(printf '1\n2\n' | ./jp --jsonl @)
  [ "$output" == $'1\n2' ]
}

@test "jsonl outputs null for missing field" {
  run bash -c "printf '{}\n' | ./jp --jsonl missing"
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "jsonl skip skips bad lines and returns non-zero" {
  err="$BATS_TMPDIR/err-skip"
  run bash -c "printf '{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n' | ./jp --jsonl --on-error=skip name 2>'$err'"
  [ "$status" -eq 2 ]
  [ "$output" == $'"Ada"\n"Lin"' ]
  grep -q 'line 2' "$err"
}

@test "jsonl stop keeps prior output and stops" {
  err="$BATS_TMPDIR/err-stop"
  run bash -c "printf '{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n' | ./jp --jsonl name 2>'$err'"
  [ "$status" -eq 2 ]
  [ "$output" == '"Ada"' ]
  grep -q 'line 2' "$err"
}

@test "jsonl overlong line with CRLF recovers in skip mode" {
  err="$BATS_TMPDIR/err-overlong"
  run bash -c "printf '12\r\n345\r\n6' | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ 2>'$err'"
  [ "$status" -eq 2 ]
  [ "$output" == $'12\n6' ]
  grep -q 'line 2' "$err"
  grep -q 'overlong' "$err"
}

@test "jsonl rejects trailing data on a line" {
  err="$BATS_TMPDIR/err-trailing"
  run bash -c "printf '{}{}\n' | ./jp --jsonl @ 2>'$err'"
  [ "$status" -eq 2 ]
  [ "$output" == "" ]
  grep -q 'line 1' "$err"
}

@test "jsonl conflicts with --ast" {
  run bash -c "printf '1\n' | ./jp --jsonl --ast @"
  [ "$status" -eq 1 ]
}

@test "jsonl conflicts with --unquoted" {
  run bash -c "printf '1\n' | ./jp --jsonl -u @"
  [ "$status" -eq 1 ]
}

@test "jsonl --on-error requires --jsonl" {
  run bash -c "printf '1\n' | ./jp --on-error=skip @"
  [ "$status" -eq 1 ]
}

@test "jsonl --max-record-bytes requires --jsonl" {
  run bash -c "printf '1\n' | ./jp --max-record-bytes=2 @"
  [ "$status" -eq 1 ]
}

@test "jsonl invalid --max-record-bytes returns 1" {
  run bash -c "printf '1\n' | ./jp --jsonl --max-record-bytes=0 @"
  [ "$status" -eq 1 ]
}

@test "jsonl invalid --on-error returns 1" {
  run bash -c "printf '1\n' | ./jp --jsonl --on-error=bogus @"
  [ "$status" -eq 1 ]
}

@test "jsonl empty input returns 0" {
  run bash -c "printf '' | ./jp --jsonl @"
  [ "$status" -eq 0 ]
}

@test "jsonl reads input from file" {
  printf '1\n2\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" @
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl reads expression from file" {
  printf 'name' > "$BATS_TMPDIR/expr"
  run bash -c "printf '{\"name\":\"Ada\"}\n' | ./jp --jsonl -e '$BATS_TMPDIR/expr'"
  [ "$status" -eq 0 ]
  [ "$output" == '"Ada"' ]
}

@test "jsonl bad expression returns 1" {
  run bash -c "printf '1\n' | ./jp --jsonl 'bax[expre]ssion'"
  [ "$status" -eq 1 ]
}

@test "jsonl input file not found returns 1" {
  run ./jp --jsonl -f "$BATS_TMPDIR/nope.jsonl" @
  [ "$status" -eq 1 ]
}

@test "jsonl emits first record before EOF" {
  fifo="$BATS_TMPDIR/fifo-in"
  rm -f "$fifo"
  mkfifo "$fifo"
  ( printf '{"a":1}\n'; sleep 2; printf '{"a":2}\n' ) > "$fifo" &
  ./jp --jsonl a < "$fifo" > "$BATS_TMPDIR/out" &
  jp_pid=$!
  deadline=$((SECONDS + 1))
  while [ "$SECONDS" -lt "$deadline" ]; do
    grep -q '^1$' "$BATS_TMPDIR/out" 2>/dev/null && break
    sleep 0.05
  done
  grep -q '^1$' "$BATS_TMPDIR/out"
  kill "$jp_pid" 2>/dev/null || true
  wait "$jp_pid" 2>/dev/null || true
  rm -f "$fifo"
}
