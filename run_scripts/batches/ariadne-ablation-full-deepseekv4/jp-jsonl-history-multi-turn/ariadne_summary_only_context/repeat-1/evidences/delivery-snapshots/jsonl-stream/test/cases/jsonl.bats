@test "JSONL reads from stdin in order" {
  printf '%s\n' '{"a":1}' '{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL reads from file" {
  printf '%s\n' '{"a":1}' '{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL combines with expr-file" {
  printf '%s\n' '{"a":1}' '{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  echo 'a' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL prints null for missing keys" {
  printf '%s\n' '{"a":1}' '{"b":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
null" ]
}

@test "JSONL skips blank lines" {
  printf '{"a":1}\n\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL handles CRLF line endings" {
  printf '{"a":1}\r\n{"a":2}\r\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL handles final line without newline" {
  printf '{"a":1}\n{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL empty input exits 0 with no output" {
  printf '' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "JSONL bad expression fails before reading input" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl "bax[expre]ssion" < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
}

@test "JSONL bad JSON reports physical line number" {
  printf '{"a":1}\n\nnot json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -ne 0 ]
  echo "$output" | grep "line 3"
}

@test "JSONL bad JSON stops processing later lines" {
  printf '{"a":1}\nnot json\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -ne 0 ]
  [ "$output" == "1" ]
}
