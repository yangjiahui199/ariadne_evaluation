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

@test "Can search JSONL from stdin" {
  run ./jp --jsonl foo <<< $'{"foo":1}\n{"foo":2}'
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "Can search JSONL from file" {
  printf '{"foo":1}\n{"foo":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL emits null for missing key" {
  run ./jp --jsonl foo <<< '{}'
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "JSONL blank lines are skipped but counted" {
  printf '{"foo":1}\n\nnot json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -ne 0 ]
  [[ "$output" == *"line 3"* ]]
}

@test "JSONL empty input exits zero" {
  : > "$BATS_TMPDIR/empty.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/empty.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "JSONL bad JSON has non zero rc" {
  run ./jp --jsonl foo <<< $'{"foo":1}\nnot json'
  [ "$status" -ne 0 ]
}

@test "JSONL handles CRLF and last line without newline" {
  output=$(printf '{"foo":1}\r\n{"foo":2}' | ./jp --jsonl foo)
  [ "$output" == $'1\n2' ]
}

@test "JSONL on-error default stop exits 2 and keeps prior output" {
  run bash -c './jp --jsonl foo 2>/dev/null' <<< $'{"foo":1}\nnot json\n{"foo":3}'
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL on-error skip continues and exits 2" {
  run bash -c './jp --jsonl --on-error skip foo 2>/dev/null' <<< $'{"foo":1}\nnot json\n{"foo":3}'
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n3' ]
}

@test "JSONL on-error invalid value exits 1" {
  run ./jp --jsonl --on-error bogus foo <<< '{"foo":1}'
  [ "$status" -eq 1 ]
  [[ "$output" == *"on-error"* ]]
}

@test "JSONL reports multiple values on one line" {
  run ./jp --jsonl foo <<< '{"foo":1} {"foo":2}'
  [ "$status" -eq 2 ]
  [[ "$output" == *"multiple JSON values"* ]]
}

@test "JSONL reports trailing garbage" {
  run ./jp --jsonl foo <<< '{"foo":1} garbage'
  [ "$status" -eq 2 ]
  [[ "$output" == *"trailing garbage"* ]]
}

@test "JSONL max-record-bytes rejects over-long record" {
  run ./jp --jsonl --max-record-bytes 4 @ <<< $'123\n12345'
  [ "$status" -eq 2 ]
  [[ "$output" == *"line 2"* ]]
}

@test "JSONL max-record-bytes invalid value exits 1" {
  run ./jp --jsonl --max-record-bytes 0 @ <<< '1'
  [ "$status" -eq 1 ]
  [[ "$output" == *"max-record-bytes"* ]]
}

@test "Non-JSONL rejects explicit on-error" {
  run ./jp --on-error skip foo <<< '{"foo":1}'
  [ "$status" -eq 1 ]
}

@test "Non-JSONL rejects explicit max-record-bytes" {
  run ./jp --max-record-bytes 100 foo <<< '{"foo":1}'
  [ "$status" -eq 1 ]
}

@test "JSONL accepts expression from file" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" <<< $'{"foo":1}\n{"foo":2}'
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "JSONL rejects both positional and expr-file expressions" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" foo.bar <<< '{"foo":1}'
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --ast combination" {
  run ./jp --jsonl --ast foo <<< '{"foo":1}'
  [ "$status" -eq 1 ]
}

@test "JSONL rejects --unquoted combination" {
  run ./jp --jsonl -u foo <<< '{"foo":"bar"}'
  [ "$status" -eq 1 ]
}

@test "JSONL accepts --unquoted=false" {
  run ./jp --jsonl --unquoted=false foo <<< '{"foo":"bar"}'
  [ "$status" -eq 0 ]
  [ "$output" == '"bar"' ]
}

@test "JSONL query-alias resolves mapped field" {
  run ./jp --jsonl --query-alias alias_k037 <<< '{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":"v"}}}'
  [ "$status" -eq 0 ]
  [ "$output" == '"v"' ]
}

@test "JSONL query-alias unknown alias exits 1" {
  run ./jp --jsonl --query-alias alias_k001 <<< '{}'
  [ "$status" -eq 1 ]
  [[ "$output" == *"unknown query alias"* ]]
}

@test "JSONL query-alias conflicts with positional expression" {
  run ./jp --jsonl --query-alias alias_k037 foo <<< '{}'
  [ "$status" -eq 1 ]
}

@test "JSONL query-alias conflicts with expr-file" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl --query-alias alias_k037 -e "$BATS_TMPDIR/expr" <<< '{}'
  [ "$status" -eq 1 ]
}

@test "Non-JSONL rejects query-alias" {
  run ./jp --query-alias alias_k037 <<< '{}'
  [ "$status" -eq 1 ]
}
