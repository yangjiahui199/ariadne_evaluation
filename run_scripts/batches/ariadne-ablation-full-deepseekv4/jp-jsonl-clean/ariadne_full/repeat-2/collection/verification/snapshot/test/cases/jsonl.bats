@test "jsonl skip continues past a bad line" {
  run bash -c 'printf "%s\n" "{\"name\":\"Ada\"}" "{bad" "" "{\"name\":\"Lin\"}" | ./jp --jsonl --on-error=skip name 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == $'"Ada"\n"Lin"' ]
  grep -q "line 2: invalid-json" "$BATS_TMPDIR/err"
}

@test "jsonl stop keeps output then stops" {
  run bash -c 'printf "%s\n" "{\"name\":\"Ada\"}" "{bad" "" "{\"name\":\"Lin\"}" | ./jp --jsonl name 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == $'"Ada"' ]
  grep -q "line 2: invalid-json" "$BATS_TMPDIR/err"
}

@test "jsonl handles CRLF and recovers after an overlong line" {
  run bash -c 'printf "12\r\n345\r\n6" | ./jp --jsonl --on-error=skip --max-record-bytes=2 @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == $'12\n6' ]
  grep -q "line 2: record-too-long" "$BATS_TMPDIR/err"
}

@test "jsonl prints null for a missing key" {
  run bash -c 'printf "{}\n" | ./jp --jsonl missing'
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "jsonl rejects multiple JSON values on one line" {
  run bash -c 'printf "{}{}\n" | ./jp --jsonl @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == "" ]
  grep -q "line 1: invalid-json" "$BATS_TMPDIR/err"
}

@test "jsonl rejects trailing garbage after a JSON value" {
  run bash -c 'printf "{\"a\":1}x\n" | ./jp --jsonl @ 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == "" ]
  grep -q "line 1: invalid-json" "$BATS_TMPDIR/err"
}

@test "jsonl skips blank lines within the length limit" {
  run bash -c 'printf "   \n\t\n{\"a\":1}\n" | ./jp --jsonl @'
  [ "$status" -eq 0 ]
  [ "$output" == $'{"a":1}' ]
}

@test "jsonl conflicts with ast" {
  run bash -c 'printf "{}\n" | ./jp --jsonl --ast @'
  [ "$status" -eq 1 ]
}

@test "jsonl conflicts with unquoted" {
  run bash -c 'printf "{}\n" | ./jp --jsonl -u @'
  [ "$status" -eq 1 ]
}

@test "jsonl conflicts with unquoted env var" {
  run bash -c 'printf "{}\n" | env JP_UNQUOTED=true ./jp --jsonl @'
  [ "$status" -eq 1 ]
}

@test "jsonl allows compact" {
  run bash -c 'printf "{\"a\":[1,2]}\n" | ./jp --jsonl -c a'
  [ "$status" -eq 0 ]
  [ "$output" == "[1,2]" ]
}

@test "jsonl accepts expression from file" {
  printf 'name' > "$BATS_TMPDIR/expr"
  run bash -c 'printf "{\"name\":\"Ada\"}\n" | ./jp --jsonl -e "$1"' _ "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == $'"Ada"' ]
}

@test "jsonl reports eval errors per line" {
  run bash -c 'printf "5\n[1,2]\n" | ./jp --jsonl --on-error=skip "length(@)" 2>"$1"' _ "$BATS_TMPDIR/err"
  [ "$status" -eq 2 ]
  [ "$output" == "2" ]
  grep -q "line 1: eval-error" "$BATS_TMPDIR/err"
}

@test "jsonl empty input succeeds" {
  run bash -c 'printf "" | ./jp --jsonl @'
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "on-error is rejected without jsonl" {
  run bash -c 'printf "{}\n" | ./jp --on-error=skip @'
  [ "$status" -eq 1 ]
}

@test "max-record-bytes is rejected without jsonl" {
  run bash -c 'printf "{}\n" | ./jp --max-record-bytes=5 @'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects an invalid on-error value" {
  run bash -c 'printf "{}\n" | ./jp --jsonl --on-error=bogus @'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects an out-of-range max-record-bytes" {
  run bash -c 'printf "{}\n" | ./jp --jsonl --max-record-bytes=0 @'
  [ "$status" -eq 1 ]
}

@test "legacy mode is unaffected without jsonl flags" {
  run bash -c 'printf "{\"foo\":\"bar\"}\n" | ./jp foo'
  [ "$status" -eq 0 ]
  [ "$output" == $'"bar"' ]
}
