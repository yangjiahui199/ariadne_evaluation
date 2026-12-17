#!/usr/bin/env bash
# Verification harness: exercises every accumulated JSONL requirement at the
# CLI level and records real stdout/stderr and exit codes, then runs the Go
# test suite, coverage, and the bats + compliance suite.
set -u

cd "$(dirname "$0")/.."

JP=./jp
LOG=verify/verify.log
: > "$LOG"

# expr files used by the expression-entry cases.
EXPR_A=$(mktemp); printf 'foo' > "$EXPR_A"
EXPR_B=$(mktemp); printf 'foo.bar' > "$EXPR_B"
INFILE=$(mktemp); printf '{"foo": "bar"}\n{"foo": "baz"}\n' > "$INFILE"
trap 'rm -f "$EXPR_A" "$EXPR_B" "$INFILE"' EXIT

run_case() {
  local desc="$1"; local cmd="$2"
  {
    echo "================================================================"
    echo "CASE: $desc"
    echo "CMD : $cmd"
    bash -c "$cmd" > /tmp/v.out 2> /tmp/v.err
    local rc=$?
    echo "EXIT: $rc"
    echo "--- stdout ---"; cat /tmp/v.out
    echo "--- stderr ---"; cat /tmp/v.err
    echo
  } >> "$LOG"
}

# ---- Round 1: JSONL basics ----
run_case "jsonl basic positional"            "printf '{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n' | $JP --jsonl foo"
run_case "jsonl null result"                 "printf 'null\n{\"foo\":1}\n' | $JP --jsonl foo"
run_case "jsonl blank lines skipped"         "printf '{\"foo\":1}\n\n{\"foo\":2}\n' | $JP --jsonl foo"
run_case "jsonl CRLF"                        "printf '{\"foo\":1}\r\n{\"foo\":2}\r\n' | $JP --jsonl foo"
run_case "jsonl no trailing newline"         "printf '{\"foo\":1}' | $JP --jsonl foo"
run_case "jsonl empty input"                 "printf '' | $JP --jsonl foo"
run_case "jsonl bad JSON line number"        "printf '{\"foo\":1}\n\n{bad}\n' | $JP --jsonl foo"
run_case "jsonl from file"                   "$JP --jsonl -f $INFILE foo"

# ---- Round 2: --on-error ----
run_case "on-error stop (default)"           "printf '{\"foo\":\"a\"}\n{bad}\n{\"foo\":\"c\"}\n' | $JP --jsonl foo"
run_case "on-error skip continues"           "printf '{\"foo\":\"a\"}\n{bad}\n{\"foo\":\"c\"}\n' | $JP --jsonl --on-error=skip foo"
run_case "on-error skip no errors"           "printf '{\"foo\":1}\n{\"foo\":2}\n' | $JP --jsonl --on-error=skip foo"
run_case "invalid --on-error"                "printf '' | $JP --jsonl --on-error=bogus foo"
run_case "multiple values on one line"       "printf '1 2\n' | $JP --jsonl a"
run_case "trailing garbage"                  "printf '{\"a\":1}x\n' | $JP --jsonl a"
run_case "evaluation error line number"      "printf '{\"a\":1}\n1\n' | $JP --jsonl 'length(@)'"

# ---- Round 3: --max-record-bytes ----
run_case "overlong stop"                     "printf '1\n123456\n2\n' | $JP --jsonl --max-record-bytes=5 @"
run_case "overlong skip recovery"            "printf '1\n123456\n2\n' | $JP --jsonl --on-error=skip --max-record-bytes=5 @"
run_case "blank line overlong"               "printf '1\n    \n2\n' | $JP --jsonl --max-record-bytes=3 @"
run_case "invalid --max-record-bytes 0"      "printf '' | $JP --jsonl --max-record-bytes=0 foo"
run_case "invalid --max-record-bytes too big" "printf '' | $JP --jsonl --max-record-bytes=67108865 foo"
run_case "old mode --on-error"               "echo '{\"foo\":1}' | $JP --on-error=skip foo"
run_case "old mode --max-record-bytes"       "echo '{\"foo\":1}' | $JP --max-record-bytes=10 foo"

# ---- Round 5: expression entry + flag combinations ----
run_case "expr-file entry"                   "printf '{\"foo\":2}\n' | $JP --jsonl -e $EXPR_A"
run_case "both positional and expr-file"     "printf '' | $JP --jsonl -e $EXPR_A foo"
run_case "jsonl + --ast"                     "printf '' | $JP --jsonl --ast foo"
run_case "jsonl + --unquoted"                "printf '{\"foo\":\"x\"}\n' | $JP --jsonl --unquoted foo"
run_case "jsonl + --unquoted=false"          "printf '{\"foo\":\"x\"}\n' | $JP --jsonl --unquoted=false foo"
run_case "jsonl syntax error"                "printf '' | $JP --jsonl 'bad[expr'"

# ---- Old CLI unchanged ----
run_case "old mode basic"                    "echo '{\"foo\":\"bar\"}' | $JP foo"
run_case "old mode --unquoted"               "echo '{\"foo\":\"bar\"}' | $JP --unquoted foo"
run_case "old mode --ast"                    "printf '' | $JP --ast foo"
run_case "old mode expr-file"                "echo '{\"foo\":{\"bar\":\"baz\"}}' | $JP -u -e $EXPR_B"

# ---- Unit tests + coverage ----
{
  echo "================================================================"
  echo "go test ./..."
  echo "================================================================"
} >> "$LOG"
go test -count=1 ./... >> "$LOG" 2>&1
echo "go test exit: $?" >> "$LOG"

{
  echo "================================================================"
  echo "go test -coverprofile=coverage.out ./..."
  echo "================================================================"
} >> "$LOG"
go test -count=1 -coverprofile=coverage.out ./... >> "$LOG" 2>&1
echo "coverage test exit: $?" >> "$LOG"
go tool cover -func=coverage.out >> "$LOG" 2>&1

{
  echo "================================================================"
  echo "make test (bats + compliance)"
  echo "================================================================"
} >> "$LOG"
make test >> "$LOG" 2>&1
echo "make test exit: $?" >> "$LOG"

echo "verification complete; log written to $LOG"
