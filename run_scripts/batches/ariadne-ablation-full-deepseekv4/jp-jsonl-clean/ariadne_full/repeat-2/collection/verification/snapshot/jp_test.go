package main

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"io"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/urfave/cli"
)

func newTestRecordReader(input string, maxBytes int) *recordReader {
	return &recordReader{r: bufio.NewReader(strings.NewReader(input)), maxBytes: maxBytes}
}

// --- test helpers ---------------------------------------------------------

// runMainWithInput builds a cli.Context from args, injects input into stdin,
// captures stdout/stderr, runs runMain, and restores the package streams.
func runMainWithInput(t *testing.T, input string, args ...string) (int, string, string) {
	t.Helper()
	app := newApp()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse args %v: %v", args, err)
	}
	ctx := cli.NewContext(app, set, nil)

	oldIn, oldOut, oldErr := stdin, stdout, stderr
	var outBuf, errBuf bytes.Buffer
	stdin = strings.NewReader(input)
	stdout = &outBuf
	stderr = &errBuf
	defer func() { stdin, stdout, stderr = oldIn, oldOut, oldErr }()

	return runMain(ctx), outBuf.String(), errBuf.String()
}

func runStream(t *testing.T, expr, input string, opts jsonlOptions) (int, string, string) {
	t.Helper()
	var out, errOut bytes.Buffer
	code := runJsonlStream(expr, strings.NewReader(input), &out, &errOut, opts)
	return code, out.String(), errOut.String()
}

func defaultJSONLOptions() jsonlOptions {
	return jsonlOptions{onError: "stop", maxRecordBytes: defaultMaxRecordBytes}
}

type syncBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *syncBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *syncBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

type failingWriter struct{}

func (failingWriter) Write([]byte) (int, error) { return 0, errors.New("write failed") }

type failingReader struct{}

func (failingReader) Read([]byte) (int, error) { return 0, errors.New("read failed") }

// --- recordReader tests ---------------------------------------------------

func TestRecordReaderLF(t *testing.T) {
	rr := newTestRecordReader("a\nb\n", 100)
	assertNext(t, rr, "a", false, 1)
	assertNext(t, rr, "b", false, 2)
	line, overlong, _, err := rr.next()
	if err != io.EOF {
		t.Fatalf("expected EOF, got line=%q overlong=%v err=%v", line, overlong, err)
	}
}

func TestRecordReaderCRLF(t *testing.T) {
	rr := newTestRecordReader("a\r\nb\r\n", 100)
	assertNext(t, rr, "a", false, 1)
	assertNext(t, rr, "b", false, 2)
}

func TestRecordReaderFinalLineWithoutNewline(t *testing.T) {
	rr := newTestRecordReader("a\nb", 100)
	assertNext(t, rr, "a", false, 1)
	assertNext(t, rr, "b", false, 2)
	if _, _, _, err := rr.next(); err != io.EOF {
		t.Fatalf("expected EOF, got %v", err)
	}
}

func TestRecordReaderEmptyInput(t *testing.T) {
	rr := newTestRecordReader("", 100)
	if _, _, _, err := rr.next(); err != io.EOF {
		t.Fatalf("expected EOF, got %v", err)
	}
}

func TestRecordReaderExactlyAtLimit(t *testing.T) {
	rr := newTestRecordReader("12\n", 2)
	assertNext(t, rr, "12", false, 1)
}

func TestRecordReaderOverLimit(t *testing.T) {
	rr := newTestRecordReader("123\n", 2)
	assertNext(t, rr, "12", true, 1)
}

func TestRecordReaderCRLFNotCounted(t *testing.T) {
	// "12\r\n" is two record bytes, not three.
	rr := newTestRecordReader("12\r\n", 2)
	assertNext(t, rr, "12", false, 1)
}

func TestRecordReaderRecoveryAfterOverlong(t *testing.T) {
	// The overlong middle line is discarded in bounded memory, then the next
	// line is read normally with a correct physical line number.
	rr := newTestRecordReader("12\n345\n6", 2)
	assertNext(t, rr, "12", false, 1)
	assertNext(t, rr, "34", true, 2)
	assertNext(t, rr, "6", false, 3)
}

func TestRecordReaderBlankLineCountsPhysically(t *testing.T) {
	rr := newTestRecordReader("\n{\"a\":1}\n", 100)
	assertNext(t, rr, "", false, 1)
	assertNext(t, rr, "{\"a\":1}", false, 2)
}

func TestRecordReaderWhitespaceLineIsContent(t *testing.T) {
	// Whitespace is returned as content; blank classification is the caller's job.
	rr := newTestRecordReader("   \n", 100)
	assertNext(t, rr, "   ", false, 1)
}

func assertNext(t *testing.T, rr *recordReader, wantLine string, wantOverlong bool, wantNum int) {
	t.Helper()
	line, overlong, lineNum, err := rr.next()
	if err != nil {
		t.Fatalf("next() error: %v", err)
	}
	if string(line) != wantLine {
		t.Fatalf("line = %q, want %q", line, wantLine)
	}
	if overlong != wantOverlong {
		t.Fatalf("overlong = %v, want %v", overlong, wantOverlong)
	}
	if lineNum != wantNum {
		t.Fatalf("lineNum = %d, want %d", lineNum, wantNum)
	}
}

// --- decodeJSONLValue / isBlankLine tests --------------------------------

func TestDecodeJSONLValueSingle(t *testing.T) {
	v, err := decodeJSONLValue([]byte(`{"a":1}`))
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if m, ok := v.(map[string]interface{}); !ok || m["a"] != float64(1) {
		t.Fatalf("unexpected value: %#v", v)
	}
}

func TestDecodeJSONLValueMultipleValues(t *testing.T) {
	if _, err := decodeJSONLValue([]byte(`{}{}`)); err == nil {
		t.Fatal("expected error for multiple values")
	}
}

func TestDecodeJSONLValueTrailingGarbage(t *testing.T) {
	if _, err := decodeJSONLValue([]byte(`{"a":1}x`)); err == nil {
		t.Fatal("expected error for trailing garbage")
	}
}

func TestDecodeJSONLValueInvalid(t *testing.T) {
	if _, err := decodeJSONLValue([]byte(`{bad`)); err == nil {
		t.Fatal("expected error for invalid JSON")
	}
}

func TestIsBlankLine(t *testing.T) {
	for _, s := range []string{"", " ", "\t", " \t ", "\v\f"} {
		if !isBlankLine([]byte(s)) {
			t.Fatalf("isBlankLine(%q) = false, want true", s)
		}
	}
	for _, s := range []string{"x", " x", "{}", "\t0"} {
		if isBlankLine([]byte(s)) {
			t.Fatalf("isBlankLine(%q) = true, want false", s)
		}
	}
}

// --- parseJsonlOptions tests ---------------------------------------------

func TestParseJsonlOptionsDefaults(t *testing.T) {
	_, out, _ := runMainWithInput(t, "", "--jsonl", "@")
	_ = out
	// Defaults are exercised through runJsonlStream; assert directly here.
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	app := newApp()
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse([]string{"--jsonl"}); err != nil {
		t.Fatal(err)
	}
	opts, err := parseJsonlOptions(cli.NewContext(app, set, nil))
	if err != nil {
		t.Fatal(err)
	}
	if opts.onError != "stop" || opts.maxRecordBytes != defaultMaxRecordBytes {
		t.Fatalf("defaults = %+v", opts)
	}
}

func TestParseJsonlOptionsValidBounds(t *testing.T) {
	app := newApp()
	for _, tc := range []struct {
		onError string
		max     int
	}{
		{"stop", 1}, {"skip", 1}, {"stop", 67108864}, {"skip", 10485776},
	} {
		set := flag.NewFlagSet("jp", flag.ContinueOnError)
		for _, f := range app.Flags {
			f.Apply(set)
		}
		args := []string{"--jsonl", "--on-error=" + tc.onError}
		if tc.max != defaultMaxRecordBytes {
			args = append(args, "--max-record-bytes="+itoa(tc.max))
		}
		if err := set.Parse(args); err != nil {
			t.Fatalf("%v: %v", tc, err)
		}
		if _, err := parseJsonlOptions(cli.NewContext(app, set, nil)); err != nil {
			t.Fatalf("%v: %v", tc, err)
		}
	}
}

func TestParseJsonlOptionsInvalid(t *testing.T) {
	app := newApp()
	cases := [][]string{
		{"--jsonl", "--on-error=bogus"},
		{"--jsonl", "--max-record-bytes=0"},
		{"--jsonl", "--max-record-bytes=-1"},
		{"--jsonl", "--max-record-bytes=67108865"},
	}
	for _, args := range cases {
		set := flag.NewFlagSet("jp", flag.ContinueOnError)
		for _, f := range app.Flags {
			f.Apply(set)
		}
		if err := set.Parse(args); err != nil {
			t.Fatalf("%v: %v", args, err)
		}
		if _, err := parseJsonlOptions(cli.NewContext(app, set, nil)); err == nil {
			t.Fatalf("%v: expected error", args)
		}
	}
}

func itoa(n int) string {
	if n == 0 {
		return "0"
	}
	var digits []byte
	for n > 0 {
		digits = append([]byte{byte('0' + n%10)}, digits...)
		n /= 10
	}
	return string(digits)
}

// --- runJsonlStream tests ------------------------------------------------

func TestJsonlSkipReportsLineAndContinues(t *testing.T) {
	opts := jsonlOptions{onError: "skip", maxRecordBytes: 1024}
	input := "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n"
	code, out, errOut := runStream(t, "name", input, opts)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("stdout = %q", out)
	}
	if !strings.Contains(errOut, "line 2: invalid-json:") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlStopKeepsOutputThenStops(t *testing.T) {
	opts := jsonlOptions{onError: "stop", maxRecordBytes: 1024}
	input := "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n"
	code, out, errOut := runStream(t, "name", input, opts)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "\"Ada\"\n" {
		t.Fatalf("stdout = %q", out)
	}
	if !strings.Contains(errOut, "line 2: invalid-json:") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlOverlongCRLFAndRecovery(t *testing.T) {
	opts := jsonlOptions{onError: "skip", maxRecordBytes: 2}
	code, out, errOut := runStream(t, "@", "12\r\n345\r\n6", opts)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "12\n6\n" {
		t.Fatalf("stdout = %q", out)
	}
	if !strings.Contains(errOut, "line 2: record-too-long:") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlNullResult(t *testing.T) {
	opts := defaultJSONLOptions()
	code, out, errOut := runStream(t, "missing", "{}\n", opts)
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr=%q)", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestJsonlMultipleValuesOnOneLine(t *testing.T) {
	opts := defaultJSONLOptions()
	code, out, errOut := runStream(t, "@", "{}{}\n", opts)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("stdout = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1: invalid-json:") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlBlankLinesSkipped(t *testing.T) {
	opts := defaultJSONLOptions()
	code, out, errOut := runStream(t, "@", "   \n\t\n{\"a\":1}\n", opts)
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr=%q)", code, errOut)
	}
	if out != "{\"a\":1}\n" {
		t.Fatalf("stdout = %q", out)
	}
	if errOut != "" {
		t.Fatalf("stderr = %q, want empty", errOut)
	}
}

func TestJsonlEmptyInputSucceeds(t *testing.T) {
	code, _, _ := runStream(t, "@", "", defaultJSONLOptions())
	if code != 0 {
		t.Fatalf("exit = %d, want 0", code)
	}
}

func TestJsonlCompileError(t *testing.T) {
	code, out, errOut := runStream(t, "foo[", "{}\n", defaultJSONLOptions())
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if out != "" {
		t.Fatalf("stdout = %q, want empty", out)
	}
	if errOut == "" {
		t.Fatal("expected compile error on stderr")
	}
}

func TestJsonlEvalErrorSkip(t *testing.T) {
	opts := jsonlOptions{onError: "skip", maxRecordBytes: 1024}
	code, out, errOut := runStream(t, "length(@)", "5\n[1,2]\n", opts)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "2\n" {
		t.Fatalf("stdout = %q", out)
	}
	if !strings.Contains(errOut, "line 1: eval-error:") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlEvalErrorStop(t *testing.T) {
	opts := jsonlOptions{onError: "stop", maxRecordBytes: 1024}
	code, out, errOut := runStream(t, "length(@)", "5\n[1,2]\n", opts)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("stdout = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1: eval-error:") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlReadFailure(t *testing.T) {
	opts := defaultJSONLOptions()
	code := runJsonlStream("@", failingReader{}, io.Discard, io.Discard, opts)
	if code != 3 {
		t.Fatalf("exit = %d, want 3", code)
	}
}

func TestJsonlWriteFailure(t *testing.T) {
	opts := defaultJSONLOptions()
	var errOut bytes.Buffer
	code := runJsonlStream("@", strings.NewReader("{}\n"), failingWriter{}, &errOut, opts)
	if code != 3 {
		t.Fatalf("exit = %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "Error writing output") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJsonlStreamsResultBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	out := &syncBuffer{}

	done := make(chan int, 1)
	go func() {
		done <- runJsonlStream("name", pr, out, io.Discard, jsonlOptions{onError: "stop", maxRecordBytes: 1024})
	}()

	// Write the first complete record, but keep the pipe open (no EOF yet).
	if _, err := pw.Write([]byte("{\"name\":\"Ada\"}\n")); err != nil {
		t.Fatal(err)
	}

	deadline := time.After(2 * time.Second)
	for !strings.Contains(out.String(), "\"Ada\"") {
		select {
		case <-deadline:
			pw.Close()
			t.Fatal("first result was not produced before EOF")
		default:
			time.Sleep(time.Millisecond)
		}
	}

	// Send a second record and then close the stream.
	if _, err := pw.Write([]byte("{\"name\":\"Lin\"}\n")); err != nil {
		t.Fatal(err)
	}
	pw.Close()

	if code := <-done; code != 0 {
		t.Fatalf("exit = %d, want 0", code)
	}
	if got := out.String(); got != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("stdout = %q", got)
	}
}

// --- runMain dispatcher and legacy regression tests ----------------------

func TestLegacyBasicExpression(t *testing.T) {
	code, out, errOut := runMainWithInput(t, `{"foo": "bar"}`, "foo")
	if code != 0 {
		t.Fatalf("exit = %d (stderr=%q)", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestLegacyUnquoted(t *testing.T) {
	code, out, _ := runMainWithInput(t, `{"foo": "bar"}`, "--unquoted", "foo")
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "bar\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestLegacyCompact(t *testing.T) {
	code, out, _ := runMainWithInput(t, `{"a": [1, 2]}`, "--compact", "a")
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "[1,2]\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestLegacyPrettyPrintByDefault(t *testing.T) {
	code, out, _ := runMainWithInput(t, `{"a": [1, 2]}`, "a")
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "[\n  1,\n  2\n]\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestLegacyAST(t *testing.T) {
	code, out, _ := runMainWithInput(t, "", "--ast", "foo")
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if !strings.Contains(out, "ASTField") {
		t.Fatalf("stdout = %q", out)
	}
}

func TestLegacyBadExpression(t *testing.T) {
	code, _, _ := runMainWithInput(t, `{"foo": "bar"}`, "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
}

func TestLegacyParseError(t *testing.T) {
	code, _, _ := runMainWithInput(t, `{bad`, "@")
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
}

func TestLegacyEvalError(t *testing.T) {
	code, _, _ := runMainWithInput(t, `5`, "length(@)")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
}

func TestLegacyInputFile(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "input.json")
	if err := os.WriteFile(path, []byte(`{"foo": "bar"}`), 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, _ := runMainWithInput(t, "", "--filename", path, "foo")
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestLegacyMissingInputFile(t *testing.T) {
	code, _, _ := runMainWithInput(t, "", "--filename", "/nonexistent/input.json", "foo")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
}

func TestLegacyExprFile(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "expr")
	if err := os.WriteFile(path, []byte("foo.bar"), 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, _ := runMainWithInput(t, `{"foo": {"bar": "baz"}}`, "--expr-file", path)
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "\"baz\"\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestLegacyMissingExprFile(t *testing.T) {
	code, _, _ := runMainWithInput(t, "", "--expr-file", "/nonexistent/expr")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
}

func TestLegacyMissingArgument(t *testing.T) {
	code, _, _ := runMainWithInput(t, "")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
}

// --- option conflict and exit-code tests --------------------------------

func TestJsonlConflictsWithAST(t *testing.T) {
	code, _, errOut := runMainWithInput(t, "{}\n", "--jsonl", "--ast", "@")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "--jsonl cannot be combined with --ast") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlConflictsWithUnquoted(t *testing.T) {
	code, _, errOut := runMainWithInput(t, "{}\n", "--jsonl", "--unquoted", "@")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "--jsonl cannot be combined with --unquoted") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlConflictsWithUnquotedEnv(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	code, _, errOut := runMainWithInput(t, "{}\n", "--jsonl", "@")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "--jsonl cannot be combined with --unquoted") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlAllowsCompact(t *testing.T) {
	code, out, _ := runMainWithInput(t, "{\"a\": [1, 2]}\n", "--jsonl", "--compact", "a")
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "[1,2]\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestOnErrorWithoutJsonlRejected(t *testing.T) {
	code, _, errOut := runMainWithInput(t, "{}\n", "--on-error=skip", "@")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "only valid together with --jsonl") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestMaxRecordBytesWithoutJsonlRejected(t *testing.T) {
	code, _, errOut := runMainWithInput(t, "{}\n", "--max-record-bytes=5", "@")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "only valid together with --jsonl") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlInvalidOnError(t *testing.T) {
	code, _, errOut := runMainWithInput(t, "{}\n", "--jsonl", "--on-error=bogus", "@")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "invalid value for --on-error") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlInvalidMaxRecordBytes(t *testing.T) {
	code, _, errOut := runMainWithInput(t, "{}\n", "--jsonl", "--max-record-bytes=0", "@")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "invalid value for --max-record-bytes") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJsonlViaRunMain(t *testing.T) {
	code, out, _ := runMainWithInput(t, "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n", "--jsonl", "name")
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("stdout = %q", out)
	}
}

func TestJsonlExprFileViaRunMain(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "expr")
	if err := os.WriteFile(path, []byte("name"), 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, _ := runMainWithInput(t, "{\"name\":\"Ada\"}\n", "--jsonl", "--expr-file", path)
	if code != 0 {
		t.Fatalf("exit = %d", code)
	}
	if out != "\"Ada\"\n" {
		t.Fatalf("stdout = %q", out)
	}
}
