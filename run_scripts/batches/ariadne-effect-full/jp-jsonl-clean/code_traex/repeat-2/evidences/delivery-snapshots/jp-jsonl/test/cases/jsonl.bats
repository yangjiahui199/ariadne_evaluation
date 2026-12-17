@test "jsonl evaluates records from stdin" {
  run bash -c 'printf "{\"a\":1}\n{\"a\":2}\n" | ./jp --jsonl a'
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl prints null for missing values" {
  run bash -c 'printf "{}\n" | ./jp --jsonl missing'
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "jsonl skip continues past invalid records" {
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' > "$BATS_TMPDIR/jsonl-input"
  run bash -c './jp --jsonl --on-error=skip -f "$0" name 2>"$1"' \
    "$BATS_TMPDIR/jsonl-input" "$BATS_TMPDIR/jsonl-err"
  [ "$status" -eq 2 ]
  [ "$output" == $'"Ada"\n"Lin"' ]
  grep -q 'line 2' "$BATS_TMPDIR/jsonl-err"
}

@test "jsonl stop keeps prior output and exits 2" {
  printf '{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n' > "$BATS_TMPDIR/jsonl-input"
  run bash -c './jp --jsonl -f "$0" name 2>"$1"' \
    "$BATS_TMPDIR/jsonl-input" "$BATS_TMPDIR/jsonl-err"
  [ "$status" -eq 2 ]
  [ "$output" == '"Ada"' ]
  grep -q 'line 2' "$BATS_TMPDIR/jsonl-err"
}

@test "jsonl skips overlong records and recovers" {
  printf '12\r\n345\r\n6' > "$BATS_TMPDIR/jsonl-crlf"
  run bash -c './jp --jsonl --on-error=skip --max-record-bytes=2 -f "$0" @ 2>"$1"' \
    "$BATS_TMPDIR/jsonl-crlf" "$BATS_TMPDIR/jsonl-err"
  [ "$status" -eq 2 ]
  [ "$output" == $'12\n6' ]
  grep -q 'line 2' "$BATS_TMPDIR/jsonl-err"
}

@test "jsonl rejects trailing data on a line" {
  printf '{}{}\n' > "$BATS_TMPDIR/jsonl-trailing"
  run bash -c './jp --jsonl -f "$0" @ 2>"$1"' \
    "$BATS_TMPDIR/jsonl-trailing" "$BATS_TMPDIR/jsonl-err"
  [ "$status" -eq 2 ]
  [ "$output" == "" ]
  grep -q 'line 1' "$BATS_TMPDIR/jsonl-err"
  grep -q 'parse error' "$BATS_TMPDIR/jsonl-err"
}

@test "jsonl conflicts with --ast" {
  run bash -c 'printf "{}\n" | ./jp --jsonl --ast @'
  [ "$status" -eq 1 ]
}

@test "jsonl conflicts with unquoted output" {
  run bash -c 'printf "{}\n" | ./jp --jsonl -u @'
  [ "$status" -eq 1 ]
}

@test "on-error requires jsonl" {
  run bash -c 'printf "{}\n" | ./jp --on-error=skip @'
  [ "$status" -eq 1 ]
}

@test "max-record-bytes requires jsonl" {
  run bash -c 'printf "{}\n" | ./jp --max-record-bytes=5 @'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects invalid on-error value" {
  run bash -c 'printf "{}\n" | ./jp --jsonl --on-error=bogus @'
  [ "$status" -eq 1 ]
}

@test "jsonl rejects invalid max-record-bytes value" {
  run bash -c 'printf "{}\n" | ./jp --jsonl --max-record-bytes=0 @'
  [ "$status" -eq 1 ]
}

@test "jsonl reads records from a file" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/jsonl-file"
  run ./jp --jsonl -f "$BATS_TMPDIR/jsonl-file" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}
