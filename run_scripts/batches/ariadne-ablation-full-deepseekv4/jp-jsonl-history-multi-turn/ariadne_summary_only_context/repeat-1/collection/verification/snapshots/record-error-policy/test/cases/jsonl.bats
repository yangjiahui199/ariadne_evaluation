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
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 3"
}

@test "JSONL bad JSON stops processing later lines" {
  printf '{"a":1}\nnot json\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL default on-error stops and keeps prior output" {
  printf '{"a":1}\nnot json\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL --on-error=stop stops on bad JSON" {
  printf '{"a":1}\nnot json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=stop a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL --on-error=skip skips bad record and exits 2" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl --on-error=skip a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1
3" ]
}

@test "JSONL --on-error=skip reports bad line number" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL --on-error=skip no errors exits 0" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL invalid --on-error exits 1" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=bogus a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "on-error"
}

@test "JSONL multiple JSON values reports physical line" {
  printf '{"a":1}\n{"a":2} {"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL trailing garbage reports physical line" {
  printf '{"a":1}\n{"a":2}x\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL evaluation error reports physical line" {
  printf '{"a":[1,2]}\n{"a":5}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl 'length(a)' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}
