@test "Has valid help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo $output | grep "\-\-filename"
}

@test "Can display version" {
  run ./jp --version
  [ "$status" -eq 0 ]
}

@test "Can search basic expression" {
  output=$(echo '{"foo": "bar"}' | ./jp foo)
  [ "$output" == "\"bar\"" ]
}

@test "Can search subexpr expression" {
  output=$(echo '{"foo": {"bar": "baz"}}' | ./jp foo.bar)
  [ "$output" == "\"baz\"" ]
}

@test "Can read input from file" {
  echo '{"foo": "bar"}' > "$BATS_TMPDIR/input.json"
  run ./jp -f "$BATS_TMPDIR/input.json" foo
  [ "$output" == "\"bar\"" ]
}

@test "Can print result unquoted" {
  output=$(echo '{"foo": "bar"}' | ./jp -u foo)
  [ "$output" == "bar" ]
}

@test "Bad JMESPath expression has non zero rc" {
  echo '{"foo": "bar"}' > "$BATS_TMPDIR/input.json"
  run ./jp -f "$BATS_TMPDIR/input.json" "bax[expre]ssion"
  [ "$status" -eq 1 ]
}

@test "Large numbers are not printed with scientific notation" {
  skip
  echo '{"foo": 47268765}' > "$BATS_TMPDIR/input.json"
  run ./jp -f "$BATS_TMPDIR/input.json" "foo"
  [ "$status" -eq 0 ]
  [ "$output" == "47268765" ]
}

@test "Can accept expression from file" {
  echo 'foo.bar' > "$BATS_TMPDIR/expr"
  echo '{"foo": {"bar": "baz"}}' > "$BATS_TMPDIR/input.json"
  run ./jp -u -f "$BATS_TMPDIR/input.json" -e "$BATS_TMPDIR/expr"
  [ "$output" == "baz" ]
}

@test "Can pretty print expr AST" {
  run ./jp --ast "foo"
  expected='
ASTField {
  value: "foo"
}'
  echo "$output"
  echo "$expected"
  [ "$output" == "$expected" ]
}

@test "Can sort int array" {
  echo '[2,1,3,5,4]' > "$BATS_TMPDIR/input.json"
  echo "sort(@) | map(&to_string(@), @) | join('', @)" > "$BATS_TMPDIR/expr"
  run ./jp -u -f "$BATS_TMPDIR/input.json" -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == "12345" ]
}

@test "JSONL reads multiple lines in order" {
  output=$(printf '{"foo":1}\n{"foo":2}\n{"foo":3}\n' | ./jp --jsonl foo)
  [ "$output" == $'1\n2\n3' ]
}

@test "JSONL outputs compact JSON" {
  output=$(printf '{"foo":{"bar":"baz"}}\n' | ./jp --jsonl foo)
  [ "$output" == '{"bar":"baz"}' ]
}

@test "JSONL outputs null for missing key" {
  output=$(printf '{"foo":1}\n{"bar":2}\n' | ./jp --jsonl foo)
  [ "$output" == $'1\nnull' ]
}

@test "JSONL skips blank lines" {
  output=$(printf '\n\n{"foo":1}\n\n' | ./jp --jsonl foo)
  [ "$output" == "1" ]
}

@test "JSONL handles CRLF line endings" {
  output=$(printf '{"foo":1}\r\n{"foo":2}\r\n' | ./jp --jsonl foo)
  [ "$output" == $'1\n2' ]
}

@test "JSONL handles last line without newline" {
  output=$(printf '{"foo":1}\n{"foo":2}' | ./jp --jsonl foo)
  [ "$output" == $'1\n2' ]
}

@test "JSONL empty input produces no output and exits 0" {
  run bash -c "./jp --jsonl foo < /dev/null"
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "JSONL reads from file" {
  printf '{"foo":1}\n{"foo":2}\n' > "$BATS_TMPDIR/input.jsonl"
  output=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo)
  [ "$output" == $'1\n2' ]
}

@test "JSONL bad JSON exits 2 and reports physical line number" {
  run bash -c "printf '{\"foo\":1}\n{bad}\n' | ./jp --jsonl foo"
  [ "$status" -eq 2 ]
  [[ "$output" == *"line 2"* ]]
}

@test "JSONL bad expression exits 1" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl 'bax[expre]ssion'"
  [ "$status" -eq 1 ]
}

@test "JSONL --on-error defaults to stop and keeps prior output" {
  run bash -c "printf '{\"foo\":1}\n{bad}\n{\"foo\":3}\n' | ./jp --jsonl foo 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL --on-error=stop keeps prior output and exits 2" {
  run bash -c "printf '{\"foo\":1}\n{bad}\n{\"foo\":3}\n' | ./jp --jsonl --on-error=stop foo 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL --on-error=skip continues and exits 2" {
  run bash -c "printf '{\"foo\":1}\n{bad}\n{\"foo\":3}\n' | ./jp --jsonl --on-error=skip foo 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n3' ]
}

@test "JSONL --on-error=skip reports physical line number to stderr" {
  run bash -c "printf '{\"foo\":1}\n{bad}\n{\"foo\":3}\n' | ./jp --jsonl --on-error=skip foo 2>&1 >/dev/null"
  [ "$status" -eq 2 ]
  [[ "$output" == *"line 2"* ]]
}

@test "JSONL invalid --on-error value exits 1" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl --on-error=bogus foo"
  [ "$status" -eq 1 ]
}

@test "JSONL rejects multiple JSON values on a line" {
  run bash -c "printf '{\"foo\":1} {\"foo\":2}\n' | ./jp --jsonl foo"
  [ "$status" -eq 2 ]
  [[ "$output" == *"multiple JSON values"* ]]
  [[ "$output" == *"line 1"* ]]
}

@test "JSONL rejects trailing garbage" {
  run bash -c "printf '{\"foo\":1} trailing\n' | ./jp --jsonl foo"
  [ "$status" -eq 2 ]
  [[ "$output" == *"line 1"* ]]
}

@test "JSONL --max-record-bytes enforces byte boundary" {
  run bash -c "printf '123\n' | ./jp --jsonl --max-record-bytes=3 '@'"
  [ "$status" -eq 0 ]
  [ "$output" == "123" ]

  run bash -c "printf '1234\n' | ./jp --jsonl --max-record-bytes=3 '@'"
  [ "$status" -eq 2 ]
  [[ "$output" == *"line 1"* ]]
}

@test "JSONL --max-record-bytes excludes CRLF" {
  run bash -c "printf '123\r\n' | ./jp --jsonl --max-record-bytes=3 '@'"
  [ "$status" -eq 0 ]
  [ "$output" == "123" ]
}

@test "JSONL --max-record-bytes checks blank lines first" {
  run bash -c "printf '1\n    \n2\n' | ./jp --jsonl --max-record-bytes=3 --on-error=skip '@' 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL --max-record-bytes skip drops oversized line and recovers" {
  run bash -c "printf '1\n1234\n2\n' | ./jp --jsonl --max-record-bytes=3 --on-error=skip '@' 2>/dev/null"
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL invalid --max-record-bytes value exits 1" {
  run bash -c "printf '1\n' | ./jp --jsonl --max-record-bytes=0 '@'"
  [ "$status" -eq 1 ]
}

@test "JSONL --max-record-bytes above max exits 1" {
  run bash -c "printf '1\n' | ./jp --jsonl --max-record-bytes=67108865 '@'"
  [ "$status" -eq 1 ]
}

@test "JSONL non-integer --max-record-bytes exits 1" {
  run bash -c "printf '1\n' | ./jp --jsonl --max-record-bytes=abc '@'"
  [ "$status" -eq 1 ]
}

@test "Old mode with --on-error is a usage error" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --on-error=skip foo"
  [ "$status" -eq 1 ]
}

@test "Old mode with --max-record-bytes is a usage error" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --max-record-bytes=100 foo"
  [ "$status" -eq 1 ]
}

@test "JSONL accepts expression from file with -e" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "JSONL rejects both positional and -e expression" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" -e "$BATS_TMPDIR/expr" foo
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --ast" {
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --ast -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --unquoted" {
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --unquoted -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 1 ]
}

@test "JSONL allows --unquoted=false" {
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --unquoted=false -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "JSONL --query-alias alias_k037 maps to its expression" {
  printf '{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":"v037"}}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias=alias_k037
  [ "$status" -eq 0 ]
  [ "$output" == '"v037"' ]
}

@test "JSONL --query-alias alias_k081 maps to its expression" {
  printf '{"record":{"payload":{"f_c8720bffcec25512f88bd5f401cb0ed0":"v081"}}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias=alias_k081
  [ "$status" -eq 0 ]
  [ "$output" == '"v081"' ]
}

@test "JSONL --query-alias alias_k109 maps to its expression" {
  printf '{"record":{"payload":{"f_969998fa68ffb5e4c030958b7bf68743":"v109"}}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias=alias_k109
  [ "$status" -eq 0 ]
  [ "$output" == '"v109"' ]
}

@test "JSONL --query-alias rejects an alias from the table that is unsupported" {
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias=alias_k001
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias rejects an unknown alias" {
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias=alias_k999
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias is mutually exclusive with a positional expression" {
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias=alias_k037 foo
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias is mutually exclusive with -e" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias=alias_k037 -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 1 ]
}

@test "--query-alias requires --jsonl" {
  printf '{"foo":1}\n' > "$BATS_TMPDIR/input.json"
  run ./jp -f "$BATS_TMPDIR/input.json" --query-alias=alias_k037
  [ "$status" -eq 1 ]
}
