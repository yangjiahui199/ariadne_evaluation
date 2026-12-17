@test "JSON Lines basic stdin query" {
  run bash -c "printf '{\"a\":1}\n{\"a\":2}' | ./jp --jsonl a"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSON Lines input from file matches stdin" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSON Lines handles CRLF and missing final newline" {
  run bash -c "printf '{\"a\":1}\r\n{\"a\":2}' | ./jp --jsonl a"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSON Lines skips blank lines" {
  run bash -c "printf '{\"a\":1}\n   \n\n\t\n{\"a\":2}\n' | ./jp --jsonl a"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSON Lines outputs null for empty result" {
  run bash -c "printf '{\"a\":1}\n{\"b\":2}' | ./jp --jsonl a"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\nnull' ]
}

@test "JSON Lines outputs compact JSON" {
  run bash -c "printf '{\"a\":{\"b\":[1,2]}}\n' | ./jp --jsonl a"
  [ "$status" -eq 0 ]
  [ "$output" == '{"b":[1,2]}' ]
}

@test "JSON Lines accepts -c combination" {
  run bash -c "printf '{\"a\":{\"b\":1}}\n' | ./jp --jsonl -c a"
  [ "$status" -eq 0 ]
  [ "$output" == '{"b":1}' ]
}

@test "JSON Lines reads expression from file" {
  echo 'a' > "$BATS_TMPDIR/expr"
  run bash -c "printf '{\"a\":1}\n{\"a\":2}' | ./jp --jsonl -e '$BATS_TMPDIR/expr'"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSON Lines rejects multiple values in one line" {
  run bash -c "printf '{\"a\":1}{\"a\":2}\n' | ./jp --jsonl a >/dev/null"
  [ "$status" -eq 2 ]
  [[ "$output" == *"invalid-json"* ]]
  [[ "$output" == *"line 1"* ]]
}

@test "JSON Lines stop preserves earlier output" {
  run bash -c "printf '{\"a\":1}\nbad\n{\"a\":3}\n' | ./jp --jsonl --on-error=stop a 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSON Lines skip continues and exits non-zero" {
  run bash -c "printf '{\"a\":1}\nbad\n{\"a\":3}\n' | ./jp --jsonl --on-error=skip a 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n3' ]
}

@test "JSON Lines diagnostics use physical line numbers" {
  run bash -c "printf '{\"a\":1}\n   \nnot-json\n' | ./jp --jsonl a >/dev/null"
  [ "$status" -eq 2 ]
  [[ "$output" == *"line 3"* ]]
  [[ "$output" == *"invalid-json"* ]]
}

@test "JSON Lines reports evaluation errors" {
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --on-error=stop 'length(a)' >/dev/null"
  [ "$status" -eq 2 ]
  [[ "$output" == *"line 1"* ]]
  [[ "$output" == *"evaluation-error"* ]]
}

@test "JSON Lines max-record-bytes boundary" {
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --max-record-bytes=7 a 2>/dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --max-record-bytes=6 a >/dev/null"
  [ "$status" -eq 2 ]
  [[ "$output" == *"record-too-long"* ]]
}

@test "JSON Lines CRLF terminator does not count toward limit" {
  run bash -c "printf '{\"a\":1}\r\n' | ./jp --jsonl --max-record-bytes=7 a"
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "JSON Lines skip recovers after an overlong line" {
  run bash -c "printf '{\"a\":1}\n{\"a\":123456789}\n{\"a\":2}\n' | ./jp --jsonl --on-error=skip --max-record-bytes=10 a 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n2' ]
}

@test "JSON Lines rejects out of range max-record-bytes" {
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --max-record-bytes=0 a"
  [ "$status" -eq 1 ]
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --max-record-bytes=67108865 a"
  [ "$status" -eq 1 ]
}

@test "JSON Lines rejects invalid on-error value" {
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --on-error=bogus a"
  [ "$status" -eq 1 ]
}

@test "JSON Lines conflicts with --ast" {
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl --ast a"
  [ "$status" -eq 1 ]
  [[ "$output" == *"--ast"* ]]
}

@test "JSON Lines conflicts with -u" {
  run bash -c "printf '{\"a\":1}\n' | ./jp --jsonl -u a"
  [ "$status" -eq 1 ]
}

@test "JSON Lines conflicts with JP_UNQUOTED environment" {
  run bash -c "printf '{\"a\":1}\n' | JP_UNQUOTED=true ./jp --jsonl a"
  [ "$status" -eq 1 ]
}

@test "JSON Lines reports result encoding failure as exit 3" {
  run bash -c "printf '{\"a\":[1e308,1e308]}\n' | ./jp --jsonl 'sum(a)' >/dev/null"
  [ "$status" -eq 3 ]
  [[ "$output" == *"marshalling"* ]]
}

@test "JSON Lines options require --jsonl" {
  run bash -c "echo '{\"a\":1}' | ./jp --on-error=skip a"
  [ "$status" -eq 1 ]
  [[ "$output" == *"--jsonl"* ]]
  run bash -c "echo '{\"a\":1}' | ./jp --max-record-bytes=16 a"
  [ "$status" -eq 1 ]
  [[ "$output" == *"--jsonl"* ]]
}
