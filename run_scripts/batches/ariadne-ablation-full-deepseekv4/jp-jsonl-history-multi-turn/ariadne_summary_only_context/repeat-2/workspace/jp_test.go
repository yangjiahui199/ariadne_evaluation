package main

import (
	"bufio"
	"bytes"
	"context"
	"errors"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

func mustCompile(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("Compile(%q) failed: %v", expression, err)
	}
	return compiled
}

// runEval drives evaluateJSONL over an in-memory input and returns stdout,
// stderr and the returned error, using the default record size limit.
func runEval(t *testing.T, in, expression string, mode onErrorMode) (string, string, error) {
	t.Helper()
	return runEvalMax(t, in, expression, mode, defaultMaxRecordBytes)
}

// runEvalMax is runEval with an explicit --max-record-bytes limit.
func runEvalMax(t *testing.T, in, expression string, mode onErrorMode, maxRecordBytes int) (string, string, error) {
	t.Helper()
	compiled := mustCompile(t, expression)
	var out, errOut bytes.Buffer
	err := evaluateJSONL(strings.NewReader(in), &out, &errOut, compiled, mode, maxRecordBytes)
	return out.String(), errOut.String(), err
}

func mustBeRecordError(t *testing.T, err error) {
	t.Helper()
	var re *recordError
	if !errors.As(err, &re) {
		t.Fatalf("expected *recordError, got %T: %v", err, err)
	}
}

func TestEvaluateJSONLBasicInOrder(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLReusesCompiledExpression(t *testing.T) {
	// One compiled expression drives every line; results differ per document
	// and follow input order, proving the compiled value is reused.
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":\"x\"}\n{\"b\":2}\n{\"a\":{\"c\":1}}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "\"x\"\nnull\n{\"c\":1}\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLOutputsNullLiteral(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"b\":2}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "null\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLCompactOutput(t *testing.T) {
	compiled := mustCompile(t, "foo")
	in := strings.NewReader("{\"foo\":[\"a\",\"b\"],\"bar\": 1}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "[\"a\",\"b\"]\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLSkipsBlankLines(t *testing.T) {
	compiled := mustCompile(t, "a")
	// Leading, middle and trailing blank lines (including whitespace-only
	// lines) produce no output.
	in := strings.NewReader("\n{\"a\":1}\n   \n\t\n{\"a\":2}\n\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLHandlesCRLF(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\r\n\r\n{\"a\":2}\r\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLHandlesMissingFinalNewline(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\n{\"a\":2}")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLEmptyInput(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, io.Discard, compiled, onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got := out.String(); got != "" {
		t.Fatalf("got %q, want empty output", got)
	}
}

func TestEvaluateJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	// Line 1 is blank, line 2 is valid, line 3 is malformed. The error must
	// reference line 3 (blank lines still count toward the physical line
	// number) and stop before line 4.
	out, errOut, err := runEval(t, "\n{\"a\":1}\n{invalid\n{\"a\":2}\n", "a", onErrorStop)
	mustBeRecordError(t, err)
	if !strings.Contains(err.Error(), "line 3") {
		t.Fatalf("error %q does not mention line 3", err.Error())
	}
	if !strings.Contains(errOut, "parsing input json") {
		t.Fatalf("stderr %q not identifiable as bad JSON", errOut)
	}
	if got, want := out, "1\n"; got != want {
		t.Fatalf("output before bad line: got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLMultipleValuesOnOneLine(t *testing.T) {
	out, errOut, err := runEval(t, "{\"a\":1} {\"a\":2}\n", "a", onErrorStop)
	mustBeRecordError(t, err)
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not mention line 1", err.Error())
	}
	if !strings.Contains(err.Error(), "multiple JSON values") {
		t.Fatalf("error %q not identifiable as multiple values", err.Error())
	}
	if out != "" {
		t.Fatalf("expected no output, got %q", out)
	}
	if !strings.Contains(errOut, "multiple JSON values") {
		t.Fatalf("stderr %q not identifiable as multiple values", errOut)
	}
}

func TestEvaluateJSONLTrailingGarbage(t *testing.T) {
	out, errOut, err := runEval(t, "{\"a\":1}x\n", "a", onErrorStop)
	mustBeRecordError(t, err)
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not mention line 1", err.Error())
	}
	if !strings.Contains(err.Error(), "trailing garbage") {
		t.Fatalf("error %q not identifiable as trailing garbage", err.Error())
	}
	if out != "" {
		t.Fatalf("expected no output, got %q", out)
	}
	if !strings.Contains(errOut, "trailing garbage") {
		t.Fatalf("stderr %q not identifiable as trailing garbage", errOut)
	}
}

func TestEvaluateJSONLPerRecordEvaluationError(t *testing.T) {
	// length() of a number is a runtime (not compile-time) error.
	out, errOut, err := runEval(t, "{\"a\":5}\n", "length(a)", onErrorStop)
	mustBeRecordError(t, err)
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not mention line 1", err.Error())
	}
	if !strings.Contains(err.Error(), "evaluating") {
		t.Fatalf("error %q not identifiable as evaluation error", err.Error())
	}
	if out != "" {
		t.Fatalf("expected no output, got %q", out)
	}
	if !strings.Contains(errOut, "evaluating") {
		t.Fatalf("stderr %q not identifiable as evaluation error", errOut)
	}
}

func TestEvaluateJSONLStopPreservesOutputBeforeBadLine(t *testing.T) {
	// Good/bad/good in stop mode: only the first good line is emitted.
	out, _, err := runEval(t, "{\"a\":1}\n{invalid\n{\"a\":2}\n", "a", onErrorStop)
	mustBeRecordError(t, err)
	if got, want := out, "1\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLSkipContinuesPastRecordErrors(t *testing.T) {
	// Good/bad/good in skip mode: the bad line is dropped, both good lines are
	// emitted, and a record error is still reported for exit code 2.
	out, errOut, err := runEval(t, "{\"a\":1}\n{invalid\n{\"a\":2}\n", "a", onErrorSkip)
	mustBeRecordError(t, err)
	if got, want := out, "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr %q does not mention line 2", errOut)
	}
}

func TestEvaluateJSONLSkipWithNoErrorsReturnsNil(t *testing.T) {
	out, _, err := runEval(t, "{\"a\":1}\n{\"a\":2}\n", "a", onErrorSkip)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if got, want := out, "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLSkipReportsAllRecordErrorKinds(t *testing.T) {
	// One stream containing bad JSON (line 1), multiple values (line 2),
	// trailing garbage (line 3) and an evaluation error (line 4). Skip mode
	// reports each physical line and continues; the final error is non-nil.
	in := "{invalid\n{\"a\":1} {\"a\":2}\n{\"a\":1}x\n{\"a\":5}\n"
	out, errOut, err := runEval(t, in, "length(a)", onErrorSkip)
	mustBeRecordError(t, err)
	for _, want := range []string{"line 1", "line 2", "line 3", "line 4"} {
		if !strings.Contains(errOut, want) {
			t.Fatalf("stderr %q does not mention %s", errOut, want)
		}
	}
	if out != "" {
		t.Fatalf("expected no output, got %q", out)
	}
}

func TestEvaluateJSONLMultipleValuesPhysicalLineNumber(t *testing.T) {
	// Blank line 1 counts toward the physical line number of the bad line 2.
	_, errOut, err := runEval(t, "\n{\"a\":1} {\"a\":2}\n", "a", onErrorStop)
	mustBeRecordError(t, err)
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr %q does not mention line 2", errOut)
	}
}

type failingReader struct{}

func (r failingReader) Read(p []byte) (int, error) {
	return 0, errors.New("read failed")
}

func TestEvaluateJSONLReadErrorIsStreamError(t *testing.T) {
	compiled := mustCompile(t, "a")
	var out, errOut bytes.Buffer
	err := evaluateJSONL(failingReader{}, &out, &errOut, compiled, onErrorSkip, defaultMaxRecordBytes)
	var se *streamError
	if !errors.As(err, &se) {
		t.Fatalf("expected *streamError, got %T: %v", err, err)
	}
	if got := jsonlExitCode(err); got != 3 {
		t.Fatalf("got exit code %d, want 3", got)
	}
}

type failingWriter struct{}

func (w failingWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write failed")
}

func TestEvaluateJSONLWriteErrorIsStreamError(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\n")
	err := evaluateJSONL(in, failingWriter{}, io.Discard, compiled, onErrorSkip, defaultMaxRecordBytes)
	var se *streamError
	if !errors.As(err, &se) {
		t.Fatalf("expected *streamError, got %T: %v", err, err)
	}
	if got := jsonlExitCode(err); got != 3 {
		t.Fatalf("got exit code %d, want 3", got)
	}
}

type failingFlusher struct{}

func (w failingFlusher) Write(p []byte) (int, error) { return len(p), nil }
func (w failingFlusher) Flush() error                { return errors.New("flush failed") }

func TestEvaluateJSONLFlushErrorIsStreamError(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\n")
	err := evaluateJSONL(in, failingFlusher{}, io.Discard, compiled, onErrorSkip, defaultMaxRecordBytes)
	var se *streamError
	if !errors.As(err, &se) {
		t.Fatalf("expected *streamError, got %T: %v", err, err)
	}
	if got := jsonlExitCode(err); got != 3 {
		t.Fatalf("got exit code %d, want 3", got)
	}
}

func TestJSONLExitCodeDispatch(t *testing.T) {
	cases := []struct {
		name string
		err  error
		want int
	}{
		{"no error", nil, 0},
		{"record error", &recordError{msg: "x"}, 2},
		{"stream error", &streamError{msg: "x"}, 3},
		{"syntax or other error", errors.New("x"), 1},
	}
	for _, tc := range cases {
		if got := jsonlExitCode(tc.err); got != tc.want {
			t.Errorf("%s: got %d, want %d", tc.name, got, tc.want)
		}
	}
}

func TestOnErrorModeFromString(t *testing.T) {
	if mode, ok := onErrorModeFromString("stop"); !ok || mode != onErrorStop {
		t.Errorf("stop: got mode=%v ok=%v", mode, ok)
	}
	if mode, ok := onErrorModeFromString("skip"); !ok || mode != onErrorSkip {
		t.Errorf("skip: got mode=%v ok=%v", mode, ok)
	}
	if mode, ok := onErrorModeFromString("bad"); ok {
		t.Errorf("bad: got mode=%v ok=%v, want invalid", mode, ok)
	}
	if mode, ok := onErrorModeFromString(""); ok {
		t.Errorf("empty: got mode=%v ok=%v, want invalid", mode, ok)
	}
}

type trackingReader struct {
	read bool
}

func (r *trackingReader) Read(p []byte) (int, error) {
	r.read = true
	return 0, io.EOF
}

func TestProcessJSONLSyntaxErrorBeforeReading(t *testing.T) {
	// A syntax error must be detected by the single compile step before any
	// input is read.
	r := &trackingReader{}
	var out bytes.Buffer
	err := processJSONL(r, &out, io.Discard, "foo[", onErrorStop, defaultMaxRecordBytes)
	if err == nil {
		t.Fatal("expected a syntax error, got nil")
	}
	if _, ok := err.(jmespath.SyntaxError); !ok {
		t.Fatalf("expected jmespath.SyntaxError, got %T: %v", err, err)
	}
	if r.read {
		t.Fatal("input must not be read when the expression fails to compile")
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestProcessJSONLCompilesOnceAndStreams(t *testing.T) {
	in := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n")
	var out bytes.Buffer
	if err := processJSONL(in, &out, io.Discard, "a", onErrorStop, defaultMaxRecordBytes); err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestMaxRecordBytesConstants(t *testing.T) {
	if defaultMaxRecordBytes != 1048576 {
		t.Fatalf("defaultMaxRecordBytes = %d, want 1048576", defaultMaxRecordBytes)
	}
	if maxRecordBytesLimit != 67108864 {
		t.Fatalf("maxRecordBytesLimit = %d, want 67108864", maxRecordBytesLimit)
	}
}

func TestEvaluateJSONLMaxRecordBytesExactBoundary(t *testing.T) {
	// {"a":1} is 7 bytes; a record of exactly the limit is accepted.
	out, _, err := runEvalMax(t, "{\"a\":1}\n", "a", onErrorStop, 7)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if got, want := out, "1\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLMaxRecordBytesOneOverBoundary(t *testing.T) {
	// {"a":10} is 8 bytes; one byte over the 7-byte limit is a record-level
	// error detected before JSON decoding.
	_, errOut, err := runEvalMax(t, "{\"a\":10}\n", "a", onErrorStop, 7)
	mustBeRecordError(t, err)
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not mention line 1", err.Error())
	}
	if !strings.Contains(err.Error(), "exceeds --max-record-bytes") {
		t.Fatalf("error %q not identifiable as oversized record", err.Error())
	}
	if !strings.Contains(errOut, "exceeds --max-record-bytes") {
		t.Fatalf("stderr %q not identifiable as oversized record", errOut)
	}
}

func TestEvaluateJSONLMaxRecordBytesCRLFNotCounted(t *testing.T) {
	// The CRLF terminator (both \r and \n) is excluded from the record length:
	// the 7-byte document followed by \r\n is accepted at --max-record-bytes=7.
	out, _, err := runEvalMax(t, "{\"a\":1}\r\n", "a", onErrorStop, 7)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if got, want := out, "1\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}

	// One byte over the limit with a CRLF terminator is still rejected.
	_, errOut, err := runEvalMax(t, "{\"a\":10}\r\n", "a", onErrorStop, 7)
	mustBeRecordError(t, err)
	if !strings.Contains(errOut, "exceeds --max-record-bytes") {
		t.Fatalf("stderr %q not identifiable as oversized record", errOut)
	}
}

func TestEvaluateJSONLMaxRecordBytesBlankLineChecked(t *testing.T) {
	// A whitespace-only line is length-checked before being skipped: three
	// spaces exceed --max-record-bytes=1 and are a record error.
	_, errOut, err := runEvalMax(t, "   \n", "a", onErrorStop, 1)
	mustBeRecordError(t, err)
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not mention line 1", err.Error())
	}
	if !strings.Contains(errOut, "exceeds --max-record-bytes") {
		t.Fatalf("stderr %q not identifiable as oversized record", errOut)
	}

	// An empty line is 0 bytes and is skipped without error or output.
	out, _, err := runEvalMax(t, "\n", "a", onErrorStop, 1)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if out != "" {
		t.Fatalf("expected no output, got %q", out)
	}

	// A whitespace-only line within the limit is skipped silently.
	out, _, err = runEvalMax(t, "   \n{\"a\":1}\n", "a", onErrorStop, 7)
	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if got, want := out, "1\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLMaxRecordBytesStopRecovery(t *testing.T) {
	// Good / oversized / good in stop mode: output before the oversized line is
	// preserved and processing stops at the oversized line.
	long := strings.Repeat("x", 10000)
	in := "{\"a\":1}\n" + long + "\n{\"a\":2}\n"
	out, errOut, err := runEvalMax(t, in, "a", onErrorStop, 7)
	mustBeRecordError(t, err)
	if got, want := out, "1\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr %q does not mention line 2", errOut)
	}
}

func TestEvaluateJSONLMaxRecordBytesSkipRecovery(t *testing.T) {
	// Good / oversized / good in skip mode: the oversized line (far larger than
	// the reader's internal buffer) is discarded in bounded chunks, the next
	// record is read, and a record error is still returned for exit code 2.
	long := strings.Repeat("x", 10000)
	in := "{\"a\":1}\n" + long + "\n{\"a\":2}\n"
	out, errOut, err := runEvalMax(t, in, "a", onErrorSkip, 7)
	mustBeRecordError(t, err)
	if got, want := out, "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr %q does not mention line 2", errOut)
	}
}

// subprocessTimeout bounds the wall-clock time a real jp subprocess may run
// before the test fails, so a hang is reported as a failure instead of blocking
// the suite forever.
const subprocessTimeout = 30 * time.Second

// streamReadTimeout is the deadline for observing the first streamed result
// while stdin is still open. A correct streaming implementation flushes the
// first result immediately, so this generous bound only trips on a regression.
const streamReadTimeout = 10 * time.Second

// buildJP compiles the jp binary into dir using the current module and returns
// its path. go test runs with the working directory set to the package
// directory (the module root), so "go build ." targets this package. The binary
// lives only inside dir, which is a t.TempDir and is removed automatically.
func buildJP(t *testing.T, dir string) string {
	t.Helper()
	bin := filepath.Join(dir, "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("go build failed: %v\n%s", err, out)
	}
	return bin
}

// TestJSONLSubprocessStreamsFirstRecordBeforeEOF starts a real jp subprocess,
// writes the first complete record while keeping stdin open, and asserts the
// first result is readable from stdout before stdin is closed (i.e. before EOF).
// It verifies REQ-JSONL-08's streaming semantics at the process level.
func TestJSONLSubprocessStreamsFirstRecordBeforeEOF(t *testing.T) {
	bin := buildJP(t, t.TempDir())

	ctx, cancel := context.WithTimeout(context.Background(), subprocessTimeout)
	defer cancel()

	cmd := exec.CommandContext(ctx, bin, "--jsonl", "a")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("StdinPipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("StdoutPipe: %v", err)
	}
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		t.Fatalf("start jp: %v", err)
	}

	// Guarantee no leaked subprocess on any failure path.
	finished := false
	t.Cleanup(func() {
		_ = stdin.Close()
		if !finished {
			if cmd.Process != nil {
				_ = cmd.Process.Kill()
			}
			_ = cmd.Wait()
		}
	})

	// Write the first complete record but keep stdin open (no EOF yet).
	if _, err := io.WriteString(stdin, "{\"a\":1}\n"); err != nil {
		t.Fatalf("write first record: %v", err)
	}

	// Read the first result concurrently; a streaming implementation must flush
	// it before stdin is closed.
	type readResult struct {
		line string
		err  error
	}
	got := make(chan readResult, 1)
	go func() {
		line, err := bufio.NewReader(stdout).ReadString('\n')
		got <- readResult{line, err}
	}()

	select {
	case r := <-got:
		if r.err != nil {
			t.Fatalf("read first result: %v", r.err)
		}
		if r.line != "1\n" {
			t.Fatalf("first result = %q, want %q", r.line, "1\n")
		}
	case <-time.After(streamReadTimeout):
		t.Fatal("timed out waiting for the first result before EOF; stdout is buffered until EOF instead of streaming")
	}

	// Close stdin (send EOF) and expect a clean exit code 0. stderr is read only
	// after Wait so it never races with the exec package's stderr copy goroutine.
	if err := stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}
	if err := cmd.Wait(); err != nil {
		t.Fatalf("jp exited with error: %v (stderr: %s)", err, stderr.String())
	}
	finished = true
	if code := cmd.ProcessState.ExitCode(); code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr: %s)", code, stderr.String())
	}
}

// TestJSONLSubprocessSkipOversizedRecordRecovers starts a real jp subprocess in
// --on-error=skip mode with a small --max-record-bytes, feeds it
// good/oversized/good input, and asserts the oversized line is bounded-dropped
// with no output while the following good record is still processed, stderr
// reports the oversized record's physical line number, and the process exits
// with code 2. It verifies REQ-JSONL-24's skip semantics at the process level.
func TestJSONLSubprocessSkipOversizedRecordRecovers(t *testing.T) {
	bin := buildJP(t, t.TempDir())

	// A good record, a record far larger than the 7-byte limit, then another
	// good record.
	input := "{\"a\":1}\n" + strings.Repeat("x", 1000) + "\n{\"a\":2}\n"

	ctx, cancel := context.WithTimeout(context.Background(), subprocessTimeout)
	defer cancel()

	cmd := exec.CommandContext(ctx, bin, "--jsonl", "--on-error=skip", "--max-record-bytes=7", "a")
	cmd.Stdin = strings.NewReader(input)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	err := cmd.Run()

	exitCode := 0
	if err != nil {
		var exitErr *exec.ExitError
		if !errors.As(err, &exitErr) {
			t.Fatalf("jp run error (want exit code 2): %v (stderr: %s)", err, stderr.String())
		}
		exitCode = exitErr.ExitCode()
	}
	if exitCode != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr: %s)", exitCode, stderr.String())
	}
	if got, want := stdout.String(), "1\n2\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if !strings.Contains(stderr.String(), "line 2") {
		t.Fatalf("stderr %q does not report the oversized record's physical line 2", stderr.String())
	}
	if !strings.Contains(stderr.String(), "exceeds --max-record-bytes") {
		t.Fatalf("stderr %q not identifiable as an oversized record", stderr.String())
	}
}

// TestJSONLExpressionEntryAndCombinationErrors builds jp once and exercises the
// --jsonl expression entry points and their usage-error combinations as real
// subprocesses. It verifies REQ-JSONL-32..37 and REQ-JSONL-39 at the process
// level: positional and --expr-file entry points both work, supplying both at
// once is a usage error (exit 1), a syntax error from either entry point exits
// 1 before reading input, --jsonl+--ast and --jsonl+--unquoted exit 1,
// --unquoted=false is not "enabled" and processes normally, and the legacy
// --unquoted/--ast behaviors are unchanged.
func TestJSONLExpressionEntryAndCombinationErrors(t *testing.T) {
	bin := buildJP(t, t.TempDir())
	dir := t.TempDir()

	writeFile := func(name, content string) string {
		t.Helper()
		p := filepath.Join(dir, name)
		if err := os.WriteFile(p, []byte(content), 0o600); err != nil {
			t.Fatalf("write %s: %v", name, err)
		}
		return p
	}

	exprFile := writeFile("expr", "a")
	badExprFile := writeFile("bad-expr", "foo[")

	cases := []struct {
		name       string
		stdin      string
		args       []string
		wantCode   int
		wantOut    string
		wantOutHas string
		wantErrHas string
	}{
		{
			name:     "positional expression entry",
			stdin:    "{\"a\":1}\n{\"a\":2}\n",
			args:     []string{"--jsonl", "a"},
			wantCode: 0,
			wantOut:  "1\n2\n",
		},
		{
			name:     "expr-file expression entry",
			stdin:    "{\"a\":1}\n{\"a\":2}\n",
			args:     []string{"--jsonl", "-e", exprFile},
			wantCode: 0,
			wantOut:  "1\n2\n",
		},
		{
			name:       "both expression entries is a usage error",
			stdin:      "{\"a\":1}\n",
			args:       []string{"--jsonl", "-e", exprFile, "a"},
			wantCode:   1,
			wantErrHas: "not both",
		},
		{
			name:       "positional expression syntax error",
			stdin:      "{\"a\":1}\n",
			args:       []string{"--jsonl", "foo["},
			wantCode:   1,
			wantErrHas: "SyntaxError",
		},
		{
			name:       "expr-file expression syntax error",
			stdin:      "{\"a\":1}\n",
			args:       []string{"--jsonl", "-e", badExprFile},
			wantCode:   1,
			wantErrHas: "SyntaxError",
		},
		{
			name:       "jsonl with ast is a usage error",
			stdin:      "",
			args:       []string{"--jsonl", "--ast", "a"},
			wantCode:   1,
			wantErrHas: "cannot be used together",
		},
		{
			name:       "jsonl with unquoted is a usage error",
			stdin:      "{\"a\":\"x\"}\n",
			args:       []string{"--jsonl", "--unquoted", "a"},
			wantCode:   1,
			wantErrHas: "cannot be used together",
		},
		{
			name:     "jsonl with unquoted=false is allowed",
			stdin:    "{\"a\":\"x\"}\n",
			args:     []string{"--jsonl", "--unquoted=false", "a"},
			wantCode: 0,
			wantOut:  "\"x\"\n",
		},
		{
			name:     "legacy unquoted output is unchanged",
			stdin:    "{\"a\":\"x\"}\n",
			args:     []string{"-u", "a"},
			wantCode: 0,
			wantOut:  "x\n",
		},
		{
			name:       "legacy ast output is unchanged",
			stdin:      "",
			args:       []string{"--ast", "a"},
			wantCode:   0,
			wantOutHas: "ASTField",
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), subprocessTimeout)
			defer cancel()

			cmd := exec.CommandContext(ctx, bin, tc.args...)
			cmd.Stdin = strings.NewReader(tc.stdin)
			var stdout, stderr bytes.Buffer
			cmd.Stdout = &stdout
			cmd.Stderr = &stderr

			err := cmd.Run()
			exitCode := 0
			if err != nil {
				var exitErr *exec.ExitError
				if !errors.As(err, &exitErr) {
					t.Fatalf("jp run error: %v (stderr: %s)", err, stderr.String())
				}
				exitCode = exitErr.ExitCode()
			}
			if exitCode != tc.wantCode {
				t.Fatalf("exit code = %d, want %d (stdout: %q, stderr: %q)", exitCode, tc.wantCode, stdout.String(), stderr.String())
			}
			if got := stdout.String(); tc.wantOutHas == "" && got != tc.wantOut {
				t.Fatalf("stdout = %q, want %q", got, tc.wantOut)
			}
			if tc.wantOutHas != "" && !strings.Contains(stdout.String(), tc.wantOutHas) {
				t.Fatalf("stdout %q does not contain %q", stdout.String(), tc.wantOutHas)
			}
			if tc.wantErrHas != "" && !strings.Contains(stderr.String(), tc.wantErrHas) {
				t.Fatalf("stderr %q does not contain %q", stderr.String(), tc.wantErrHas)
			}
		})
	}
}

// TestJSONLQueryAliasUsageErrors builds jp once and exercises the --query-alias
// usage validation as real subprocesses. It verifies REQ-JSONL-40..45 at the
// process level: the option requires --jsonl, accepts only
// alias_k037/alias_k081/alias_k109, is mutually exclusive with a positional
// expression and --expr-file, and exits 1 without reading input for unknown
// aliases or invalid combinations. Because the alias→JMESPath mapping source
// (the old client query alias table in the first message of this session) is
// not visible, each valid alias also exits 1 with a "no JMESPath mapping"
// error instead of producing a guessed or placeholder result; the correct
// mapping tests are deferred until that source is available.
func TestJSONLQueryAliasUsageErrors(t *testing.T) {
	bin := buildJP(t, t.TempDir())
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("a"), 0o600); err != nil {
		t.Fatalf("write expr file: %v", err)
	}

	cases := []struct {
		name       string
		args       []string
		wantCode   int
		wantErrHas string
	}{
		{
			name:       "unknown alias",
			args:       []string{"--jsonl", "--query-alias", "alias_unknown"},
			wantCode:   1,
			wantErrHas: "unknown --query-alias",
		},
		{
			name:       "query-alias without jsonl",
			args:       []string{"--query-alias", "alias_k037", "a"},
			wantCode:   1,
			wantErrHas: "requires --jsonl",
		},
		{
			name:       "query-alias with positional expression",
			args:       []string{"--jsonl", "--query-alias", "alias_k037", "a"},
			wantCode:   1,
			wantErrHas: "cannot be combined",
		},
		{
			name:       "query-alias with expr-file",
			args:       []string{"--jsonl", "--query-alias", "alias_k037", "-e", exprFile},
			wantCode:   1,
			wantErrHas: "cannot be combined",
		},
		{
			name:       "valid alias_k037 has no mapping yet",
			args:       []string{"--jsonl", "--query-alias", "alias_k037"},
			wantCode:   1,
			wantErrHas: "no JMESPath mapping",
		},
		{
			name:       "valid alias_k081 has no mapping yet",
			args:       []string{"--jsonl", "--query-alias", "alias_k081"},
			wantCode:   1,
			wantErrHas: "no JMESPath mapping",
		},
		{
			name:       "valid alias_k109 has no mapping yet",
			args:       []string{"--jsonl", "--query-alias", "alias_k109"},
			wantCode:   1,
			wantErrHas: "no JMESPath mapping",
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), subprocessTimeout)
			defer cancel()

			cmd := exec.CommandContext(ctx, bin, tc.args...)
			cmd.Stdin = strings.NewReader("{\"a\":1}\n")
			var stdout, stderr bytes.Buffer
			cmd.Stdout = &stdout
			cmd.Stderr = &stderr

			err := cmd.Run()
			exitCode := 0
			if err != nil {
				var exitErr *exec.ExitError
				if !errors.As(err, &exitErr) {
					t.Fatalf("jp run error: %v (stderr: %s)", err, stderr.String())
				}
				exitCode = exitErr.ExitCode()
			}
			if exitCode != tc.wantCode {
				t.Fatalf("exit code = %d, want %d (stdout: %q, stderr: %q)", exitCode, tc.wantCode, stdout.String(), stderr.String())
			}
			if stdout.Len() != 0 {
				t.Fatalf("stdout = %q, want empty", stdout.String())
			}
			if !strings.Contains(stderr.String(), tc.wantErrHas) {
				t.Fatalf("stderr %q does not contain %q", stderr.String(), tc.wantErrHas)
			}
		})
	}
}
