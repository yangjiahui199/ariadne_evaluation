@test "--jsonl appears in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-jsonl"
}

@test "--jsonl reads records from stdin in order" {
  run bash -c "printf '{\"foo\":1}\n{\"foo\":2}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl reads records from file" {
  printf '{"foo":1}\n{"foo":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl prints a null record" {
  run bash -c "printf 'null\n' | ./jp --jsonl @"
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "--jsonl prints a null field result" {
  run bash -c "printf '{\"foo\":null}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "--jsonl skips blank lines" {
  run bash -c "printf '{\"foo\":1}\n\n  \n{\"foo\":2}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl bad json exits non-zero and reports the physical line number" {
  run bash -c "printf '{\"foo\":1}\nnot json\n' | ./jp --jsonl foo"
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
  echo "$output" | grep "line 2"
}

@test "--jsonl counts blank lines toward the error line number" {
  run bash -c "printf '\n\nnot json\n' | ./jp --jsonl @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 3"
}

@test "--jsonl handles CRLF line endings" {
  run bash -c "printf '{\"foo\":1}\r\n{\"foo\":2}\r\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl handles a final line without a newline" {
  run bash -c "printf '{\"foo\":1}\n{\"foo\":2}' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl empty input produces no output and exits 0" {
  run bash -c "printf '' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "--jsonl invalid expression fails non-zero before reading input" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl 'foo['"
  [ "$status" -eq 1 ]
}

@test "--on-error appears in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-on-error"
}

@test "--jsonl --on-error=stop keeps prior output and exits 2 on first error" {
  run bash -c "printf '{\"foo\":1}\nnot json\n{\"foo\":2}\n' | ./jp --jsonl --on-error=stop foo"
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
  echo "$output" | grep "line 2"
  # Only the first record and the error line are emitted; the record after the
  # error must not be processed.
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl default on-error behaves like stop" {
  run bash -c "printf '{\"foo\":1}\nnot json\n{\"foo\":2}\n' | ./jp --jsonl foo"
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
  echo "$output" | grep "line 2"
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl --on-error=skip continues and exits 2 after record error" {
  run bash -c "printf '{\"foo\":1}\nnot json\n{\"foo\":2}\n' | ./jp --jsonl --on-error=skip foo"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  # Both valid records are still emitted (the error line is interleaved).
  echo "$output" | grep -qx "1"
  echo "$output" | grep -qx "2"
}

@test "--jsonl --on-error=skip exits 0 when no record error" {
  run bash -c "printf '{\"foo\":1}\n{\"foo\":2}\n' | ./jp --jsonl --on-error=skip foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
}

@test "--jsonl --on-error=bogus exits 1" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl --on-error=bogus foo"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}

@test "--jsonl reports physical line number for multiple JSON values" {
  run bash -c "printf '1 2\n' | ./jp --jsonl @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 1"
}

@test "--jsonl reports physical line number for trailing garbage" {
  run bash -c "printf '1 xyz\n' | ./jp --jsonl @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 1"
}

@test "--jsonl reports physical line number for evaluation error" {
  run bash -c "printf '{\"foo\":1}\n42\n' | ./jp --jsonl 'length(@)'"
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
  echo "$output" | grep "line 2"
}

@test "--max-record-bytes appears in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-max-record-bytes"
}

@test "--jsonl --max-record-bytes allows a record at the limit" {
  run bash -c "printf '1234\n' | ./jp --jsonl --max-record-bytes=4 @"
  [ "$status" -eq 0 ]
  [ "$output" == "1234" ]
}

@test "--jsonl --max-record-bytes rejects a record over the limit" {
  run bash -c "printf '12345\n' | ./jp --jsonl --max-record-bytes=4 @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 1"
}

@test "--jsonl --max-record-bytes does not count CRLF toward length" {
  run bash -c "printf '1234\r\n' | ./jp --jsonl --max-record-bytes=4 @"
  [ "$status" -eq 0 ]
  [ "$output" == "1234" ]
}

@test "--jsonl --max-record-bytes checks over-long blank lines" {
  run bash -c "printf '1234\n     \n' | ./jp --jsonl --max-record-bytes=4 @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "--jsonl --max-record-bytes stop keeps prior output and exits 2" {
  run bash -c "printf '1\n12345\n2\n' | ./jp --jsonl --max-record-bytes=4 @"
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
  echo "$output" | grep "line 2"
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl --max-record-bytes skip recovers and exits 2" {
  run bash -c "printf '1\n12345\n2\n' | ./jp --jsonl --max-record-bytes=4 --on-error=skip @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
  echo "$output" | grep -qx "1"
  echo "$output" | grep -qx "2"
}

@test "--jsonl --max-record-bytes invalid value exits 1" {
  for v in 0 -1 67108865 abc; do
    run bash -c "printf '1\n' | ./jp --jsonl --max-record-bytes=$v @"
    [ "$status" -eq 1 ]
    [ -n "$output" ]
  done
}

@test "legacy mode rejects --on-error" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --on-error=stop foo"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}

@test "legacy mode rejects --max-record-bytes" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --max-record-bytes=1048576 foo"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}

@test "--jsonl accepts expression from file (-e)" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run bash -c "printf '{\"foo\":1}\n{\"foo\":2}\n' | ./jp --jsonl -e \"$BATS_TMPDIR/expr\""
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl accepts expression from file (--expr-file)" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run bash -c "printf '{\"foo\":1}\n{\"foo\":2}\n' | ./jp --jsonl --expr-file \"$BATS_TMPDIR/expr\""
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl rejects both --expr-file and a positional expression" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl -e \"$BATS_TMPDIR/expr\" foo"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}

@test "--jsonl invalid expression exits 1 with non-empty stderr" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl 'foo['"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}

@test "--jsonl rejects --ast" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl --ast foo"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}

@test "--jsonl rejects an enabled --unquoted" {
  for flag in --unquoted --unquoted=true; do
    run bash -c "printf '{\"foo\":\"bar\"}\n' | ./jp --jsonl $flag foo"
    [ "$status" -eq 1 ]
    [ -n "$output" ]
  done
}

@test "--jsonl --unquoted=false is allowed and prints compact JSON" {
  run bash -c "printf '{\"foo\":\"bar\"}\n' | ./jp --jsonl --unquoted=false foo"
  [ "$status" -eq 0 ]
  [ "$output" == '"bar"' ]
}

@test "--query-alias appears in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-query-alias"
}

@test "--jsonl --query-alias maps each supported alias to its expression" {
  input='{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":"a","f_c8720bffcec25512f88bd5f401cb0ed0":"b","f_969998fa68ffb5e4c030958b7bf68743":"c"}}}'
  run bash -c "printf '%s\n' '$input' | ./jp --jsonl --query-alias=alias_k037"
  [ "$status" -eq 0 ]
  [ "$output" == '"a"' ]
  run bash -c "printf '%s\n' '$input' | ./jp --jsonl --query-alias=alias_k081"
  [ "$status" -eq 0 ]
  [ "$output" == '"b"' ]
  run bash -c "printf '%s\n' '$input' | ./jp --jsonl --query-alias=alias_k109"
  [ "$status" -eq 0 ]
  [ "$output" == '"c"' ]
}

@test "--jsonl --query-alias unknown exits 1" {
  for alias in alias_k001 bogus; do
    run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl --query-alias=$alias"
    [ "$status" -eq 1 ]
    [ -n "$output" ]
  done
}

@test "--jsonl --query-alias conflicts with a positional expression" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl --query-alias=alias_k037 foo"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}

@test "--jsonl --query-alias conflicts with --expr-file" {
  printf 'foo' > "$BATS_TMPDIR/expr"
  for flag in -e --expr-file; do
    run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl --query-alias=alias_k037 $flag \"$BATS_TMPDIR/expr\""
    [ "$status" -eq 1 ]
    [ -n "$output" ]
  done
}

@test "legacy mode rejects --query-alias" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --query-alias=alias_k037 foo"
  [ "$status" -eq 1 ]
  [ -n "$output" ]
}
