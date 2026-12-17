@test "jsonl: help output mentions --jsonl" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo $output | grep "\-\-jsonl"
}

@test "jsonl: reads and evaluates records from stdin" {
  output=$(printf '{"foo": "bar"}\n{"foo": "baz"}\n' | ./jp --jsonl foo)
  [ "$output" == $'"bar"\n"baz"' ]
}

@test "jsonl: reads and evaluates records from file" {
  printf '{"foo": "bar"}\n{"foo": "baz"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" == $'"bar"\n"baz"' ]
}

@test "jsonl: emits null for null input records" {
  output=$(printf 'null\n{"foo": "bar"}\n' | ./jp --jsonl @)
  [ "$output" == $'null\n{"foo":"bar"}' ]
}

@test "jsonl: skips blank lines but preserves order" {
  output=$(printf '{"a":1}\n\n{"a":2}\n' | ./jp --jsonl @)
  [ "$output" == $'{"a":1}\n{"a":2}' ]
}

@test "jsonl: --unquoted does not apply" {
  output=$(printf '{"foo": "bar"}\n' | ./jp --jsonl -u foo)
  [ "$output" == '"bar"' ]
}

@test "jsonl: empty input exits 0 with no output" {
  run bash -c 'printf "" | ./jp --jsonl @'
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "jsonl: bad JSON exits non-zero" {
  run bash -c 'printf "{\"a\":1}\nnot-json\n" | ./jp --jsonl @'
  [ "$status" -ne 0 ]
}
