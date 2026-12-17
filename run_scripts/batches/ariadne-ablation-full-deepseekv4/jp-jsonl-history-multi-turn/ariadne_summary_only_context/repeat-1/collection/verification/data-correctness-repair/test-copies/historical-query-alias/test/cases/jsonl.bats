@test "JSONL reads from stdin in order" {
  printf '%s\n' '{"a":1}' '{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL reads from file" {
  printf '%s\n' '{"a":1}' '{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL combines with expr-file" {
  printf '%s\n' '{"a":1}' '{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  echo 'a' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL rejects both positional and expr-file expression entries" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  echo 'a' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "positional"
}

@test "JSONL rejects --ast" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --ast a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "\-\-ast"
}

@test "JSONL rejects --unquoted" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --unquoted a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "\-\-unquoted"
}

@test "JSONL accepts --unquoted=false" {
  printf '{"a":"x"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --unquoted=false a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == '"x"' ]
}

@test "JSONL prints null for missing keys" {
  printf '%s\n' '{"a":1}' '{"b":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
null" ]
}

@test "JSONL skips blank lines" {
  printf '{"a":1}\n\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL handles CRLF line endings" {
  printf '{"a":1}\r\n{"a":2}\r\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL handles final line without newline" {
  printf '{"a":1}\n{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL empty input exits 0 with no output" {
  printf '' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "" ]
}

@test "JSONL bad expression fails before reading input" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl "bax[expre]ssion" < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
}

@test "JSONL bad JSON reports physical line number" {
  printf '{"a":1}\n\nnot json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 3"
}

@test "JSONL bad JSON stops processing later lines" {
  printf '{"a":1}\nnot json\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL default on-error stops and keeps prior output" {
  printf '{"a":1}\nnot json\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL --on-error=stop stops on bad JSON" {
  printf '{"a":1}\nnot json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=stop a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL --on-error=skip skips bad record and exits 2" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl --on-error=skip a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1
3" ]
}

@test "JSONL --on-error=skip reports bad line number" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL --on-error=skip no errors exits 0" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "1
2" ]
}

@test "JSONL invalid --on-error exits 1" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=bogus a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "on-error"
}

@test "JSONL multiple JSON values reports physical line" {
  printf '{"a":1}\n{"a":2} {"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL trailing garbage reports physical line" {
  printf '{"a":1}\n{"a":2}x\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL evaluation error reports physical line" {
  printf '{"a":[1,2]}\n{"a":5}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl 'length(a)' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL accepts --max-record-bytes boundary values" {
  printf '0\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 @ < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "0" ]

  printf 'null\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=67108864 @ < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "null" ]
}

@test "JSONL invalid --max-record-bytes exits 1" {
  printf 'null\n' > "$BATS_TMPDIR/input.jsonl"
  for val in 0 -1 67108865 abc; do
    run ./jp --jsonl --max-record-bytes="$val" @ < "$BATS_TMPDIR/input.jsonl"
    [ "$status" -eq 1 ]
    echo "$output" | grep "max-record-bytes"
  done
}

@test "JSONL --max-record-bytes accepts N bytes and rejects N+1" {
  # "aaa" is a 5-byte record.
  printf '"aaa"\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=5 @ < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == '"aaa"' ]

  # "aaaa" is a 6-byte record.
  printf '"aaaa"\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=5 @ < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 1"
}

@test "JSONL --max-record-bytes excludes CRLF terminator" {
  # "abc" is 5 bytes; the \r\n terminator must not be counted.
  printf '"abc"\r\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=5 @ < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == '"abc"' ]
}

@test "JSONL --max-record-bytes checks blank line length first" {
  # 3 spaces at limit 3 is a blank line and is skipped.
  printf '   \n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=3 a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "" ]

  # 4 spaces exceeds the limit and is a record error, not a skipped blank line.
  printf '    \n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=3 a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 1"
}

@test "JSONL overlong record stop keeps prior output and exits 2" {
  printf '{"a":1}\n"toolong"\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl --max-record-bytes=8 a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1" ]
}

@test "JSONL overlong record skip continues and exits 2" {
  printf '{"a":1}\n"toolong"\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run bash -c './jp --jsonl --on-error=skip --max-record-bytes=8 a 2>/dev/null' < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  [ "$output" == "1
3" ]
}

@test "JSONL overlong record reports physical line number" {
  printf '{"a":1}\n"toolong"\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip --max-record-bytes=8 a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 2 ]
  echo "$output" | grep "line 2"
}

@test "JSONL-only options are rejected in legacy mode" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.json"
  run ./jp --on-error=stop a < "$BATS_TMPDIR/input.json"
  [ "$status" -eq 1 ]
  echo "$output" | grep "jsonl"

  run ./jp --max-record-bytes=1024 a < "$BATS_TMPDIR/input.json"
  [ "$status" -eq 1 ]
  echo "$output" | grep "jsonl"
}

@test "legacy mode without JSONL-only options still works" {
  printf '{"a":1}' > "$BATS_TMPDIR/input.json"
  run ./jp a < "$BATS_TMPDIR/input.json"
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "JSONL --query-alias resolves alias_k037" {
  printf '%s\n' '{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":37}}}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --query-alias alias_k037 < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "37" ]
}

@test "JSONL --query-alias resolves alias_k081" {
  printf '%s\n' '{"record":{"payload":{"f_c8720bffcec25512f88bd5f401cb0ed0":81}}}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --query-alias alias_k081 < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "81" ]
}

@test "JSONL --query-alias resolves alias_k109" {
  printf '%s\n' '{"record":{"payload":{"f_969998fa68ffb5e4c030958b7bf68743":109}}}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --query-alias alias_k109 < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 0 ]
  [ "$output" == "109" ]
}

@test "JSONL --query-alias rejects unknown alias" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --query-alias alias_k001 < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "query-alias"
}

@test "JSONL --query-alias rejects positional expression" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --query-alias alias_k037 a < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "query-alias"
}

@test "JSONL --query-alias rejects expr-file" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  echo 'a' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl --query-alias alias_k037 -e "$BATS_TMPDIR/expr" < "$BATS_TMPDIR/input.jsonl"
  [ "$status" -eq 1 ]
  echo "$output" | grep "query-alias"
}

@test "JSONL --query-alias rejects outside --jsonl" {
  printf '{"a":1}' > "$BATS_TMPDIR/input.json"
  run ./jp --query-alias alias_k037 < "$BATS_TMPDIR/input.json"
  [ "$status" -eq 1 ]
  echo "$output" | grep "query-alias"
}
