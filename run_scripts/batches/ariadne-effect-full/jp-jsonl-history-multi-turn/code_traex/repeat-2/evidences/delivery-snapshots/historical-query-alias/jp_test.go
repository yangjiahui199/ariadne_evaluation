package main

import (
	"bufio"
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

// processJSONL unit tests exercise the JSONL core directly with in-memory
// readers/writers so error output (including physical line numbers) can be
// asserted precisely.

func runJSONLInProc(expr, input string) (stdout, stderr string, code int) {
	return runJSONLInProcMode(expr, input, false)
}

func runJSONLInProcMode(expr, input string, skipErrors bool) (stdout, stderr string, code int) {
	return runJSONLInProcLimit(expr, input, skipErrors, 1048576)
}

func runJSONLInProcLimit(expr, input string, skipErrors bool, maxRecordBytes int) (stdout, stderr string, code int) {
	compiled := jmespath.MustCompile(expr)
	var out, errOut bytes.Buffer
	code = processJSONL(compiled, strings.NewReader(input), &out, &errOut, skipErrors, maxRecordBytes)
	return out.String(), errOut.String(), code
}

// jsonStringRecord returns a JSON string literal whose raw byte length (including
// the surrounding quotes) is exactly n. It requires n >= 2.
func jsonStringRecord(n int) string {
	return `"` + strings.Repeat("a", n-2) + `"`
}

func TestProcessJSONLMultipleRecordsInOrder(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":\"a\"}\n{\"foo\":\"b\"}\n{\"foo\":\"c\"}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"a\"\n\"b\"\n\"c\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLNullResult(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n{\"bar\":2}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\nnull\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n\n   \n{\"foo\":2}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLBlankLinesCountedForErrors(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n\nnot-json\n{\"foo\":3}\n")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q (processing should stop at the bad line)", out, want)
	}
	if !strings.Contains(errOut, "(line 3)") {
		t.Fatalf("stderr = %q, want it to reference physical line 3 (blank line counted)", errOut)
	}
}

func TestProcessJSONLCRLF(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\r\n{\"foo\":2}\r\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLNoTrailingNewline(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n{\"foo\":2}")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
}

func TestProcessJSONLLongLine(t *testing.T) {
	// A record longer than bufio.MaxScanTokenSize (64KiB) must not be truncated.
	long := strings.Repeat("x", 100000)
	input := "{\"foo\":\"" + long + "\"}\n"
	out, errOut, code := runJSONLInProc("foo", input)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	want := "\"" + long + "\"\n"
	if out != want {
		t.Fatalf("long line output truncated: got %d bytes, want %d", len(out), len(want))
	}
}

func TestProcessJSONLWhitespaceInsideRecordIsNotBlank(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\": \"a b\"}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"a b\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

// on-error unit tests exercise the stop/skip strategies, the four record error
// classes and the stream read/write error exit code directly against
// processJSONL.

func TestProcessJSONLStopKeepsOutputAndStops(t *testing.T) {
	out, errOut, code := runJSONLInProcMode("foo", "{\"foo\":1}\n{oops}\n{\"foo\":3}\n", false)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q (stop must keep already-written output)", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestProcessJSONLSkipContinuesAndReturns2(t *testing.T) {
	out, errOut, code := runJSONLInProcMode("foo", "{\"foo\":1}\n{oops}\n{\"foo\":3}\n", true)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n3\n"; out != want {
		t.Fatalf("output = %q, want %q (skip must continue with valid records)", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestProcessJSONLSkipWithoutErrorsReturns0(t *testing.T) {
	out, errOut, code := runJSONLInProcMode("foo", "{\"foo\":1}\n{\"foo\":2}\n", true)
	if code != 0 {
		t.Fatalf("code = %d, want 0 (stderr = %q)", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLMultipleValuesOnOneLineReportsLine(t *testing.T) {
	out, errOut, code := runJSONLInProcMode("foo", "{\"foo\":1}\n{\"foo\":2} {\"foo\":3}\n", true)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestProcessJSONLTrailingGarbageReportsLine(t *testing.T) {
	out, errOut, code := runJSONLInProcMode("foo", "{\"foo\":1}\n{\"foo\":2}junk\n", true)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestProcessJSONLEvaluationErrorReportsLineAndIsRecordError(t *testing.T) {
	// length(foo) fails at evaluation time when foo is a number.
	compiled := jmespath.MustCompile("length(foo)")
	var out, errOut bytes.Buffer
	code := processJSONL(compiled, strings.NewReader("{\"foo\":123}\n"), &out, &errOut, true, 1048576)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut.String())
	}
	if out.String() != "" {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "(line 1)") {
		t.Fatalf("stderr = %q, want physical line 1", errOut.String())
	}
}

// errReader returns a single valid record and then fails, simulating a stream
// read error after some data has been consumed.
type errReader struct {
	delivered bool
}

func (r *errReader) Read(p []byte) (int, error) {
	if !r.delivered {
		r.delivered = true
		return copy(p, "{\"foo\":1}\n"), nil
	}
	return 0, errors.New("read boom")
}

// errWriter fails on every write.
type errWriter struct{}

func (w *errWriter) Write(p []byte) (int, error) { return 0, errors.New("write boom") }

func TestProcessJSONLStreamReadErrorReturns3(t *testing.T) {
	for _, skip := range []bool{false, true} {
		compiled := jmespath.MustCompile("foo")
		var out, errOut bytes.Buffer
		code := processJSONL(compiled, &errReader{}, &out, &errOut, skip, 1048576)
		if code != 3 {
			t.Fatalf("skip=%v: code = %d, want 3 (stderr = %q)", skip, code, errOut.String())
		}
		if !strings.Contains(errOut.String(), "Error reading input") {
			t.Fatalf("skip=%v: stderr = %q, want read error", skip, errOut.String())
		}
	}
}

func TestProcessJSONLStreamWriteErrorReturns3(t *testing.T) {
	for _, skip := range []bool{false, true} {
		compiled := jmespath.MustCompile("foo")
		var errOut bytes.Buffer
		code := processJSONL(compiled, strings.NewReader("{\"foo\":1}\n"), &errWriter{}, &errOut, skip, 1048576)
		if code != 3 {
			t.Fatalf("skip=%v: code = %d, want 3 (stderr = %q)", skip, code, errOut.String())
		}
		if !strings.Contains(errOut.String(), "Error writing output") {
			t.Fatalf("skip=%v: stderr = %q, want write error", skip, errOut.String())
		}
	}
}

// max-record-bytes unit tests exercise the byte-length boundary (N allowed,
// N+1 a record error), CRLF/multibyte accounting, blank-line length checking
// and overlong-line recovery directly against processJSONL.

func TestProcessJSONLMaxRecordBytesBoundaryLF(t *testing.T) {
	const n = 10
	out, errOut, code := runJSONLInProcLimit("@", jsonStringRecord(n)+"\n", false, n)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (exactly N bytes must be allowed)", out, want)
	}
}

func TestProcessJSONLMaxRecordBytesBoundaryCRLF(t *testing.T) {
	const n = 10
	out, errOut, code := runJSONLInProcLimit("@", jsonStringRecord(n)+"\r\n", false, n)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (CRLF must not count toward record length)", out, want)
	}
}

func TestProcessJSONLMaxRecordBytesBoundaryNoNewline(t *testing.T) {
	const n = 10
	out, errOut, code := runJSONLInProcLimit("@", jsonStringRecord(n), false, n)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (final line without newline must be allowed)", out, want)
	}
}

func TestProcessJSONLMaxRecordBytesOverlongStop(t *testing.T) {
	const n = 10
	// A valid N-byte record, then an N+1-byte record. stop must keep the first
	// output line and stop at the overlong record.
	input := jsonStringRecord(n) + "\n" + jsonStringRecord(n+1) + "\n"
	out, errOut, code := runJSONLInProcLimit("@", input, false, n)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (stop must keep already-written output)", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesOverlongSkip(t *testing.T) {
	const n = 10
	// overlong record, then a valid record. skip must discard the overlong
	// record and continue, still returning 2 at the end.
	input := jsonStringRecord(n+1) + "\n" + jsonStringRecord(n) + "\n"
	out, errOut, code := runJSONLInProcLimit("@", input, true, n)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (skip must continue with valid records)", out, want)
	}
	if !strings.Contains(errOut, "(line 1)") {
		t.Fatalf("stderr = %q, want physical line 1", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesBlankLineWithinLimitSkipped(t *testing.T) {
	const n = 10
	// A 5-space blank line is within the limit and must still be skipped.
	input := jsonStringRecord(n) + "\n" + "     \n" + jsonStringRecord(n) + "\n"
	out, errOut, code := runJSONLInProcLimit("@", input, false, n)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n" + jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLMaxRecordBytesBlankLineOverlong(t *testing.T) {
	const n = 10
	// A blank line of 11 spaces exceeds N and must be a record error, not a skip.
	input := jsonStringRecord(n) + "\n" + strings.Repeat(" ", n+1) + "\n" + jsonStringRecord(n) + "\n"
	out, errOut, code := runJSONLInProcLimit("@", input, false, n)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (overlong blank line must be a record error)", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesMultibyteUTF8(t *testing.T) {
	// "é" is 2 bytes in UTF-8, so three "é" characters are 6 bytes. With N=5 the
	// record is overlong even though it has only 3 characters.
	const n = 5
	record := `"` + strings.Repeat("\u00e9", 3) + `"`
	input := record + "\n"
	out, errOut, code := runJSONLInProcLimit("@", input, false, n)
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (6 bytes > N=5)", out)
	}
	if !strings.Contains(errOut, "(line 1)") {
		t.Fatalf("stderr = %q, want physical line 1", errOut)
	}
}

// CLI-level tests build the jp binary once and exercise flag wiring, stdin/file
// input, exit codes and old-mode regression.

var (
	buildOnce sync.Once
	binPath   string
	binDir    string
	buildErr  error
)

func jpBinary(t *testing.T) string {
	t.Helper()
	buildOnce.Do(func() {
		dir, err := os.MkdirTemp("", "jp-test-bin")
		if err != nil {
			buildErr = err
			return
		}
		binDir = dir
		binPath = filepath.Join(dir, "jp")
		cmd := exec.Command("go", "build", "-o", binPath, ".")
		if out, err := cmd.CombinedOutput(); err != nil {
			buildErr = fmt.Errorf("go build: %v\n%s", err, out)
		}
	})
	if buildErr != nil {
		t.Fatalf("building jp: %v", buildErr)
	}
	return binPath
}

// TestMain removes the temporary directory that holds the test-built jp binary
// after the whole suite has finished, so the tests leave no temp files behind.
func TestMain(m *testing.M) {
	code := m.Run()
	if binDir != "" {
		_ = os.RemoveAll(binDir)
	}
	os.Exit(code)
}

func runJP(t *testing.T, stdin string, args ...string) (stdout, stderr string, code int) {
	t.Helper()
	cmd := exec.Command(jpBinary(t), args...)
	cmd.Stdin = strings.NewReader(stdin)
	var outBuf, errBuf bytes.Buffer
	cmd.Stdout = &outBuf
	cmd.Stderr = &errBuf
	err := cmd.Run()
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			code = ee.ExitCode()
		} else {
			t.Fatalf("running jp: %v", err)
		}
	}
	return outBuf.String(), errBuf.String(), code
}

func TestCLIJSONLFromStdin(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n", "--jsonl", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n\"baz\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLFromFile(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"x\"}\n{\"foo\":\"y\"}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "", "--jsonl", "-f", input, "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"x\"\n\"y\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLExprFile(t *testing.T) {
	dir := t.TempDir()
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n", "--jsonl", "-e", exprFile)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n\"baz\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLExprFileWithFilenameInput(t *testing.T) {
	dir := t.TempDir()
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0o644); err != nil {
		t.Fatal(err)
	}
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"x\"}\n{\"foo\":\"y\"}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "", "--jsonl", "-e", exprFile, "-f", input)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"x\"\n\"y\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLExprFileAndPositionalConflict(t *testing.T) {
	dir := t.TempDir()
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "--jsonl", "-e", exprFile, "foo")
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr = %q)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (conflict must fail before reading input)", out)
	}
	if !strings.Contains(errOut, "--expr-file") {
		t.Fatalf("stderr = %q, want mutual-exclusion usage error mentioning --expr-file", errOut)
	}
}

func TestCLIJSONLExprFileBadExpression(t *testing.T) {
	dir := t.TempDir()
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("foo["), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "-e", exprFile)
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr = %q)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (bad expression must fail before reading input)", out)
	}
	if errOut == "" {
		t.Fatal("expected error output on stderr")
	}
}

// --query-alias tests: the three supported aliases resolve to the exact JMESPath
// expressions from the session's original alias table, unknown aliases and
// invalid combinations are usage errors, and old mode rejects the flag.

func TestQueryAliasTableValues(t *testing.T) {
	want := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	if len(queryAliases) != len(want) {
		t.Fatalf("queryAliases has %d entries, want %d", len(queryAliases), len(want))
	}
	for alias, expr := range want {
		if got := queryAliases[alias]; got != expr {
			t.Fatalf("queryAliases[%q] = %q, want %q", alias, got, expr)
		}
	}
}

func TestCLIJSONLQueryAliasMapping(t *testing.T) {
	for _, alias := range []string{"alias_k037", "alias_k081", "alias_k109"} {
		expr := queryAliases[alias]
		field := strings.TrimPrefix(expr, "record.payload.")
		record := `{"record":{"payload":{"` + field + `":"hello"}}}`
		input := record + "\n"
		outAlias, errOut, code := runJP(t, input, "--jsonl", "--query-alias", alias)
		if code != 0 {
			t.Fatalf("%s: code = %d, stderr = %q", alias, code, errOut)
		}
		outExpr, exprErr, exprCode := runJP(t, input, "--jsonl", expr)
		if exprCode != 0 {
			t.Fatalf("%s direct expression: code = %d, stderr = %q", alias, exprCode, exprErr)
		}
		if want := "\"hello\"\n"; outAlias != want {
			t.Fatalf("%s: output = %q, want %q", alias, outAlias, want)
		}
		if outAlias != outExpr {
			t.Fatalf("%s: alias output = %q, direct expression output = %q", alias, outAlias, outExpr)
		}
	}
}

func TestCLIJSONLQueryAliasUnknown(t *testing.T) {
	for _, alias := range []string{"alias_k001", "alias_k999", "bogus"} {
		out, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "--query-alias", alias)
		if code != 1 {
			t.Fatalf("%q: code = %d, want 1 (stderr = %q)", alias, code, errOut)
		}
		if out != "" {
			t.Fatalf("%q: output = %q, want empty", alias, out)
		}
		if !strings.Contains(errOut, "--query-alias") {
			t.Fatalf("%q: stderr = %q, want it to mention --query-alias", alias, errOut)
		}
	}
}

func TestCLIJSONLQueryAliasPositionalConflict(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "--query-alias", "alias_k037", "foo")
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr = %q)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (conflict must fail before reading input)", out)
	}
	if !strings.Contains(errOut, "--query-alias") {
		t.Fatalf("stderr = %q, want it to mention --query-alias", errOut)
	}
}

func TestCLIJSONLQueryAliasExprFileConflict(t *testing.T) {
	dir := t.TempDir()
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "--query-alias", "alias_k037", "-e", exprFile)
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr = %q)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (conflict must fail before reading input)", out)
	}
	if !strings.Contains(errOut, "--query-alias") {
		t.Fatalf("stderr = %q, want it to mention --query-alias", errOut)
	}
}

func TestCLIOldModeQueryAlias(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "--query-alias", "alias_k037", "foo")
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr = %q)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--query-alias") {
		t.Fatalf("stderr = %q, want it to mention --query-alias", errOut)
	}
}

func TestCLIJSONLAstConflict(t *testing.T) {
	for _, args := range [][]string{
		{"--jsonl", "--ast", "foo"},
		{"--ast", "--jsonl", "foo"},
	} {
		out, errOut, code := runJP(t, "{\"foo\":1}\n", args...)
		if code != 1 {
			t.Fatalf("args %v: code = %d, want 1 (stderr = %q)", args, code, errOut)
		}
		if out != "" {
			t.Fatalf("args %v: output = %q, want empty", args, out)
		}
		if !strings.Contains(errOut, "--ast") {
			t.Fatalf("args %v: stderr = %q, want it to mention --ast", args, errOut)
		}
	}
}

func TestCLIJSONLUnquotedConflict(t *testing.T) {
	for _, args := range [][]string{
		{"--jsonl", "--unquoted", "foo"},
		{"--jsonl", "-u", "foo"},
		{"--jsonl", "--unquoted=true", "foo"},
	} {
		out, errOut, code := runJP(t, "{\"foo\":1}\n", args...)
		if code != 1 {
			t.Fatalf("args %v: code = %d, want 1 (stderr = %q)", args, code, errOut)
		}
		if out != "" {
			t.Fatalf("args %v: output = %q, want empty", args, out)
		}
		if !strings.Contains(errOut, "--unquoted") {
			t.Fatalf("args %v: stderr = %q, want it to mention --unquoted", args, errOut)
		}
	}
}

func TestCLIJSONLUnquotedEnvConflict(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	out, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "foo")
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr = %q)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--unquoted") {
		t.Fatalf("stderr = %q, want it to mention --unquoted", errOut)
	}
}

func TestCLIJSONLUnquotedFalseAllowed(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "--jsonl", "--unquoted=false", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLBadJSONStopsWithLineNumber(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n\n{oops}\n{\"foo\":3}\n", "--jsonl", "foo")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "(line 3)") {
		t.Fatalf("stderr = %q, want physical line 3", errOut)
	}
}

func TestCLIJSONLOnErrorSkipContinues(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n{oops}\n{\"foo\":3}\n", "--jsonl", "--on-error=skip", "foo")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n3\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestCLIJSONLOnErrorStopIsDefault(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n{oops}\n{\"foo\":3}\n", "--jsonl", "foo")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q (default stop must stop at first error)", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestCLIJSONLOnErrorStopKeepsOutput(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n{oops}\n{\"foo\":3}\n", "--jsonl", "--on-error=stop", "foo")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLOnErrorInvalidValue(t *testing.T) {
	_, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "--on-error=bogus", "foo")
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr = %q)", code, errOut)
	}
	if !strings.Contains(errOut, "--on-error") {
		t.Fatalf("stderr = %q, want it to mention --on-error", errOut)
	}
}

func TestCLIJSONLOnErrorEvaluationErrorLineNumber(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"a\"}\n{\"foo\":123}\n", "--jsonl", "--on-error=skip", "length(foo)")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestCLIJSONLOnErrorTrailingGarbageLineNumber(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n{\"foo\":2}junk\n", "--jsonl", "--on-error=skip", "foo")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestCLIJSONLEmptyInput(t *testing.T) {
	out, errOut, code := runJP(t, "", "--jsonl", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
}

func TestCLIJSONLBadExpressionFailsBeforeReading(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "foo[")
	if code == 0 {
		t.Fatal("expected non-zero exit code for bad expression")
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (expression must fail before any record)", out)
	}
	if errOut == "" {
		t.Fatal("expected error output on stderr")
	}
}

func TestCLIJSONLStreamsFromStdin(t *testing.T) {
	cmd := exec.Command(jpBinary(t), "--jsonl", "foo")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}

	// Kill and reap the child on every failure/timeout path so a blocked read
	// can never leave a running subprocess behind.
	exited := false
	reaped := false
	defer func() {
		if !exited {
			_ = cmd.Process.Kill()
		}
		if !reaped {
			_ = cmd.Wait()
		}
	}()

	stdoutReader := bufio.NewReader(stdout)

	// The first complete record must be emitted while stdin is still open.
	if _, err := io.WriteString(stdin, "{\"foo\":\"first\"}\n"); err != nil {
		t.Fatal(err)
	}
	type readResult struct {
		data string
		err  error
	}
	firstCh := make(chan readResult, 1)
	go func() {
		line, err := stdoutReader.ReadString('\n')
		firstCh <- readResult{line, err}
	}()
	select {
	case r := <-firstCh:
		if r.err != nil {
			t.Fatalf("reading streamed line: %v", r.err)
		}
		if r.data != "\"first\"\n" {
			t.Fatalf("streamed line = %q, want %q", r.data, "\"first\"\n")
		}
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for output while stdin still open (not streaming)")
	}

	if _, err := io.WriteString(stdin, "{\"foo\":\"second\"}\n"); err != nil {
		t.Fatal(err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatal(err)
	}

	restCh := make(chan readResult, 1)
	go func() {
		rest, err := io.ReadAll(stdoutReader)
		restCh <- readResult{string(rest), err}
	}()
	select {
	case r := <-restCh:
		if r.err != nil {
			t.Fatalf("reading remaining output: %v", r.err)
		}
		if r.data != "\"second\"\n" {
			t.Fatalf("remaining output = %q, want %q", r.data, "\"second\"\n")
		}
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for remaining output after closing stdin")
	}

	// Bound the final wait: if jp does not exit on its own, kill it so the test
	// cannot hang. cmd.Wait is called exactly once, here in the main goroutine.
	waitDone := make(chan struct{})
	go func() {
		select {
		case <-time.After(5 * time.Second):
			_ = cmd.Process.Kill()
		case <-waitDone:
		}
	}()
	err = cmd.Wait()
	reaped = true
	close(waitDone)
	if err != nil {
		t.Fatalf("jp exited with error: %v (stderr: %s)", err, stderr.String())
	}
	exited = true
}

func TestCLIMaxRecordBytesBoundary(t *testing.T) {
	const n = 10
	out, errOut, code := runJP(t, jsonStringRecord(n)+"\n", "--jsonl", "--max-record-bytes=10", "@")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (exactly N bytes must be allowed)", out, want)
	}
}

func TestCLIMaxRecordBytesOverlongStop(t *testing.T) {
	const n = 10
	input := jsonStringRecord(n) + "\n" + jsonStringRecord(n+1) + "\n"
	out, errOut, code := runJP(t, input, "--jsonl", "--max-record-bytes=10", "@")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (stop must keep already-written output)", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestCLIMaxRecordBytesOverlongSkipRecovery(t *testing.T) {
	const n = 10
	input := jsonStringRecord(n+1) + "\n" + jsonStringRecord(n) + "\n"
	out, errOut, code := runJP(t, input, "--jsonl", "--on-error=skip", "--max-record-bytes=10", "@")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (skip must discard the overlong line and continue)", out, want)
	}
	if !strings.Contains(errOut, "(line 1)") {
		t.Fatalf("stderr = %q, want physical line 1", errOut)
	}
}

func TestCLIJSONLSkipOverlongLineThenNextRecordLarge(t *testing.T) {
	// A genuinely large overlong line must be discarded in bounded memory and
	// skip mode must still process the next normal record, report the overlong
	// line's physical number and exit 2.
	const maxBytes = 4096
	overlong := strings.Repeat("x", 2*1024*1024)
	input := overlong + "\n{\"foo\":\"ok\"}\n"
	out, errOut, code := runJP(t, input, "--jsonl", "--on-error=skip", "--max-record-bytes=4096", "foo")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := "\"ok\"\n"; out != want {
		t.Fatalf("output = %q, want %q (skip must continue with the next normal record)", out, want)
	}
	if !strings.Contains(errOut, "(line 1)") {
		t.Fatalf("stderr = %q, want physical line 1 for the overlong record", errOut)
	}
}

func TestCLIMaxRecordBytesCRLFBoundary(t *testing.T) {
	const n = 10
	out, errOut, code := runJP(t, jsonStringRecord(n)+"\r\n", "--jsonl", "--max-record-bytes=10", "@")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (CRLF must not count toward record length)", out, want)
	}
}

func TestCLIMaxRecordBytesBlankLineOverlong(t *testing.T) {
	const n = 10
	input := jsonStringRecord(n) + "\n" + strings.Repeat(" ", n+1) + "\n"
	out, errOut, code := runJP(t, input, "--jsonl", "--max-record-bytes=10", "@")
	if code != 2 {
		t.Fatalf("code = %d, want 2 (stderr = %q)", code, errOut)
	}
	if want := jsonStringRecord(n) + "\n"; out != want {
		t.Fatalf("output = %q, want %q (overlong blank line must be a record error)", out, want)
	}
	if !strings.Contains(errOut, "(line 2)") {
		t.Fatalf("stderr = %q, want physical line 2", errOut)
	}
}

func TestCLIMaxRecordBytesInvalid(t *testing.T) {
	for _, tc := range []struct {
		value       string
		checkStderr bool
	}{
		{"0", true},
		{"67108865", true},
		{"abc", false},
	} {
		_, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "--max-record-bytes="+tc.value, "foo")
		if code != 1 {
			t.Fatalf("value %q: code = %d, want 1 (stderr = %q)", tc.value, code, errOut)
		}
		if tc.checkStderr && !strings.Contains(errOut, "--max-record-bytes") {
			t.Fatalf("value %q: stderr = %q, want it to mention --max-record-bytes", tc.value, errOut)
		}
	}
}

func TestCLIMaxRecordBytesDefaultValueAccepted(t *testing.T) {
	// The default limit is 1048576, so a normal record passes without the flag.
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "--jsonl", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeExplicitJSONLFlags(t *testing.T) {
	for _, args := range [][]string{
		{"--on-error=stop", "foo"},
		{"--on-error=skip", "foo"},
		{"--max-record-bytes=10", "foo"},
	} {
		_, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", args...)
		if code != 1 {
			t.Fatalf("args %v: code = %d, want 1 (stderr = %q)", args, code, errOut)
		}
		if errOut == "" {
			t.Fatalf("args %v: expected usage error on stderr", args)
		}
	}
}

// Old-mode (non --jsonl) regression tests.

func TestCLIOldModeStdin(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeUnquoted(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "-u", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "bar\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeUnquotedFalse(t *testing.T) {
	// --unquoted=false in old mode must keep the default quoted output.
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "--unquoted=false", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeFile(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.json")
	if err := os.WriteFile(input, []byte("{\"foo\":\"bar\"}"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "", "-f", input, "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeAst(t *testing.T) {
	out, errOut, code := runJP(t, "", "--ast", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if !strings.Contains(out, "ASTField") {
		t.Fatalf("output = %q, want it to contain ASTField", out)
	}
}

func TestCLIOldModeBadExpression(t *testing.T) {
	_, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "bax[expre]ssion")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if errOut == "" {
		t.Fatal("expected error output on stderr")
	}
}

func TestCLIOldModeNoArgs(t *testing.T) {
	_, errOut, code := runJP(t, "")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if !strings.Contains(errOut, "Must provide at least one argument.") {
		t.Fatalf("stderr = %q, want usage error", errOut)
	}
}

func TestCLIHelpShowsJSONL(t *testing.T) {
	out, errOut, code := runJP(t, "", "--help")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if !strings.Contains(out, "--jsonl") {
		t.Fatalf("help output missing --jsonl:\n%s", out)
	}
	if !strings.Contains(out, "--on-error") {
		t.Fatalf("help output missing --on-error:\n%s", out)
	}
	if !strings.Contains(out, "--max-record-bytes") {
		t.Fatalf("help output missing --max-record-bytes:\n%s", out)
	}
	if !strings.Contains(out, "--query-alias") {
		t.Fatalf("help output missing --query-alias:\n%s", out)
	}
	if !strings.Contains(out, "--filename") {
		t.Fatalf("help output missing --filename:\n%s", out)
	}
}

func TestCLIVersion(t *testing.T) {
	_, _, code := runJP(t, "", "--version")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
}
