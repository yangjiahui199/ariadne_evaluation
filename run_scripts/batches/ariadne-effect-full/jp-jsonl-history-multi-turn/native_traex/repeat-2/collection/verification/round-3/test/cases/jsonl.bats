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

@test "JSONL reports bad JSON with physical line number and exit 2" {
  run bash -c "printf '{\"foo\": 1}\n\n{bad}\n' | ./jp --jsonl foo"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 3"
}

@test "JSONL --on-error=stop stops at first bad record and exits 2" {
  run bash -c "printf '{\"foo\": \"first\"}\n{bad}\n{\"foo\": \"third\"}\n' | ./jp --jsonl --on-error=stop foo"
  [ "$status" -eq 2 ]
  echo "$output" | grep '"first"'
  echo "$output" | grep "line 2"
  ! echo "$output" | grep '"third"'
}

@test "JSONL --on-error=skip continues past bad records and exits 2" {
  run bash -c "printf '{\"foo\": \"first\"}\n{bad}\n{\"foo\": \"third\"}\n' | ./jp --jsonl --on-error=skip foo"
  [ "$status" -eq 2 ]
  echo "$output" | grep '"first"'
  echo "$output" | grep '"third"'
  echo "$output" | grep "line 2"
}

@test "JSONL --on-error=skip with no errors exits 0" {
  run bash -c "printf '{\"foo\": 1}\n{\"foo\": 2}\n' | ./jp --jsonl --on-error=skip foo"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL rejects an invalid --on-error value with exit 1" {
  run ./jp --jsonl --on-error=bogus foo
  [ "$status" -eq 1 ]
}
