package main

import (
	"bufio"
	"bytes"
	"errors"
	"io"
	"io/ioutil"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/urfave/cli"
)

func newTestApp() *cli.App {
	app := cli.NewApp()
	app.Name = "jp"
	app.Flags = jpFlags()
	return app
}

// captureContext parses args exactly as the real CLI would and returns the
// action context, without executing runMain.
func captureContext(t *testing.T, args ...string) *cli.Context {
	t.Helper()
	var captured *cli.Context
	app := newTestApp()
	app.Action = func(c *cli.Context) error {
		captured = c
		return nil
	}
	if err := app.Run(append([]string{"jp"}, args...)); err != nil {
		t.Fatalf("app.Run returned error: %v", err)
	}
	if captured == nil {
		t.Fatalf("action was not invoked")
	}
	return captured
}

func runMainWithArgs(t *testing.T, args ...string) int {
	t.Helper()
	return runMain(captureContext(t, args...))
}

func writeTemp(t *testing.T, name, content string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), name)
	if err := ioutil.WriteFile(path, []byte(content), 0o600); err != nil {
		t.Fatalf("writing temp file: %v", err)
	}
	return path
}

type errReader struct{ err error }

func (r errReader) Read([]byte) (int, error) { return 0, r.err }

type errWriter struct{ err error }

func (w errWriter) Write([]byte) (int, error) { return 0, w.err }

func jsonlConfigFor(out, errOut io.Writer, expr, input string) jsonlConfig {
	return jsonlConfig{
		expression:     expr,
		input:          strings.NewReader(input),
		onError:        "stop",
		maxRecordBytes: defaultMaxRecordBytes,
		out:            out,
		errOut:         errOut,
	}
}

func legacyConfigFor(out, errOut io.Writer, expr, input string) legacyConfig {
	return legacyConfig{
		expression: expr,
		input:      strings.NewReader(input),
		out:        out,
		errOut:     errOut,
	}
}

// --- legacy mode ---

func TestRunLegacyBasic(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runLegacy(legacyConfigFor(&out, &errOut, "foo", `{"foo": "bar"}`))
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\"bar\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunLegacyPretty(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runLegacy(legacyConfigFor(&out, &errOut, "foo", `{"foo": {"a": 1}}`))
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "{\n  \"a\": 1\n}\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunLegacyCompact(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := legacyConfigFor(&out, &errOut, "foo", `{"foo": {"a": 1}}`)
	cfg.compact = true
	if code := runLegacy(cfg); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "{\"a\":1}\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunLegacyUnquoted(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := legacyConfigFor(&out, &errOut, "foo", `{"foo": "bar"}`)
	cfg.unquoted = true
	if code := runLegacy(cfg); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "bar\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunLegacyUnquotedNonString(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := legacyConfigFor(&out, &errOut, "foo", `{"foo": ["a", "b"]}`)
	cfg.unquoted = true
	if code := runLegacy(cfg); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "[\n  \"a\",\n  \"b\"\n]\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunLegacyMissingKeyNull(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runLegacy(legacyConfigFor(&out, &errOut, "missing", `{}`)); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "null\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunLegacyParseError(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runLegacy(legacyConfigFor(&out, &errOut, "foo", `{bad`)); code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "Error parsing input json") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunLegacySyntaxError(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runLegacy(legacyConfigFor(&out, &errOut, "bax[expre]ssion", `{}`)); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(errOut.String(), "SyntaxError") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunLegacyEvaluationError(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runLegacy(legacyConfigFor(&out, &errOut, "sort(foo)", `{"foo": "x"}`)); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(errOut.String(), "Error evaluating JMESPath expression") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

// --- jsonl mode ---

func TestRunJSONLBasic(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL(jsonlConfigFor(&out, &errOut, "name",
		"{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n"))
	if code != 0 {
		t.Fatalf("code = %d, want 0 (stderr %q)", code, errOut.String())
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunJSONLNull(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runJSONL(jsonlConfigFor(&out, &errOut, "missing", "{}\n")); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "null\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunJSONLSkipBadLines(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := jsonlConfigFor(&out, &errOut, "name", "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n")
	cfg.onError = "skip"
	if code := runJSONL(cfg); code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "Line 2:") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLStopBadLine(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL(jsonlConfigFor(&out, &errOut, "name", "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n"))
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "\"Ada\"\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "Line 2:") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLTrailingGarbage(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runJSONL(jsonlConfigFor(&out, &errOut, "@", "{}{}\n")); code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "Line 1:") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLBlankLineSkipped(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := jsonlConfigFor(&out, &errOut, "name", "\n  \n{\"name\":\"Ada\"}\n")
	cfg.onError = "skip"
	if code := runJSONL(cfg); code != 0 {
		t.Fatalf("code = %d, want 0 (stderr %q)", code, errOut.String())
	}
	if out.String() != "\"Ada\"\n" {
		t.Fatalf("output = %q", out.String())
	}
	if errOut.Len() != 0 {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLCRLF(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runJSONL(jsonlConfigFor(&out, &errOut, "@", "12\r\n345\r\n6")); code != 0 {
		t.Fatalf("code = %d, want 0 (stderr %q)", code, errOut.String())
	}
	if out.String() != "12\n345\n6\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunJSONLNoTrailingNewline(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runJSONL(jsonlConfigFor(&out, &errOut, "name", "{\"name\":\"Ada\"}")); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\"Ada\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunJSONLOverLongSkipRecovery(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := jsonlConfigFor(&out, &errOut, "@", "12\r\n345\r\n6")
	cfg.onError = "skip"
	cfg.maxRecordBytes = 2
	if code := runJSONL(cfg); code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "12\n6\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "Line 2:") || !strings.Contains(errOut.String(), "byte limit") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLOverLongStop(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := jsonlConfigFor(&out, &errOut, "@", "12\r\n345\r\n6")
	cfg.maxRecordBytes = 2
	if code := runJSONL(cfg); code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "12\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunJSONLOverLongBlankLine(t *testing.T) {
	// Length is checked before the whitespace-only test: a 4-byte blank line
	// exceeds a 3-byte limit and must be reported, not skipped.
	var out, errOut bytes.Buffer
	cfg := jsonlConfigFor(&out, &errOut, "@", "1\n    \n2\n")
	cfg.onError = "skip"
	cfg.maxRecordBytes = 3
	if code := runJSONL(cfg); code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "Line 2:") || !strings.Contains(errOut.String(), "byte limit") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLEvaluationError(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := jsonlConfigFor(&out, &errOut, "sort(foo)", "{\"foo\":\"x\"}\n{\"foo\":\"y\"}\n")
	cfg.onError = "skip"
	if code := runJSONL(cfg); code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "evaluation error") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLCompileError(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runJSONL(jsonlConfigFor(&out, &errOut, "bax[expre]ssion", "{}\n")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(errOut.String(), "SyntaxError") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLEmptyInput(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runJSONL(jsonlConfigFor(&out, &errOut, "foo", "")); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.Len() != 0 || errOut.Len() != 0 {
		t.Fatalf("output = %q, stderr = %q", out.String(), errOut.String())
	}
}

func TestRunJSONLStreamReadError(t *testing.T) {
	var out, errOut bytes.Buffer
	cfg := jsonlConfigFor(&out, &errOut, "foo", "")
	cfg.input = errReader{err: errors.New("boom")}
	if code := runJSONL(cfg); code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "Error reading input") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestRunJSONLOutputWriteError(t *testing.T) {
	var errOut bytes.Buffer
	cfg := jsonlConfigFor(nil, &errOut, "foo", "{\"foo\":1}\n")
	cfg.out = errWriter{err: errors.New("boom")}
	if code := runJSONL(cfg); code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "Error writing output") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

// signalingWriter is a concurrency-safe buffer that signals a channel on every
// write, letting the test observe output before the input stream reaches EOF.
type signalingWriter struct {
	mu  sync.Mutex
	buf bytes.Buffer
	ch  chan struct{}
}

func (w *signalingWriter) Write(p []byte) (int, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	n, _ := w.buf.Write(p)
	select {
	case w.ch <- struct{}{}:
	default:
	}
	return n, nil
}

func (w *signalingWriter) String() string {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.buf.String()
}

func TestRunJSONLStreamsBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	out := &signalingWriter{ch: make(chan struct{}, 4)}
	var errOut bytes.Buffer
	cfg := jsonlConfig{
		expression:     "name",
		input:          pr,
		onError:        "stop",
		maxRecordBytes: defaultMaxRecordBytes,
		out:            out,
		errOut:         &errOut,
	}

	done := make(chan int, 1)
	go func() { done <- runJSONL(cfg) }()

	// Write the first complete record while keeping stdin open.
	if _, err := pw.Write([]byte("{\"name\":\"Ada\"}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	select {
	case <-out.ch:
		// First result is available before EOF.
	case <-time.After(5 * time.Second):
		t.Fatalf("no output produced before EOF")
	}
	if got := out.String(); got != "\"Ada\"\n" {
		t.Fatalf("first output = %q", got)
	}

	// The stream is still open; deliver a second record and then close it.
	if _, err := pw.Write([]byte("{\"name\":\"Lin\"}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	select {
	case <-out.ch:
	case <-time.After(5 * time.Second):
		t.Fatalf("no output for second record")
	}
	if err := pw.Close(); err != nil {
		t.Fatalf("close: %v", err)
	}

	if code := <-done; code != 0 {
		t.Fatalf("code = %d, want 0 (stderr %q)", code, errOut.String())
	}
	if got := out.String(); got != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("full output = %q", got)
	}
}

// --- record reader ---

func TestReadJSONLRecordLF(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("abc\n"))
	rec, over, err := readJSONLRecord(br, 16)
	if err != nil || over || string(rec) != "abc" {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordCRLF(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("abc\r\n"))
	rec, over, err := readJSONLRecord(br, 16)
	if err != nil || over || string(rec) != "abc" {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordNoTrailingNewline(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("abc"))
	rec, over, err := readJSONLRecord(br, 16)
	if err != nil || over || string(rec) != "abc" {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordEOF(t *testing.T) {
	br := bufio.NewReader(strings.NewReader(""))
	rec, over, err := readJSONLRecord(br, 16)
	if err != io.EOF || over || rec != nil {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordExactlyN(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("12\n"))
	rec, over, err := readJSONLRecord(br, 2)
	if err != nil || over || string(rec) != "12" {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordExactlyNCRLF(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("12\r\n"))
	rec, over, err := readJSONLRecord(br, 2)
	if err != nil || over || string(rec) != "12" {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordNPlus1(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("123\n"))
	rec, over, err := readJSONLRecord(br, 2)
	if err != nil || !over || string(rec) != "123" {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordNPlus1CRLF(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("123\r\n"))
	rec, over, err := readJSONLRecord(br, 2)
	if err != nil || !over || string(rec) != "123" {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

func TestReadJSONLRecordFarOverLong(t *testing.T) {
	br := bufio.NewReader(strings.NewReader("abcdefghij\n"))
	rec, over, err := readJSONLRecord(br, 2)
	if err != nil || !over {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
	// Bounded memory: the returned record never exceeds maxBytes+1 bytes.
	if len(rec) > 3 {
		t.Fatalf("record length = %d, want <= 3", len(rec))
	}
}

func TestReadJSONLRecordStreamError(t *testing.T) {
	br := bufio.NewReader(errReader{err: errors.New("boom")})
	rec, over, err := readJSONLRecord(br, 16)
	if err == nil || err == io.EOF || over || rec != nil {
		t.Fatalf("rec=%q over=%v err=%v", rec, over, err)
	}
}

// --- options validation, expression loading and AST ---

func TestValidateOptionsOnErrorWithoutJSONL(t *testing.T) {
	if code := validateOptions(captureContext(t, "--on-error=skip", "foo")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestValidateOptionsMaxRecordBytesWithoutJSONL(t *testing.T) {
	if code := validateOptions(captureContext(t, "--max-record-bytes=5", "foo")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestValidateOptionsJSONLAstConflict(t *testing.T) {
	if code := validateOptions(captureContext(t, "--jsonl", "--ast", "foo")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestValidateOptionsJSONLUnquotedConflict(t *testing.T) {
	if code := validateOptions(captureContext(t, "--jsonl", "-u", "foo")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestValidateOptionsInvalidOnError(t *testing.T) {
	if code := validateOptions(captureContext(t, "--jsonl", "--on-error=bogus", "foo")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestValidateOptionsMaxRecordBytesTooSmall(t *testing.T) {
	if code := validateOptions(captureContext(t, "--jsonl", "--max-record-bytes=0", "foo")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestValidateOptionsMaxRecordBytesTooLarge(t *testing.T) {
	if code := validateOptions(captureContext(t, "--jsonl", "--max-record-bytes=67108865", "foo")); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestValidateOptionsJSONLOK(t *testing.T) {
	if code := validateOptions(captureContext(t, "--jsonl", "--on-error=skip", "--max-record-bytes=5", "foo")); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
}

func TestValidateOptionsLegacyOK(t *testing.T) {
	if code := validateOptions(captureContext(t, "foo")); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
}

func TestReadExpressionFromArg(t *testing.T) {
	expr, code := readExpression(captureContext(t, "foo.bar"))
	if code != 0 || expr != "foo.bar" {
		t.Fatalf("expr=%q code=%d", expr, code)
	}
}

func TestReadExpressionFromFile(t *testing.T) {
	path := writeTemp(t, "expr", "foo.bar")
	expr, code := readExpression(captureContext(t, "-e", path))
	if code != 0 || expr != "foo.bar" {
		t.Fatalf("expr=%q code=%d", expr, code)
	}
}

func TestReadExpressionMissing(t *testing.T) {
	if _, code := readExpression(captureContext(t)); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestReadExpressionFileOpenError(t *testing.T) {
	if _, code := readExpression(captureContext(t, "-e", filepath.Join(t.TempDir(), "missing"))); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunASTWriterValid(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runASTWriter("foo", &out, &errOut); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\nASTField {\n  value: \"foo\"\n}\n\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunASTWriterSyntaxError(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runASTWriter("bax[expre]ssion", &out, &errOut); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(errOut.String(), "SyntaxError") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

// --- from-context dispatch (file input) ---

func TestRunLegacyFromContextFile(t *testing.T) {
	path := writeTemp(t, "input.json", `{"foo": "bar"}`)
	ctx := captureContext(t, "-f", path, "foo")
	var out bytes.Buffer
	old := stdout
	stdout = &out
	defer func() { stdout = old }()
	code := runLegacyFromContext(ctx, "foo")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\"bar\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunLegacyFromContextFileOpenError(t *testing.T) {
	ctx := captureContext(t, "-f", filepath.Join(t.TempDir(), "missing"), "foo")
	if code := runLegacyFromContext(ctx, "foo"); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunJSONLFromContextFile(t *testing.T) {
	path := writeTemp(t, "input.jsonl", "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n")
	ctx := captureContext(t, "--jsonl", "-f", path, "name")
	var out bytes.Buffer
	old := stdout
	stdout = &out
	defer func() { stdout = old }()
	code := runJSONLFromContext(ctx, "name")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunJSONLFromContextFileOpenError(t *testing.T) {
	ctx := captureContext(t, "--jsonl", "-f", filepath.Join(t.TempDir(), "missing"), "foo")
	if code := runJSONLFromContext(ctx, "foo"); code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

// --- full runMain dispatch ---

func TestRunMainLegacy(t *testing.T) {
	oldIn, oldOut := stdin, stdout
	defer func() { stdin, stdout = oldIn, oldOut }()
	stdin = strings.NewReader(`{"foo": "bar"}`)

	var out bytes.Buffer
	stdout = &out
	if code := runMainWithArgs(t, "foo"); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\"bar\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunMainJSONL(t *testing.T) {
	oldIn, oldOut := stdin, stdout
	defer func() { stdin, stdout = oldIn, oldOut }()
	stdin = strings.NewReader("{\"name\":\"Ada\"}\n")

	var out bytes.Buffer
	stdout = &out
	if code := runMainWithArgs(t, "--jsonl", "name"); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\"Ada\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestRunMainAST(t *testing.T) {
	oldOut := stdout
	defer func() { stdout = oldOut }()
	var out bytes.Buffer
	stdout = &out
	if code := runMainWithArgs(t, "--ast", "foo"); code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if !strings.Contains(out.String(), "ASTField") {
		t.Fatalf("output = %q", out.String())
	}
}
