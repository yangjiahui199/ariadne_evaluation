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
