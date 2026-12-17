package main

import (
	"bytes"
	"errors"
	"io"
	"strings"
	"testing"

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
