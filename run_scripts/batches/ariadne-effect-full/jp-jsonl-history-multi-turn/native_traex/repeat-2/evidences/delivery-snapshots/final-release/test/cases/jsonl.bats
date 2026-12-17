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

@test "JSONL rejects an invalid --max-record-bytes value with exit 1" {
  run ./jp --jsonl --max-record-bytes=0 foo
  [ "$status" -eq 1 ]
  run ./jp --jsonl --max-record-bytes=67108865 foo
  [ "$status" -eq 1 ]
  run ./jp --jsonl --max-record-bytes=abc foo
  [ "$status" -eq 1 ]
}

@test "JSONL --max-record-bytes stops on overlong record and exits 2" {
  run bash -c "printf '1\n123456\n2\n' | ./jp --jsonl --max-record-bytes=5 @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  echo "$output" | grep "exceeds maximum byte length"
  ! echo "$output" | grep -E '^2$'
}

@test "JSONL --max-record-bytes skip recovers after overlong record" {
  run bash -c "printf '1\n123456\n2\n' | ./jp --jsonl --on-error=skip --max-record-bytes=5 @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  echo "$output" | grep '^2$'
}

@test "Old mode rejects --on-error with usage error exit 1" {
  run bash -c "echo '{\"foo\": 1}' | ./jp --on-error=skip foo"
  [ "$status" -eq 1 ]
  echo "$output" | grep -- "--on-error"
}

@test "Old mode rejects --max-record-bytes with usage error exit 1" {
  run bash -c "echo '{\"foo\": 1}' | ./jp --max-record-bytes=10 foo"
  [ "$status" -eq 1 ]
  echo "$output" | grep -- "--max-record-bytes"
}

@test "JSONL accepts expression from expr-file" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run bash -c "printf '{\"foo\": 1}\n' | ./jp --jsonl -e \"$BATS_TMPDIR/expr\""
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "JSONL rejects both positional and expr-file expressions" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" foo
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --ast with exit 1" {
  run ./jp --jsonl --ast foo
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --unquoted with exit 1" {
  run bash -c "printf '{\"foo\": 1}\n' | ./jp --jsonl --unquoted foo"
  [ "$status" -eq 1 ]
}

@test "JSONL accepts --unquoted=false" {
  run bash -c "printf '{\"foo\": \"bar\"}\n' | ./jp --jsonl --unquoted=false foo"
  [ "$status" -eq 0 ]
  [ "$output" == '"bar"' ]
}

@test "JSONL expression syntax error exits 1" {
  run ./jp --jsonl "bad[expr"
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias resolves the correct expression" {
  run bash -c "printf '{\"record\":{\"payload\":{\"f_7c63307562bc291e9770d2643d3e8dbc\":37}}}\n' | ./jp --jsonl --query-alias alias_k037"
  [ "$status" -eq 0 ]
  [ "$output" == "37" ]
}

@test "JSONL rejects an unknown --query-alias with exit 1" {
  run ./jp --jsonl --query-alias alias_k001
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias is mutually exclusive with a positional expression" {
  run ./jp --jsonl --query-alias alias_k037 foo
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias is mutually exclusive with -e/--expr-file" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl --query-alias alias_k037 -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias requires --jsonl" {
  run ./jp --query-alias alias_k037
  [ "$status" -eq 1 ]
}
