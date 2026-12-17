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

@test "Has jsonl in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-jsonl"
}

@test "Can search jsonl from stdin" {
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "Can search jsonl from file" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  output=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a)
  [ "$output" == $'1\n2' ]
}

@test "Jsonl prints null for missing key" {
  output=$(printf '{"b":2}\n' | ./jp --jsonl a)
  [ "$output" == "null" ]
}

@test "Jsonl skips blank lines" {
  output=$(printf '\n{"a":1}\n\n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "Jsonl handles crlf input" {
  output=$(printf '{"a":1}\r\n{"a":2}\r\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "Jsonl empty input has zero rc and no output" {
  output=$(printf '' | ./jp --jsonl a)
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "Jsonl bad json reports line number and non zero rc" {
  printf '\n{"a":1}\n{invalid\n' > "$BATS_TMPDIR/bad.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/bad.jsonl" a
  [ "$status" -ne 0 ]
  echo "$output" | grep "line 3"
}
