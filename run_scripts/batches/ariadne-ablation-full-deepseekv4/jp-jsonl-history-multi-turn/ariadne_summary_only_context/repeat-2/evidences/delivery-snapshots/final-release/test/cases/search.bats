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

@test "Jsonl bad json reports line number and exits 2" {
  printf '\n{"a":1}\n{invalid\n' > "$BATS_TMPDIR/bad.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/bad.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 3"
}

@test "Has on-error in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-on-error"
}

@test "Jsonl stop keeps output before bad record" {
  printf '\n{"a":1}\n{invalid\n{"a":2}\n' > "$BATS_TMPDIR/bad.jsonl"
  set +e
  output=$(./jp --jsonl -f "$BATS_TMPDIR/bad.jsonl" a 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "Jsonl on-error skip continues past bad record and exits 2" {
  printf '{"a":1}\n{invalid\n{"a":3}\n' > "$BATS_TMPDIR/bad.jsonl"
  set +e
  output=$(./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/bad.jsonl" a 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 2 ]
  [ "$output" == $'1\n3' ]
}

@test "Jsonl on-error skip reports line number" {
  printf '{"a":1}\n{invalid\n{"a":3}\n' > "$BATS_TMPDIR/bad.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/bad.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "Jsonl on-error skip with no errors exits 0" {
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl --on-error=skip a 2>/dev/null)
  status=$?
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "Jsonl invalid on-error exits 1" {
  run ./jp --jsonl --on-error=bad a
  [ "$status" -eq 1 ]
}

@test "Jsonl multiple json values on one line exits 2" {
  printf '{"a":1} {"a":2}\n' > "$BATS_TMPDIR/multi.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/multi.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -i "multiple JSON values"
}

@test "Jsonl trailing garbage exits 2" {
  printf '{"a":1}x\n' > "$BATS_TMPDIR/trailing.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/trailing.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -i "trailing garbage"
}

@test "Jsonl evaluation error exits 2" {
  printf '{"a":5}\n' > "$BATS_TMPDIR/eval.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/eval.jsonl" 'length(a)'
  [ "$status" -eq 2 ]
  echo "$output" | grep -i "evaluating"
}

@test "Non-jsonl on-error exits 1" {
  run ./jp --on-error=skip a
  [ "$status" -eq 1 ]
}

@test "Has max-record-bytes in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-max-record-bytes"
}

@test "Jsonl invalid max-record-bytes exits 1" {
  run ./jp --jsonl --max-record-bytes=0 a
  [ "$status" -eq 1 ]
  run ./jp --jsonl --max-record-bytes=67108865 a
  [ "$status" -eq 1 ]
  run ./jp --jsonl --max-record-bytes=notanumber a
  [ "$status" -eq 1 ]
}

@test "Non-jsonl max-record-bytes exits 1" {
  run ./jp --max-record-bytes=1024 a
  [ "$status" -eq 1 ]
}

@test "Jsonl positional expression entry" {
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "Jsonl expr-file expression entry" {
  echo 'a' > "$BATS_TMPDIR/expr"
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl -e "$BATS_TMPDIR/expr")
  [ "$output" == $'1\n2' ]
}

@test "Jsonl both expression entries exits 1 with no stdout" {
  echo 'a' > "$BATS_TMPDIR/expr"
  set +e
  output=$(printf '{"a":1}\n' | ./jp --jsonl -e "$BATS_TMPDIR/expr" a 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
}

@test "Jsonl positional syntax error exits 1 with no stdout" {
  set +e
  output=$(printf '{"a":1}\n' | ./jp --jsonl 'foo[' 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
}

@test "Jsonl expr-file syntax error exits 1 with no stdout" {
  echo 'foo[' > "$BATS_TMPDIR/badexpr"
  set +e
  output=$(printf '{"a":1}\n' | ./jp --jsonl -e "$BATS_TMPDIR/badexpr" 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
}

@test "Jsonl with ast exits 1 and prints no ast" {
  set +e
  output=$(./jp --jsonl --ast a 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
}

@test "Jsonl with unquoted exits 1" {
  set +e
  output=$(printf '{"a":"x"}\n' | ./jp --jsonl --unquoted a 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
}

@test "Jsonl with unquoted=false is ok" {
  output=$(printf '{"a":1}\n' | ./jp --jsonl --unquoted=false a)
  [ "$output" == "1" ]
}

@test "Has query-alias in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-query-alias"
}

@test "Query-alias unknown alias exits 1" {
  run ./jp --jsonl --query-alias alias_unknown
  [ "$status" -eq 1 ]
  echo "$output" | grep -i "unknown"
}

@test "Query-alias requires jsonl" {
  run ./jp --query-alias alias_k037 a
  [ "$status" -eq 1 ]
  echo "$output" | grep -i "requires --jsonl"
}

@test "Query-alias with positional expression exits 1 with no stdout" {
  set +e
  output=$(printf '{"a":1}\n' | ./jp --jsonl --query-alias alias_k037 a 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
}

@test "Query-alias with expr-file exits 1 with no stdout" {
  echo 'a' > "$BATS_TMPDIR/expr"
  set +e
  output=$(printf '{"a":1}\n' | ./jp --jsonl --query-alias alias_k037 -e "$BATS_TMPDIR/expr" 2>/dev/null)
  status=$?
  set -e
  [ "$status" -eq 1 ]
  [ "$output" == "" ]
}

@test "Query-alias valid alias reports missing mapping and exits 1" {
  run ./jp --jsonl --query-alias alias_k037
  [ "$status" -eq 1 ]
  echo "$output" | grep -i "mapping"
}
