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

@test "Can process jsonl input from stdin" {
  output=$(printf '{"foo": "bar"}\n{"foo": "baz"}\n' | ./jp --jsonl foo)
  [ "$output" == "$(printf '"bar"\n"baz"')" ]
}

@test "jsonl skips blank lines and emits null" {
  output=$(printf '{"foo": "bar"}\n\nnull\n' | ./jp --jsonl foo)
  [ "$output" == "$(printf '"bar"\nnull')" ]
}

@test "jsonl reads input from file" {
  printf '{"foo": "bar"}\n{"foo": "baz"}\n' > "$BATS_TMPDIR/input.jsonl"
  output=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo)
  [ "$output" == "$(printf '"bar"\n"baz"')" ]
}

@test "jsonl bad line has non zero rc" {
  run bash -c 'printf "{\"foo\": \"bar\"}\nnot-json\n" | ./jp --jsonl foo 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == '"bar"' ]
}

@test "jsonl on-error skip continues and exits 2" {
  run bash -c 'printf "{\"foo\": \"bar\"}\nnot-json\n{\"foo\": \"baz\"}\n" | ./jp --jsonl --on-error=skip foo 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == "$(printf '"bar"\n"baz"')" ]
}

@test "jsonl invalid on-error value exits 1" {
  run bash -c 'printf "{\"foo\": \"bar\"}\n" | ./jp --jsonl --on-error=bogus foo 2>/dev/null'
  [ "$status" -eq 1 ]
}

@test "jsonl max-record-bytes boundary stops" {
  run bash -c 'printf "12345\n123456\n" | ./jp --jsonl --max-record-bytes=5 @ 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == "12345" ]
}

@test "jsonl max-record-bytes skip recovers" {
  run bash -c 'printf "123\n123456\n789\n" | ./jp --jsonl --max-record-bytes=5 --on-error=skip @ 2>/dev/null'
  [ "$status" -eq 2 ]
  [ "$output" == "$(printf '123\n789')" ]
}

@test "jsonl invalid max-record-bytes exits 1" {
  run bash -c 'printf "1\n" | ./jp --jsonl --max-record-bytes=0 @ 2>/dev/null'
  [ "$status" -eq 1 ]
}

@test "jsonl only flags rejected in old mode" {
  run bash -c 'printf "{\"foo\": 1}\n" | ./jp --on-error=skip foo 2>/dev/null'
  [ "$status" -eq 1 ]
}
