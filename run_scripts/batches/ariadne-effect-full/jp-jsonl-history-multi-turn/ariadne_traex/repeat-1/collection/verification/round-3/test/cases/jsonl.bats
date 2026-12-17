@test "jsonl reads lines from stdin in order" {
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "jsonl prints null for missing key" {
  output=$(printf '{"a":1}\n{}\n' | ./jp --jsonl a)
  [ "$output" == $'1\nnull' ]
}

@test "jsonl reads input from file" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl skips blank lines" {
  printf '{"a":1}\n\n   \n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl reports physical line number on bad JSON" {
  printf '{"a":1}\n\nnot json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 3"
}

@test "jsonl supports CRLF line endings" {
  printf '{"a":1}\r\n{"a":2}\r\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl supports final line without trailing newline" {
  printf '{"a":1}\n{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl empty stdin produces no output and exits 0" {
  run ./jp --jsonl a </dev/null
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "jsonl empty file produces no output and exits 0" {
  : > "$BATS_TMPDIR/empty.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/empty.jsonl" a
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "jsonl bad JSON stops and skips later lines" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "1" ]
  echo "$output" | grep -q "line 2"
  ! echo "$output" | grep -q '^3$'
}

@test "jsonl bad expression fails before reading input" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" "bax[expre]ssion"
  [ "$status" -eq 1 ]
}

@test "jsonl output is compact" {
  printf '{"a":{"b":1}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == '{"b":1}' ]
}

@test "jsonl streams first record before stdin closes" {
  local fifo="$BATS_TMPDIR/jsonl_fifo"
  local out="$BATS_TMPDIR/jsonl_out"
  mkfifo "$fifo"
  ./jp --jsonl a <"$fifo" >"$out" 2>/dev/null &
  local jp_pid=$!
  exec 3>"$fifo"
  printf '{"a":1}\n' >&3
  local i=0
  while [ "$i" -lt 200 ]; do
    if grep -q '^1$' "$out" 2>/dev/null; then
      break
    fi
    sleep 0.01
    i=$((i + 1))
  done
  exec 3>&-
  wait "$jp_pid"
  [ "$(cat "$out")" == "1" ]
}

@test "old single-document mode still pretty prints by default" {
  output=$(printf '{"a":{"b":1}}' | ./jp a)
  [ "$output" == $'{\n  "b": 1\n}' ]
}

@test "jsonl --on-error=stop is accepted" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=stop -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl --on-error=skip skips record errors and exits 2" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "1" ]
  echo "$output" | grep -q "line 2"
  echo "$output" | grep -q '^3$'
}

@test "jsonl --on-error invalid value exits 1" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=bogus -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "on-error"
}

@test "jsonl multiple JSON values on one line reports line number" {
  printf '{"a":1}\n{"a":2} {"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 2"
}

@test "jsonl trailing garbage after JSON reports line number" {
  printf '{"a":1}\n{"a":2} x\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 2"
}

@test "jsonl evaluation error reports line number and exits 2" {
  printf '{"a":[1,2]}\n{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" 'length(a)'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 2"
}

@test "jsonl skip evaluation error continues and exits 2" {
  printf '{"a":[1,2]}\n{"a":1}\n{"a":[3]}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" 'length(a)'
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "2" ]
  echo "$output" | grep -q "line 2"
  echo "$output" | grep -q '^1$'
}

@test "jsonl write error exits 3" {
  run bash -c './jp --jsonl a >/dev/full <<< "{\"a\":1}"'
  [ "$status" -eq 3 ]
}
