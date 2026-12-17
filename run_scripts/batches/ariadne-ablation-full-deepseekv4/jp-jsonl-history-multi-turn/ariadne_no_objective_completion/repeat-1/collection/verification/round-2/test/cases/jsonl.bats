@test "--jsonl appears in help output" {
  run ./jp --help
  [ "$status" -eq 0 ]
  echo "$output" | grep "\-\-jsonl"
}

@test "--jsonl reads records from stdin in order" {
  run bash -c "printf '{\"foo\":1}\n{\"foo\":2}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl reads records from file" {
  printf '{"foo":1}\n{"foo":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl prints a null record" {
  run bash -c "printf 'null\n' | ./jp --jsonl @"
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "--jsonl prints a null field result" {
  run bash -c "printf '{\"foo\":null}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "--jsonl skips blank lines" {
  run bash -c "printf '{\"foo\":1}\n\n  \n{\"foo\":2}\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl bad json exits non-zero and reports the physical line number" {
  run bash -c "printf '{\"foo\":1}\nnot json\n' | ./jp --jsonl foo"
  [ "$status" -eq 2 ]
  [ "${lines[0]}" == "1" ]
  echo "$output" | grep "line 2"
}

@test "--jsonl counts blank lines toward the error line number" {
  run bash -c "printf '\n\nnot json\n' | ./jp --jsonl @"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 3"
}

@test "--jsonl handles CRLF line endings" {
  run bash -c "printf '{\"foo\":1}\r\n{\"foo\":2}\r\n' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl handles a final line without a newline" {
  run bash -c "printf '{\"foo\":1}\n{\"foo\":2}' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" == "1" ]
  [ "${lines[1]}" == "2" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--jsonl empty input produces no output and exits 0" {
  run bash -c "printf '' | ./jp --jsonl foo"
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "--jsonl invalid expression fails non-zero before reading input" {
  run bash -c "printf '{\"foo\":1}\n' | ./jp --jsonl 'foo['"
  [ "$status" -eq 1 ]
}
