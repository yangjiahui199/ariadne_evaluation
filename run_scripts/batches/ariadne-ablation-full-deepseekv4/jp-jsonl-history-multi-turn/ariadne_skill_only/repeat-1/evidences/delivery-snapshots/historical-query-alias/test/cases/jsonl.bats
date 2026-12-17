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

@test "JSONL exits 0 on success" {
  run sh -c 'printf "{\"a\":1}\n{\"a\":2}\n" | ./jp --jsonl a'
  [ "$status" -eq 0 ]
}

@test "JSONL default on-error stops at first error and exits 2" {
  run sh -c 'printf "{\"a\":1}\nnot json\n{\"a\":2}\n" | ./jp --jsonl a 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL --on-error=stop is equivalent to default" {
  run sh -c 'printf "{\"a\":1}\nnot json\n" | ./jp --jsonl --on-error=stop a 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL --on-error=skip continues and exits 2" {
  run sh -c 'printf "{\"a\":1}\nnot json\n{\"a\":2}\n" | ./jp --jsonl --on-error=skip a 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL --on-error=skip exits 0 when no errors" {
  run sh -c 'printf "{\"a\":1}\n{\"a\":2}\n" | ./jp --jsonl --on-error=skip a'
  [ "$status" -eq 0 ]
}

@test "JSONL invalid --on-error value exits 1" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --jsonl --on-error=bogus a'
  [ "$status" -eq 1 ]
}

@test "JSONL reports line number for bad JSON" {
  run sh -c 'printf "not json\n" | ./jp --jsonl a'
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 1"
}

@test "JSONL reports line number for multiple JSON values" {
  run sh -c 'printf "{\"a\":1} {\"b\":2}\n" | ./jp --jsonl a'
  [ "$status" -eq 2 ]
  echo "$output" | grep "multiple JSON values"
  echo "$output" | grep "line 1"
}

@test "JSONL reports line number for trailing garbage" {
  run sh -c 'printf "{\"a\":1} garbage\n" | ./jp --jsonl a'
  [ "$status" -eq 2 ]
  echo "$output" | grep "trailing characters"
  echo "$output" | grep "line 1"
}

@test "JSONL reports line number for evaluation error" {
  run sh -c 'printf "{\"a\":5}\n" | ./jp --jsonl "length(a)"'
  [ "$status" -eq 2 ]
  echo "$output" | grep "evaluating JMESPath expression"
  echo "$output" | grep "line 1"
}

@test "JSONL exits 3 on stream write error" {
  if [ ! -e /dev/full ]; then skip; fi
  run sh -c 'printf "{\"a\":1}\n" | ./jp --jsonl a > /dev/full'
  [ "$status" -eq 3 ]
}

@test "JSONL --max-record-bytes boundary N is allowed" {
  run sh -c 'printf "111\n" | ./jp --jsonl --max-record-bytes=3 @'
  [ "$status" -eq 0 ]
  [ "$output" == "111" ]
}

@test "JSONL --max-record-bytes boundary N+1 is a record error" {
  run sh -c 'printf "1111\n" | ./jp --jsonl --max-record-bytes=3 @'
  [ "$status" -eq 2 ]
  echo "$output" | grep "exceeds 3 bytes"
  echo "$output" | grep "line 1"
}

@test "JSONL --max-record-bytes does not count CRLF" {
  run sh -c 'printf "111\r\n" | ./jp --jsonl --max-record-bytes=3 @'
  [ "$status" -eq 0 ]
  [ "$output" == "111" ]
}

@test "JSONL invalid --max-record-bytes value exits 1" {
  run sh -c 'printf "111\n" | ./jp --jsonl --max-record-bytes=abc @'
  [ "$status" -eq 1 ]
}

@test "JSONL out-of-range --max-record-bytes exits 1" {
  run sh -c 'printf "111\n" | ./jp --jsonl --max-record-bytes=0 @'
  [ "$status" -eq 1 ]
}

@test "JSONL oversized record stops and exits 2" {
  run sh -c 'printf "1\n1111\n2\n" | ./jp --jsonl --max-record-bytes=3 @ 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL oversized record is skipped and exits 2" {
  run sh -c 'printf "1\n1111\n2\n" | ./jp --jsonl --max-record-bytes=3 --on-error=skip @ 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n2' ]
}

@test "old mode rejects --on-error" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --on-error=skip a'
  [ "$status" -eq 1 ]
}

@test "old mode rejects --max-record-bytes" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --max-record-bytes=1024 a'
  [ "$status" -eq 1 ]
}

@test "JSONL reads expression from -e/--expr-file" {
  echo 'a' > "$BATS_TMPDIR/expr"
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl -e "$BATS_TMPDIR/expr")
  [ "$output" == $'1\n2' ]
}

@test "JSONL rejects both positional expression and --expr-file" {
  echo 'a' > "$BATS_TMPDIR/expr"
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 1 ]
}

@test "JSONL expression syntax error exits 1" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --jsonl bax[expre]ssion'
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --ast" {
  run ./jp --jsonl --ast a
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --unquoted" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --jsonl --unquoted a'
  [ "$status" -eq 1 ]
}

@test "JSONL allows --unquoted=false" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --jsonl --unquoted=false a'
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "JSONL --query-alias resolves alias_k037" {
  run sh -c 'printf "{\"record\":{\"payload\":{\"f_7c63307562bc291e9770d2643d3e8dbc\":123}}}\n" | ./jp --jsonl --query-alias=alias_k037'
  [ "$status" -eq 0 ]
  [ "$output" == "123" ]
}

@test "JSONL rejects unknown --query-alias" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --jsonl --query-alias=alias_k001'
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --query-alias with positional expression" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --jsonl --query-alias=alias_k037 a'
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --query-alias with --expr-file" {
  echo 'a' > "$BATS_TMPDIR/expr"
  run sh -c "printf '{\"a\":1}\n' | ./jp --jsonl --query-alias=alias_k037 -e \"$BATS_TMPDIR/expr\""
  [ "$status" -eq 1 ]
}

@test "old mode rejects --query-alias" {
  run sh -c 'printf "{\"a\":1}\n" | ./jp --query-alias=alias_k037 a'
  [ "$status" -eq 1 ]
}
