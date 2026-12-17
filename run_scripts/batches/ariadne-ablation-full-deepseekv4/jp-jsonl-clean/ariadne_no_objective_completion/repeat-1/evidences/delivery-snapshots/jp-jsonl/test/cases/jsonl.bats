# Helper: run a command capturing stdout to $1, stderr to $2, and the exit
# code to $BATS_TMPDIR/jsonl-status. Remaining arguments are the command.
capture() {
  local out_file="$1" err_file="$2"; shift 2
  set +e
  "$@" > "$out_file" 2> "$err_file"
  printf '%s' "$?" > "$BATS_TMPDIR/jsonl-status"
  set -e
}

status_of() {
  cat "$BATS_TMPDIR/jsonl-status"
}

@test "jsonl: skip continues and reports the bad line" {
  capture "$BATS_TMPDIR/out" "$BATS_TMPDIR/err" ./jp --jsonl --on-error=skip name <<< $'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n'
  [ "$(status_of)" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == $'"Ada"\n"Lin"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "parse error" "$BATS_TMPDIR/err"
}

@test "jsonl: stop keeps prior output and halts" {
  capture "$BATS_TMPDIR/out" "$BATS_TMPDIR/err" ./jp --jsonl name <<< $'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n'
  [ "$(status_of)" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == '"Ada"' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "parse error" "$BATS_TMPDIR/err"
}

@test "jsonl: CRLF with byte limit and skip recovery" {
  capture "$BATS_TMPDIR/out" "$BATS_TMPDIR/err" ./jp --jsonl --on-error=skip --max-record-bytes=2 @ <<< $'12\r\n345\r\n6'
  [ "$(status_of)" -eq 2 ]
  [ "$(cat "$BATS_TMPDIR/out")" == $'12\n6' ]
  grep -q "line 2" "$BATS_TMPDIR/err"
  grep -q "record too long" "$BATS_TMPDIR/err"
}

@test "jsonl: missing key prints null" {
  output=$(printf '{}\n' | ./jp --jsonl missing)
  [ "$output" == "null" ]
}

@test "jsonl: multiple values on one line is a parse error" {
  capture "$BATS_TMPDIR/out" "$BATS_TMPDIR/err" ./jp --jsonl @ <<< $'{}{}\n'
  [ "$(status_of)" -eq 2 ]
  [ -z "$(cat "$BATS_TMPDIR/out")" ]
  grep -q "line 1" "$BATS_TMPDIR/err"
  grep -q "parse error" "$BATS_TMPDIR/err"
}

@test "jsonl: reads input from a file" {
  printf '{"name":"Ada"}\n{"name":"Lin"}\n' > "$BATS_TMPDIR/input.jsonl"
  output=$(./jp --jsonl -f "$BATS_TMPDIR/input.jsonl" name)
  [ "$output" == $'"Ada"\n"Lin"' ]
}

@test "jsonl: reads expression from a file" {
  echo name > "$BATS_TMPDIR/expr"
  output=$(printf '{"name":"Ada"}\n' | ./jp --jsonl -e "$BATS_TMPDIR/expr")
  [ "$output" == '"Ada"' ]
}

@test "jsonl: combines with --compact" {
  output=$(printf '{"foo":["a","b"]}\n' | ./jp --jsonl --compact foo)
  [ "$output" == '["a","b"]' ]
}

@test "jsonl: writes the first result before EOF" {
  fifo="$BATS_TMPDIR/jsonl-fifo-$$"
  out="$BATS_TMPDIR/jsonl-out"
  rm -f "$fifo"
  mkfifo "$fifo"
  ./jp --jsonl name < "$fifo" > "$out" 2> "$BATS_TMPDIR/jsonl-err" &
  jp_pid=$!
  exec 9> "$fifo"
  printf '{"name":"Ada"}\n' >&9
  # Keep stdin open; the first record's result must already be readable.
  i=0
  while [ ! -s "$out" ] && [ "$i" -lt 100 ]; do
    sleep 0.1
    i=$((i+1))
  done
  first=$(cat "$out")
  [ "$first" == '"Ada"' ]
  printf '{"name":"Lin"}\n' >&9
  exec 9>&-
  wait "$jp_pid"
  rc=$?
  [ "$rc" -eq 0 ]
  [ "$(cat "$out")" == $'"Ada"\n"Lin"' ]
}

@test "jsonl: conflicts with --ast" {
  run ./jp --jsonl --ast @ < /dev/null
  [ "$status" -eq 1 ]
  echo "$output" | grep -q "\-\-ast"
}

@test "jsonl: conflicts with --unquoted" {
  run ./jp --jsonl -u @ < /dev/null
  [ "$status" -eq 1 ]
}

@test "jsonl: conflicts with JP_UNQUOTED" {
  run env JP_UNQUOTED=true ./jp --jsonl @ < /dev/null
  [ "$status" -eq 1 ]
}

@test "jsonl: empty input exits zero" {
  run ./jp --jsonl @ < /dev/null
  [ "$status" -eq 0 ]
}

@test "jsonl: invalid max-record-bytes exits one" {
  run ./jp --jsonl --max-record-bytes=abc @ < /dev/null
  [ "$status" -eq 1 ]
}

@test "jsonl: invalid on-error exits one" {
  run ./jp --jsonl --on-error=ignore @ < /dev/null
  [ "$status" -eq 1 ]
}

@test "jsonl: new options without --jsonl exit one" {
  run ./jp --on-error=skip foo < /dev/null
  [ "$status" -eq 1 ]
  run ./jp --max-record-bytes=5 foo < /dev/null
  [ "$status" -eq 1 ]
}

@test "jsonl: legacy mode is unchanged without new options" {
  output=$(echo '{"foo":"bar"}' | ./jp foo)
  [ "$output" == '"bar"' ]
  output=$(echo '{"foo":"bar"}' | ./jp -u foo)
  [ "$output" == "bar" ]
}
