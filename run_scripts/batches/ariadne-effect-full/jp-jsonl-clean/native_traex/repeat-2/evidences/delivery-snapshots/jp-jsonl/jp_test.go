package main

import (
	"bufio"
	"bytes"
	"errors"
	"io"
	"os"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

func newLineReader(s string) *bufio.Reader {
	return bufio.NewReaderSize(strings.NewReader(s), 64*1024)
}

func TestReadRecord(t *testing.T) {
	tests := []struct {
		name     string
		input    string
		maxBytes int
		consume  bool
		want     string
		wantErr  error
	}{
		{name: "lf", input: "abc\n", maxBytes: 10, want: "abc"},
		{name: "crlf", input: "abc\r\n", maxBytes: 10, want: "abc"},
		{name: "no final newline", input: "abc", maxBytes: 10, want: "abc"},
		{name: "empty input", input: "", maxBytes: 10, wantErr: io.EOF},
		{name: "exact max", input: "abc\n", maxBytes: 3, want: "abc"},
		{name: "one over max", input: "abc\n", maxBytes: 2, wantErr: errRecordTooLong},
		{name: "crlf exact max", input: "abc\r\n", maxBytes: 3, want: "abc"},
		{name: "blank line", input: "\n", maxBytes: 10, want: ""},
		{name: "blank crlf line", input: "\r\n", maxBytes: 10, want: ""},
		{name: "lone cr at eof is content", input: "abc\r", maxBytes: 10, want: "abc\r"},
		{name: "cr in middle is content", input: "a\rb\n", maxBytes: 10, want: "a\rb"},
		{name: "multi line stops at newline", input: "1\n2", maxBytes: 10, want: "1"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got, err := readRecord(newLineReader(tt.input), tt.maxBytes, tt.consume)
			if err != tt.wantErr {
				t.Fatalf("err = %v, want %v", err, tt.wantErr)
			}
			if err == nil && string(got) != tt.want {
				t.Fatalf("got %q, want %q", got, tt.want)
			}
		})
	}
}

func TestReadRecordOverlongConsumeAndRecover(t *testing.T) {
	r := newLineReader("12\r\n345\r\n6")
	first, err := readRecord(r, 2, true)
	if err != nil {
		t.Fatalf("first: %v", err)
	}
	if string(first) != "12" {
		t.Fatalf("first = %q, want %q", first, "12")
	}
	if _, err := readRecord(r, 2, true); err != errRecordTooLong {
		t.Fatalf("second err = %v, want errRecordTooLong", err)
	}
	third, err := readRecord(r, 2, true)
	if err != nil {
		t.Fatalf("third: %v", err)
	}
	if string(third) != "6" {
		t.Fatalf("third = %q, want %q", third, "6")
	}
}

func TestReadRecordOverlongStopDoesNotConsume(t *testing.T) {
	// In stop mode the caller is expected to terminate immediately, so the
	// reader must not block trying to consume the rest of the line.
	r := newLineReader("abcdef")
	if _, err := readRecord(r, 2, false); err != errRecordTooLong {
		t.Fatalf("err = %v, want errRecordTooLong", err)
	}
	// The reader should still be positioned mid-line; this is fine because
	// stop mode returns without reading further.
	if r.Buffered() == 0 {
		t.Fatalf("expected unread bytes to remain for stop mode")
	}
}

func TestDecodeOneJSON(t *testing.T) {
	tests := []struct {
		name    string
		input   string
		wantErr bool
	}{
		{name: "object", input: "{}"},
		{name: "number", input: "12"},
		{name: "surrounding whitespace", input: "  {}  "},
		{name: "trailing whitespace", input: "{} \t"},
		{name: "two values", input: "{}{}", wantErr: true},
		{name: "trailing garbage", input: "{}x", wantErr: true},
		{name: "invalid json", input: "{bad", wantErr: true},
		{name: "empty", input: "", wantErr: true},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var v interface{}
			err := decodeOneJSON([]byte(tt.input), &v)
			if (err != nil) != tt.wantErr {
				t.Fatalf("err = %v, wantErr = %v", err, tt.wantErr)
			}
		})
	}
}

func streamJSONLForTest(t *testing.T, input string, expr string, skip bool, maxBytes int) (int, string, string) {
	t.Helper()
	compiled := jmespath.MustCompile(expr)
	var out, diag bytes.Buffer
	rc := streamJSONL(strings.NewReader(input), &out, &diag, compiled, skip, maxBytes)
	return rc, out.String(), diag.String()
}

func TestStreamJSONLSkipBadRecord(t *testing.T) {
	rc, out, diag := streamJSONLForTest(t, "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n", "name", true, 10485776)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out = %q", out)
	}
	if !strings.Contains(diag, "line 2") || !strings.Contains(diag, "parse error") {
		t.Fatalf("diag = %q", diag)
	}
}

func TestStreamJSONLStopBadRecord(t *testing.T) {
	rc, out, diag := streamJSONLForTest(t, "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n", "name", false, 10485776)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "\"Ada\"\n" {
		t.Fatalf("out = %q", out)
	}
	if !strings.Contains(diag, "line 2") || !strings.Contains(diag, "parse error") {
		t.Fatalf("diag = %q", diag)
	}
}

func TestStreamJSONLOverlongRecovery(t *testing.T) {
	rc, out, diag := streamJSONLForTest(t, "12\r\n345\r\n6", "@", true, 2)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "12\n6\n" {
		t.Fatalf("out = %q", out)
	}
	if !strings.Contains(diag, "line 2") || !strings.Contains(diag, "record too long") {
		t.Fatalf("diag = %q", diag)
	}
}

func TestStreamJSONLEmptyInput(t *testing.T) {
	rc, out, _ := streamJSONLForTest(t, "", "@", false, 10485776)
	if rc != 0 || out != "" {
		t.Fatalf("rc = %d, out = %q; want 0 and empty", rc, out)
	}
}

func TestStreamJSONLNullResult(t *testing.T) {
	rc, out, _ := streamJSONLForTest(t, "{}\n", "missing", false, 10485776)
	if rc != 0 || out != "null\n" {
		t.Fatalf("rc = %d, out = %q; want 0 and %q", rc, out, "null\n")
	}
}

func TestStreamJSONLMultipleValuesOnLine(t *testing.T) {
	rc, out, diag := streamJSONLForTest(t, "{}{}\n", "@", false, 10485776)
	if rc != 2 || out != "" {
		t.Fatalf("rc = %d, out = %q; want 2 and empty", rc, out)
	}
	if !strings.Contains(diag, "line 1") || !strings.Contains(diag, "parse error") {
		t.Fatalf("diag = %q", diag)
	}
}

func TestStreamJSONLEvaluationError(t *testing.T) {
	rc, out, diag := streamJSONLForTest(t, "{}\n", "sort(@)", true, 10485776)
	if rc != 2 || out != "" {
		t.Fatalf("rc = %d, out = %q; want 2 and empty", rc, out)
	}
	if !strings.Contains(diag, "line 1") || !strings.Contains(diag, "evaluation error") {
		t.Fatalf("diag = %q", diag)
	}
}

func TestStreamJSONLCompactOutput(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var out, diag bytes.Buffer
	rc := streamJSONL(strings.NewReader("{\"a\":1}\n"), &out, &diag, compiled, false, 10485776)
	if rc != 0 {
		t.Fatalf("rc = %d", rc)
	}
	if out.String() != "{\"a\":1}\n" {
		t.Fatalf("out = %q", out.String())
	}
}

type errorReader struct{}

func (errorReader) Read([]byte) (int, error) { return 0, errors.New("read boom") }

func TestStreamJSONLReadError(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	r := io.MultiReader(strings.NewReader("1\n"), errorReader{})
	var out, diag bytes.Buffer
	rc := streamJSONL(r, &out, &diag, compiled, true, 10485776)
	if rc != 3 {
		t.Fatalf("rc = %d, want 3", rc)
	}
	if out.String() != "1\n" {
		t.Fatalf("out = %q", out.String())
	}
	if !strings.Contains(diag.String(), "input error") {
		t.Fatalf("diag = %q", diag.String())
	}
}

type errorWriter struct{}

func (errorWriter) Write([]byte) (int, error) { return 0, errors.New("write boom") }

func TestStreamJSONLWriteError(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var diag bytes.Buffer
	rc := streamJSONL(strings.NewReader("1\n"), errorWriter{}, &diag, compiled, true, 10485776)
	if rc != 3 {
		t.Fatalf("rc = %d, want 3", rc)
	}
	if !strings.Contains(diag.String(), "error writing output") {
		t.Fatalf("diag = %q", diag.String())
	}
}

// syncBuffer is a bytes.Buffer safe for concurrent writes and reads.
type syncBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (s *syncBuffer) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.buf.Write(p)
}

func (s *syncBuffer) String() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.buf.String()
}

func TestStreamJSONLOutputBeforeEOF(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	pr, pw := io.Pipe()
	var out syncBuffer
	var diag bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- streamJSONL(pr, &out, &diag, compiled, false, 10485776)
	}()

	if _, err := pw.Write([]byte("1\n")); err != nil {
		t.Fatal(err)
	}
	waitForOutput(t, &out, "1\n")

	if _, err := pw.Write([]byte("2\n")); err != nil {
		t.Fatal(err)
	}
	waitForOutput(t, &out, "1\n2\n")

	if err := pw.Close(); err != nil {
		t.Fatal(err)
	}
	if rc := <-done; rc != 0 {
		t.Fatalf("rc = %d, want 0; diag=%q", rc, diag.String())
	}
}

func waitForOutput(t *testing.T, out *syncBuffer, want string) {
	t.Helper()
	deadline := time.After(3 * time.Second)
	for out.String() != want {
		select {
		case <-deadline:
			t.Fatalf("timed out waiting for output %q; got %q", want, out.String())
		case <-time.After(10 * time.Millisecond):
		}
	}
}

// runCLI runs the application with a non-exiting action and redirected stdio,
// returning the exit code from runMain and captured stdout/stderr.
func runCLI(t *testing.T, stdin string, args ...string) (int, string, string) {
	t.Helper()
	app := newApp()
	var rc int
	app.Action = func(c *cli.Context) error {
		rc = runMain(c)
		return nil
	}

	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr
	defer func() {
		os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr
	}()

	inR, inW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	os.Stdin, os.Stdout, os.Stderr = inR, outW, errW

	go func() {
		_, _ = inW.Write([]byte(stdin))
		_ = inW.Close()
	}()

	var outBuf, errBuf bytes.Buffer
	drained := make(chan struct{})
	go func() {
		_, _ = io.Copy(&outBuf, outR)
		_, _ = io.Copy(&errBuf, errR)
		close(drained)
	}()

	if err := app.Run(append([]string{"jp"}, args...)); err != nil {
		rc = 1
	}

	_ = outW.Close()
	_ = errW.Close()
	<-drained

	return rc, outBuf.String(), errBuf.String()
}

func TestCLILegacyBasic(t *testing.T) {
	rc, out, _ := runCLI(t, "{\"foo\": \"bar\"}", "foo")
	if rc != 0 || out != "\"bar\"\n" {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLILegacyUnquoted(t *testing.T) {
	rc, out, _ := runCLI(t, "{\"foo\": \"bar\"}", "-u", "foo")
	if rc != 0 || out != "bar\n" {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLILegacyCompact(t *testing.T) {
	rc, out, _ := runCLI(t, "{\"foo\": [1, 2]}", "-c", "foo")
	if rc != 0 || out != "[1,2]\n" {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLILegacyPretty(t *testing.T) {
	rc, out, _ := runCLI(t, "{\"foo\": [1, 2]}", "foo")
	if rc != 0 || !strings.Contains(out, "  1") || !strings.Contains(out, "  2") {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLILegacyAST(t *testing.T) {
	rc, out, _ := runCLI(t, "", "--ast", "foo")
	if rc != 0 || !strings.Contains(out, "ASTField {") || !strings.Contains(out, `value: "foo"`) {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLILegacyBadExpression(t *testing.T) {
	rc, _, _ := runCLI(t, "{\"foo\": \"bar\"}", "bax[expre]ssion")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
}

func TestCLILegacyParseError(t *testing.T) {
	rc, _, _ := runCLI(t, "{bad", "foo")
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
}

func TestCLILegacyEvaluationError(t *testing.T) {
	rc, _, _ := runCLI(t, "{}", "sort(@)")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
}

func TestCLILegacyNoArgument(t *testing.T) {
	rc, _, _ := runCLI(t, "")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
}

func TestCLILegacyFilename(t *testing.T) {
	f, err := os.CreateTemp(t.TempDir(), "input-*.json")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := f.WriteString("{\"foo\": \"bar\"}"); err != nil {
		t.Fatal(err)
	}
	_ = f.Close()

	rc, out, _ := runCLI(t, "", "-f", f.Name(), "foo")
	if rc != 0 || out != "\"bar\"\n" {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLILegacyExprFile(t *testing.T) {
	expr, err := os.CreateTemp(t.TempDir(), "expr-*.txt")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := expr.WriteString("foo.bar"); err != nil {
		t.Fatal(err)
	}
	_ = expr.Close()

	rc, out, _ := runCLI(t, "{\"foo\": {\"bar\": \"baz\"}}", "-e", expr.Name())
	if rc != 0 || out != "\"baz\"\n" {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLIJSONLWithFilename(t *testing.T) {
	f, err := os.CreateTemp(t.TempDir(), "input-*.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := f.WriteString("{}\n{}\n"); err != nil {
		t.Fatal(err)
	}
	_ = f.Close()

	rc, out, _ := runCLI(t, "", "--jsonl", "-f", f.Name(), "missing")
	if rc != 0 || out != "null\nnull\n" {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLIJSONLWithExprFile(t *testing.T) {
	expr, err := os.CreateTemp(t.TempDir(), "expr-*.txt")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := expr.WriteString("name"); err != nil {
		t.Fatal(err)
	}
	_ = expr.Close()

	rc, out, _ := runCLI(t, "{\"name\": \"Ada\"}\n", "--jsonl", "-e", expr.Name())
	if rc != 0 || out != "\"Ada\"\n" {
		t.Fatalf("rc = %d, out = %q", rc, out)
	}
}

func TestCLIJSONLMissingExprFile(t *testing.T) {
	rc, _, _ := runCLI(t, "{}\n", "--jsonl", "-e", "/nonexistent/expr")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
}

func TestCLIJSONLMissingInputFile(t *testing.T) {
	rc, _, _ := runCLI(t, "", "--jsonl", "-f", "/nonexistent/input")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
}

func TestCLIJSONLBadExpression(t *testing.T) {
	rc, _, _ := runCLI(t, "{}\n", "--jsonl", "bax[expre]ssion")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
}

func TestCLIJSONLConflicts(t *testing.T) {
	tests := []struct {
		name string
		args []string
	}{
		{name: "ast", args: []string{"--jsonl", "--ast", "@"}},
		{name: "unquoted", args: []string{"--jsonl", "-u", "@"}},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			rc, _, _ := runCLI(t, "{}\n", tt.args...)
			if rc != 1 {
				t.Fatalf("rc = %d, want 1", rc)
			}
		})
	}
}

func TestCLIJSONLBadOnError(t *testing.T) {
	rc, _, _ := runCLI(t, "{}\n", "--jsonl", "--on-error=bogus", "@")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
}

func TestCLIJSONLBadMaxRecordBytes(t *testing.T) {
	for _, v := range []string{"0", "67108865"} {
		rc, _, _ := runCLI(t, "{}\n", "--jsonl", "--max-record-bytes="+v, "@")
		if rc != 1 {
			t.Fatalf("max-record-bytes=%s: rc = %d, want 1", v, rc)
		}
	}
}

func TestCLINewOptionsRequireJSONL(t *testing.T) {
	if rc, _, _ := runCLI(t, "{}\n", "--on-error=skip", "@"); rc != 1 {
		t.Fatalf("--on-error without --jsonl: rc = %d, want 1", rc)
	}
	if rc, _, _ := runCLI(t, "{}\n", "--max-record-bytes=10", "@"); rc != 1 {
		t.Fatalf("--max-record-bytes without --jsonl: rc = %d, want 1", rc)
	}
}
