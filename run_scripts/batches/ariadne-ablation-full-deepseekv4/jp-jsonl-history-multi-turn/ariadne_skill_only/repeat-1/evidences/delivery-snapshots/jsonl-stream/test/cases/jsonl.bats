@test "JSONL reads records from stdin" {
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "JSONL reads records from a file" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  output=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a)
  [ "$output" == $'1\n2' ]
}

@test "JSONL emits null values" {
  output=$(printf 'null\n' | ./jp --jsonl '@')
  [ "$output" == "null" ]
}

@test "JSONL skips blank lines" {
  output=$(printf '{"a":1}\n\n   \n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "JSONL handles CRLF and missing final newline" {
  output=$(printf '{"a":1}\r\n{"a":2}' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "JSONL produces no output for empty input" {
  run ./jp --jsonl a < /dev/null
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "JSONL reports a non zero exit status for invalid JSON" {
  run sh -c 'printf "{\"a\":1}\nnot json\n" | ./jp --jsonl a'
  [ "$status" -ne 0 ]
}
