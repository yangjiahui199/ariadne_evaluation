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

@test "Can read JSONL from stdin" {
  output=$(printf '{"foo":"bar"}\n{"foo":"baz"}\n' | ./jp --jsonl foo)
  [ "$output" == $'"bar"\n"baz"' ]
}

@test "Can read JSONL from file" {
  printf '{"foo":"bar"}\n{"foo":"baz"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == '"bar"' ]
  [ "${lines[1]}" == '"baz"' ]
}

@test "JSONL skips blank lines and prints null" {
  printf '{"foo":"bar"}\n\n{"bar":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == '"bar"' ]
  [ "${lines[1]}" == "null" ]
}

@test "JSONL bad JSON has non zero rc" {
  printf '{"foo":"bar"}\nnot-json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -ne 0 ]
}

@test "JSONL stop stops at first bad record and keeps prior output" {
  printf '{"a":1}\nnot-json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
}

@test "JSONL skip continues past bad records and exits 2" {
  printf '{"a":1}\nnot-json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[2]}" == "3" ]
}

@test "JSONL multiple values on a line has non zero rc" {
  printf '{"a":1}{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
}

@test "JSONL trailing garbage has non zero rc" {
  printf '{"a":1} garbage\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
}

@test "JSONL invalid on-error value exits 1" {
  run ./jp --jsonl --on-error=bogus a
  [ "$status" -eq 1 ]
}

@test "JSONL too-long record exits 2" {
  printf '"abc"\n"abcd"\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=5 -f "$BATS_TMPDIR/input.jsonl" @
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == '"abc"' ]
}

@test "JSONL skip recovers after too-long record and exits 2" {
  printf '"abc"\n"abcd"\n"ef"\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=5 --on-error=skip -f "$BATS_TMPDIR/input.jsonl" @
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == '"abc"' ]
  [ "${lines[2]}" == '"ef"' ]
}

@test "JSONL invalid max-record-bytes value exits 1" {
  run ./jp --jsonl --max-record-bytes=0 a
  [ "$status" -eq 1 ]
}

@test "Old mode rejects --on-error" {
  echo '{"a":1}' > "$BATS_TMPDIR/input.json"
  run ./jp --on-error=skip -f "$BATS_TMPDIR/input.json" a
  [ "$status" -eq 1 ]
}

@test "Old mode rejects --max-record-bytes" {
  echo '{"a":1}' > "$BATS_TMPDIR/input.json"
  run ./jp --max-record-bytes=5 -f "$BATS_TMPDIR/input.json" a
  [ "$status" -eq 1 ]
}

@test "JSONL accepts expression from file" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  printf '{"foo":"bar"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == '"bar"' ]
}

@test "JSONL both expression entries exits 1" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" foo
  [ "$status" -eq 1 ]
}

@test "JSONL syntax error exits 1" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" "bax[expre]ssion"
  [ "$status" -eq 1 ]
}

@test "JSONL --ast combo exits 1" {
  run ./jp --jsonl --ast foo
  [ "$status" -eq 1 ]
}

@test "JSONL --unquoted combo exits 1" {
  run ./jp --jsonl --unquoted foo
  [ "$status" -eq 1 ]
}

@test "JSONL --unquoted=false is allowed" {
  printf '{"foo":"bar"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --unquoted=false -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" == '"bar"' ]
}

@test "Old mode -e takes precedence over positional" {
  echo 'foo' > "$BATS_TMPDIR/expr"
  echo '{"foo":"bar"}' > "$BATS_TMPDIR/input.json"
  run ./jp -f "$BATS_TMPDIR/input.json" -e "$BATS_TMPDIR/expr" bar
  [ "$status" -eq 0 ]
  [ "$output" == '"bar"' ]
}

@test "JSONL --query-alias alias_k037 works" {
  printf '{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":"v"}}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --query-alias alias_k037 -f "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == '"v"' ]
}

@test "JSONL --query-alias unknown exits 1" {
  run ./jp --jsonl --query-alias alias_k001
  [ "$status" -eq 1 ]
}

@test "JSONL --query-alias mutual exclusion exits 1" {
  run ./jp --jsonl --query-alias alias_k037 foo
  [ "$status" -eq 1 ]
}

@test "Old mode --query-alias exits 1" {
  run ./jp --query-alias alias_k037
  [ "$status" -eq 1 ]
}
