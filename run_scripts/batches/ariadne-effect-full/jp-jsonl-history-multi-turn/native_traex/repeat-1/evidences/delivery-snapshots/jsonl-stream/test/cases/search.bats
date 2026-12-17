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

@test "JSONL bad JSON exits non-zero and reports physical line number" {
  run bash -c "printf '{\"foo\":1}\n{bad}\n' | ./jp --jsonl foo"
  [ "$status" -ne 0 ]
  [[ "$output" == *"line 2"* ]]
}

@test "JSONL bad expression exits non-zero" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl 'bax[expre]ssion'"
  [ "$status" -ne 0 ]
}
