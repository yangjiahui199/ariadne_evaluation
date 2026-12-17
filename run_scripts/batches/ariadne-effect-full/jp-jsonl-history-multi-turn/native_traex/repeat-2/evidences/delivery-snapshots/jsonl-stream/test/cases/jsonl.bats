@test "Can search JSONL from stdin" {
  run bash -c "printf '{\"foo\": \"bar\"}\n{\"foo\": \"baz\"}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == $'"bar"\n"baz"' ]
}

@test "Can search JSONL from file" {
  printf '{"foo": "bar"}\n{"foo": "baz"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" == $'"bar"\n"baz"' ]
}

@test "JSONL emits null results" {
  run bash -c "printf 'null\n{\"foo\": 1}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == $'null\n1' ]
}

@test "JSONL skips blank lines but preserves input order" {
  run bash -c "printf '{\"foo\": 1}\n\n{\"foo\": 2}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL handles CRLF line endings" {
  run bash -c "printf '{\"foo\": 1}\r\n{\"foo\": 2}\r\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL handles a final line without trailing newline" {
  run bash -c "printf '{\"foo\": 1}' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "JSONL with empty input exits 0 and emits nothing" {
  run ./jp --jsonl -f /dev/null foo
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "JSONL reports bad JSON with physical line number and non-zero rc" {
  run bash -c "printf '{\"foo\": 1}\n\n{bad}\n' | ./jp --jsonl foo"
  [ "$status" -ne 0 ]
  echo "$output" | grep "line 3"
}
