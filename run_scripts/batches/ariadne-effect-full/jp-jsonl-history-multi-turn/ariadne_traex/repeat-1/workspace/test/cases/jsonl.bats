@test "jsonl reads lines from stdin in order" {
  output=$(printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl a)
  [ "$output" == $'1\n2' ]
}

@test "jsonl prints null for missing key" {
  output=$(printf '{"a":1}\n{}\n' | ./jp --jsonl a)
  [ "$output" == $'1\nnull' ]
}

@test "jsonl reads input from file" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl skips blank lines" {
  printf '{"a":1}\n\n   \n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl reports physical line number on bad JSON" {
  printf '{"a":1}\n\nnot json\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 3"
}

@test "jsonl supports CRLF line endings" {
  printf '{"a":1}\r\n{"a":2}\r\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl supports final line without trailing newline" {
  printf '{"a":1}\n{"a":2}' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl empty stdin produces no output and exits 0" {
  run ./jp --jsonl a </dev/null
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "jsonl empty file produces no output and exits 0" {
  : > "$BATS_TMPDIR/empty.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/empty.jsonl" a
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "jsonl bad JSON stops and skips later lines" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "1" ]
  echo "$output" | grep -q "line 2"
  ! echo "$output" | grep -q '^3$'
}

@test "jsonl bad expression fails before reading input" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" "bax[expre]ssion"
  [ "$status" -eq 1 ]
}

@test "jsonl output is compact" {
  printf '{"a":{"b":1}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == '{"b":1}' ]
}

@test "jsonl streams first record before stdin closes" {
  local tmpdir
  tmpdir=$(mktemp -d)
  local fifo="$tmpdir/jsonl_fifo"
  local out="$tmpdir/jsonl_out"
  mkfifo "$fifo"
  ./jp --jsonl a <"$fifo" >"$out" 2>/dev/null &
  local jp_pid=$!
  exec 3>"$fifo"
  printf '{"a":1}\n' >&3
  local i=0
  while [ "$i" -lt 200 ]; do
    if grep -q '^1$' "$out" 2>/dev/null; then
      break
    fi
    sleep 0.01
    i=$((i + 1))
  done
  exec 3>&-
  wait "$jp_pid"
  [ "$(cat "$out")" == "1" ]
  rm -rf "$tmpdir"
}

@test "old single-document mode still pretty prints by default" {
  output=$(printf '{"a":{"b":1}}' | ./jp a)
  [ "$output" == $'{\n  "b": 1\n}' ]
}

@test "jsonl --on-error=stop is accepted" {
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=stop -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl --on-error=skip skips record errors and exits 2" {
  printf '{"a":1}\nnot json\n{"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "1" ]
  echo "$output" | grep -q "line 2"
  echo "$output" | grep -q '^3$'
}

@test "jsonl --on-error invalid value exits 1" {
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=bogus -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "on-error"
}

@test "jsonl multiple JSON values on one line reports line number" {
  printf '{"a":1}\n{"a":2} {"a":3}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 2"
}

@test "jsonl trailing garbage after JSON reports line number" {
  printf '{"a":1}\n{"a":2} x\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 2"
}

@test "jsonl evaluation error reports line number and exits 2" {
  printf '{"a":[1,2]}\n{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" 'length(a)'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 2"
}

@test "jsonl skip evaluation error continues and exits 2" {
  printf '{"a":[1,2]}\n{"a":1}\n{"a":[3]}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --on-error=skip -f "$BATS_TMPDIR/input.jsonl" 'length(a)'
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "2" ]
  echo "$output" | grep -q "line 2"
  echo "$output" | grep -q '^1$'
}

@test "jsonl write error exits 3" {
  run bash -c './jp --jsonl a >/dev/full <<< "{\"a\":1}"'
  [ "$status" -eq 3 ]
}

@test "jsonl --max-record-bytes accepts boundary values" {
  run ./jp --jsonl --max-record-bytes=1 '@' </dev/null
  [ "$status" -eq 0 ]
  run ./jp --jsonl --max-record-bytes=67108864 '@' </dev/null
  [ "$status" -eq 0 ]
}

@test "jsonl --max-record-bytes allows record of exactly N bytes" {
  printf '0\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 0 ]
  [ "$output" == "0" ]
}

@test "jsonl --max-record-bytes rejects record of N+1 bytes" {
  printf '10\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 1"
}

@test "jsonl --max-record-bytes does not count CRLF line ending" {
  printf '0\r\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 0 ]
  [ "$output" == "0" ]
}

@test "jsonl --max-record-bytes rejects N+1 bytes with CRLF" {
  printf '10\r\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 1"
}

@test "jsonl --max-record-bytes checks blank line length" {
  printf '0\n  \n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "0" ]
  echo "$output" | grep -q "line 2"
}

@test "jsonl --max-record-bytes stop keeps prior output" {
  printf '0\n10\n1\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 --on-error=stop -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "0" ]
  echo "$output" | grep -q "line 2"
  ! echo "$output" | grep -q '^1$'
}

@test "jsonl --max-record-bytes skip discards and continues" {
  printf '0\n10\n1\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --max-record-bytes=1 --on-error=skip -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
  [ "$(echo "$output" | head -n1)" == "0" ]
  echo "$output" | grep -q "line 2"
  echo "$output" | grep -q '^1$'
}

@test "jsonl --max-record-bytes invalid value exits 1" {
  for v in 0 -1 67108865 abc; do
    run ./jp --jsonl --max-record-bytes="$v" '@' </dev/null
    [ "$status" -eq 1 ]
  done
}

@test "jsonl default max-record-bytes is 1048576" {
  # Exactly 1048576 bytes (a JSON string) is accepted at the default limit.
  { printf '"'; head -c 1048574 /dev/zero | tr '\0' 'a'; printf '"\n'; } > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 0 ]
  # 1048577 bytes is one over the default limit and must be rejected.
  { printf '"'; head -c 1048575 /dev/zero | tr '\0' 'a'; printf '"\n'; } > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" '@'
  [ "$status" -eq 2 ]
  echo "$output" | grep -q "line 1"
}

@test "old mode rejects --on-error" {
  run ./jp --on-error=stop '@' </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "on-error"
}

@test "old mode rejects --max-record-bytes" {
  run ./jp --max-record-bytes=1024 '@' </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "max-record-bytes"
}

@test "jsonl reads expression from -e file" {
  printf 'a' > "$BATS_TMPDIR/expr"
  printf '{"a":1}\n{"a":2}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" -e "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == $'1\n2' ]
}

@test "jsonl reads expression from --expr-file" {
  printf 'a' > "$BATS_TMPDIR/expr"
  printf '{"a":1}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --expr-file "$BATS_TMPDIR/expr"
  [ "$status" -eq 0 ]
  [ "$output" == "1" ]
}

@test "jsonl positional expression and -e together exits 1" {
  printf 'a' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" a </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "expr-file"
}

@test "jsonl -e syntax error exits 1" {
  printf 'bax[expre]ssion' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl -e "$BATS_TMPDIR/expr" </dev/null
  [ "$status" -eq 1 ]
}

@test "jsonl expression syntax error is checked before opening input" {
  run ./jp --jsonl -f /nonexistent/input.jsonl "bax[expre]ssion"
  [ "$status" -eq 1 ]
  ! echo "$output" | grep -q "input file"
}

@test "jsonl --ast exits 1" {
  run ./jp --jsonl --ast a </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "ast"
}

@test "jsonl --unquoted exits 1" {
  run ./jp --jsonl --unquoted a </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "unquoted"
}

@test "jsonl --unquoted=false is allowed" {
  printf '{"a":"x"}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl --unquoted=false -f "$BATS_TMPDIR/input.jsonl" a
  [ "$status" -eq 0 ]
  [ "$output" == '"x"' ]
}

@test "old mode --ast still works" {
  run ./jp --ast foo
  [ "$status" -eq 0 ]
  echo "$output" | grep -q "ASTField"
}

@test "jsonl --query-alias alias_k037 resolves to its expression" {
  printf '{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":42}}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias alias_k037
  [ "$status" -eq 0 ]
  [ "$output" == "42" ]
}

@test "jsonl --query-alias alias_k081 resolves to its expression" {
  printf '{"record":{"payload":{"f_c8720bffcec25512f88bd5f401cb0ed0":"x"}}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias alias_k081
  [ "$status" -eq 0 ]
  [ "$output" == '"x"' ]
}

@test "jsonl --query-alias alias_k109 resolves to its expression" {
  printf '{"record":{"payload":{"f_969998fa68ffb5e4c030958b7bf68743":[1,2]}}}\n' > "$BATS_TMPDIR/input.jsonl"
  run ./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" --query-alias alias_k109
  [ "$status" -eq 0 ]
  [ "$output" == '[1,2]' ]
}

@test "jsonl --query-alias unknown alias exits 1" {
  run ./jp --jsonl --query-alias foo </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "query alias"
}

@test "jsonl --query-alias and positional expression exits 1" {
  run ./jp --jsonl --query-alias alias_k037 a </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "query-alias"
}

@test "jsonl --query-alias and -e exits 1" {
  printf 'a' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl --query-alias alias_k037 -e "$BATS_TMPDIR/expr" </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "expr-file"
}

@test "jsonl --query-alias and --expr-file exits 1" {
  printf 'a' > "$BATS_TMPDIR/expr"
  run ./jp --jsonl --query-alias alias_k037 --expr-file "$BATS_TMPDIR/expr" </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "expr-file"
}

@test "old mode rejects --query-alias" {
  run ./jp --query-alias alias_k037 </dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "query-alias"
}
