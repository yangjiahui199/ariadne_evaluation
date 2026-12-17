@test "jsonl searches each record" {
  run bash -c 'printf "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n" | ./jp --jsonl name'
  [ "$status" -eq 0 ]
  [ "$output" = $'"Ada"\n"Lin"' ]
}

@test "jsonl prints null for missing fields" {
  run bash -c 'printf "{}\n" | ./jp --jsonl missing'
  [ "$status" -eq 0 ]
  [ "$output" = "null" ]
}

@test "jsonl skip continues past bad line and exits 2" {
  errfile="$BATS_TMPDIR/jsonl-skip-err"
  run bash -c 'printf "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n" | ./jp --jsonl --on-error=skip name 2>"$1"' _ "$errfile"
  [ "$status" -eq 2 ]
  [ "$output" = $'"Ada"\n"Lin"' ]
  grep -q "line 2" "$errfile"
}

@test "jsonl stop by default keeps printed results and exits 2" {
  errfile="$BATS_TMPDIR/jsonl-stop-err"
  run bash -c 'printf "{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n" | ./jp --jsonl name 2>"$1"' _ "$errfile"
  [ "$status" -eq 2 ]
  [ "$output" = '"Ada"' ]
  grep -q "line 2" "$errfile"
}

@test "jsonl multiple values on one line is a bad line" {
  errfile="$BATS_TMPDIR/jsonl-multi-err"
  run bash -c 'printf "{}{}\n" | ./jp --jsonl @ 2>"$1"' _ "$errfile"
  [ "$status" -eq 2 ]
  [ -z "$output" ]
  grep -q "line 1" "$errfile"
}

@test "jsonl skips overlong records and recovers" {
  errfile="$BATS_TMPDIR/jsonl-overlong-err"
  run bash -c 'printf "12\r\n345\r\n6" | ./jp --jsonl --max-record-bytes=2 --on-error=skip @ 2>"$1"' _ "$errfile"
  [ "$status" -eq 2 ]
  [ "$output" = $'12\n6' ]
  grep -q "line 2" "$errfile"
  grep -q "too long" "$errfile"
}

@test "jsonl reads input from file" {
  printf '{"foo":"bar"}\n{"foo":"baz"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" foo
  [ "$status" -eq 0 ]
  [ "$output" = $'"bar"\n"baz"' ]
}

@test "jsonl handles crlf and missing trailing newline" {
  run bash -c 'printf "{\"a\":1}\r\n{\"a\":2}" | ./jp --jsonl a'
  [ "$status" -eq 0 ]
  [ "$output" = $'1\n2' ]
}

@test "jsonl accepts expression from file" {
  printf 'foo.bar\n' > "$BATS_TMPDIR/jsonl-expr"
  printf '{"foo":{"bar":"baz"}}\n' > "$BATS_TMPDIR/jsonl-input"
  run ./jp --jsonl -f "$BATS_TMPDIR/jsonl-input" -e "$BATS_TMPDIR/jsonl-expr"
  [ "$status" -eq 0 ]
  [ "$output" = '"baz"' ]
}

@test "jsonl allows -c" {
  run bash -c 'printf "{\"foo\":\"bar\"}\n" | ./jp --jsonl -c foo'
  [ "$status" -eq 0 ]
  [ "$output" = '"bar"' ]
}

@test "jsonl rejects --ast" {
  run ./jp --jsonl --ast "@"
  [ "$status" -eq 1 ]
}

@test "jsonl rejects --unquoted" {
  run bash -c 'printf "{}\n" | ./jp --jsonl -u @'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects unquoted enabled via JP_UNQUOTED" {
  run bash -c 'printf "{}\n" | JP_UNQUOTED=true ./jp --jsonl @'
  [ "$status" -eq 1 ]
}

@test "on-error without jsonl exits 1" {
  run bash -c 'printf "{}\n" | ./jp --on-error=skip @'
  [ "$status" -eq 1 ]
}

@test "max-record-bytes without jsonl exits 1" {
  run bash -c 'printf "{}\n" | ./jp --max-record-bytes=10 @'
  [ "$status" -eq 1 ]
}

@test "jsonl empty input exits 0" {
  run bash -c 'printf "" | ./jp --jsonl @'
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "legacy mode still works without new flags" {
  run bash -c 'printf "{\"foo\":\"bar\"}\n" | ./jp foo'
  [ "$status" -eq 0 ]
  [ "$output" = '"bar"' ]
}
