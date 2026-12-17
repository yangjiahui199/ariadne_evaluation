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

// newTestContext builds a cli.Context from the same flags as the real app so
// runMain can be exercised without shelling out. Tests use long flag names to
// avoid the alias normalization that the real app performs internally.
func newTestContext(t *testing.T, args ...string) *cli.Context {
	t.Helper()
	app := newApp()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse args %v: %v", args, err)
	}
	return cli.NewContext(app, set, nil)
}

// captureOutput redirects os.Stdout and os.Stderr for the duration of fn and
// returns what was written to each.
func captureOutput(t *testing.T, fn func()) (stdout, stderr string) {
	t.Helper()
	oldOut, oldErr := os.Stdout, os.Stderr
	rOut, wOut, err := os.Pipe()
	if err != nil {
		t.Fatalf("pipe stdout: %v", err)
	}
	rErr, wErr, err := os.Pipe()
	if err != nil {
		t.Fatalf("pipe stderr: %v", err)
	}
	os.Stdout = wOut
	os.Stderr = wErr
	defer func() {
		os.Stdout = oldOut
		os.Stderr = oldErr
	}()

	var out, errb bytes.Buffer
	var wg sync.WaitGroup
	wg.Add(2)
	go func() {
		defer wg.Done()
		_, _ = io.Copy(&out, rOut)
	}()
	go func() {
		defer wg.Done()
		_, _ = io.Copy(&errb, rErr)
	}()

	fn()

	_ = wOut.Close()
	_ = wErr.Close()
	wg.Wait()
	_ = rOut.Close()
	_ = rErr.Close()
	return out.String(), errb.String()
}

// syncBuffer is a goroutine-safe bytes.Buffer for verifying streaming output
// produced by a concurrent writer.
type syncBuffer struct {
	mu sync.Mutex
	b  bytes.Buffer
}

func (s *syncBuffer) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.b.Write(p)
}

func (s *syncBuffer) String() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.b.String()
}

func TestReadJSONLRecord(t *testing.T) {
	cases := []struct {
		name      string
		input     string
		maxBytes  int
		line      string
		tooLong   bool
		expectErr bool
	}{
		{name: "lf", input: "abc\n", maxBytes: 10, line: "abc"},
		{name: "crlf", input: "abc\r\n", maxBytes: 10, line: "abc"},
		{name: "no trailing newline", input: "abc", maxBytes: 10, line: "abc"},
		{name: "empty input", input: "", maxBytes: 10, expectErr: true},
		{name: "exact max", input: "abc\n", maxBytes: 3, line: "abc"},
		{name: "one over max", input: "abc\n", maxBytes: 2, line: "abc", tooLong: true},
		{name: "multichunk fits", input: "123456789\n", maxBytes: 10, line: "123456789"},
		{name: "multichunk too long", input: "123456789\n", maxBytes: 5, tooLong: true},
		{name: "empty line", input: "\n", maxBytes: 10, line: ""},
		{name: "crlf empty line", input: "\r\n", maxBytes: 10, line: ""},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			r := bufio.NewReaderSize(strings.NewReader(tc.input), 4)
			line, tooLong, err := readJSONLRecord(r, tc.maxBytes)
			if tc.expectErr {
				if err != io.EOF {
					t.Fatalf("expected io.EOF, got err=%v line=%q tooLong=%v", err, line, tooLong)
				}
				return
			}
			if err != nil {
				t.Fatalf("unexpected err=%v", err)
			}
			if tooLong != tc.tooLong {
				t.Fatalf("tooLong=%v, want %v", tooLong, tc.tooLong)
			}
			if !tc.tooLong && string(line) != tc.line {
				t.Fatalf("line=%q, want %q", line, tc.line)
			}
		})
	}
}

func TestIsJSONLWhitespace(t *testing.T) {
	cases := map[string]bool{
		"":      true,
		" ":     true,
		"\t":    true,
		"\r":    true,
		" \t\r": true,
		"a":     false,
		" a":    false,
		"{}":    false,
	}
	for in, want := range cases {
		if got := isJSONLWhitespace([]byte(in)); got != want {
			t.Errorf("isJSONLWhitespace(%q)=%v, want %v", in, got, want)
		}
	}
}

func TestValidateJSONLOptions(t *testing.T) {
	ok := func(t *testing.T, args ...string) {
		t.Helper()
		ctx := newTestContext(t, args...)
		if code, handled := validateJSONLOptions(ctx); handled {
			t.Fatalf("args %v: unexpected early return code=%d", args, code)
		}
	}
	bad := func(t *testing.T, wantCode int, args ...string) {
		t.Helper()
		ctx := newTestContext(t, args...)
		code, handled := validateJSONLOptions(ctx)
		if !handled {
			t.Fatalf("args %v: expected early return", args)
		}
		if code != wantCode {
			t.Fatalf("args %v: code=%d, want %d", args, code, wantCode)
		}
	}

	ok(t, "foo")
	ok(t, "--jsonl", "foo")
	ok(t, "--jsonl", "--on-error", "stop", "foo")
	ok(t, "--jsonl", "--on-error", "skip", "foo")
	ok(t, "--jsonl", "--max-record-bytes", "1", "foo")
	ok(t, "--jsonl", "--max-record-bytes", "67108864", "foo")
	bad(t, 1, "--on-error", "skip", "foo")
	bad(t, 1, "--max-record-bytes", "5", "foo")
	bad(t, 1, "--jsonl", "--on-error", "bogus", "foo")
	bad(t, 1, "--jsonl", "--max-record-bytes", "0", "foo")
	bad(t, 1, "--jsonl", "--max-record-bytes", "67108865", "foo")
	bad(t, 1, "--jsonl", "--ast", "foo")
	bad(t, 1, "--jsonl", "--unquoted", "foo")
}

func runJSONLBytes(t *testing.T, input string, cfg jsonlConfig) (int, string, string) {
	t.Helper()
	var out, errOut bytes.Buffer
	code := runJSONLStream(strings.NewReader(input), &out, &errOut, cfg)
	return code, out.String(), errOut.String()
}

func TestJSONLStreamBasic(t *testing.T) {
	input := "{\"a\":1}\r\n{\"a\":2}\n\t\n{\"a\":3}"
	code, out, errOut := runJSONLBytes(t, input, jsonlConfig{expression: "a", onError: "stop", maxRecordBytes: 1024})
	if code != 0 {
		t.Fatalf("code=%d stderr=%q", code, errOut)
	}
	if out != "1\n2\n3\n" {
		t.Fatalf("out=%q", out)
	}
}

func TestJSONLNullResult(t *testing.T) {
	code, out, errOut := runJSONLBytes(t, "{}\n", jsonlConfig{expression: "missing", onError: "stop", maxRecordBytes: 1024})
	if code != 0 {
		t.Fatalf("code=%d stderr=%q", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("out=%q, want null", out)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	code, out, _ := runJSONLBytes(t, "", jsonlConfig{expression: "a", onError: "stop", maxRecordBytes: 1024})
	if code != 0 {
		t.Fatalf("code=%d", code)
	}
	if out != "" {
		t.Fatalf("out=%q, want empty", out)
	}
}

func TestJSONLStopOnInvalidJSON(t *testing.T) {
	input := "{\"a\":1}\n{bad\n{\"a\":3}\n"
	code, out, errOut := runJSONLBytes(t, input, jsonlConfig{expression: "a", onError: "stop", maxRecordBytes: 1024})
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
	if out != "1\n" {
		t.Fatalf("out=%q, want only first result", out)
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "invalid JSON") {
		t.Fatalf("stderr=%q missing line/category", errOut)
	}
}

func TestJSONLSkipOnInvalidJSON(t *testing.T) {
	input := "{\"a\":1}\n{bad\n\n{\"a\":3}\n"
	code, out, errOut := runJSONLBytes(t, input, jsonlConfig{expression: "a", onError: "skip", maxRecordBytes: 1024})
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
	if out != "1\n3\n" {
		t.Fatalf("out=%q", out)
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "invalid JSON") {
		t.Fatalf("stderr=%q missing line/category", errOut)
	}
}

func TestJSONLSkipOverlongRecovery(t *testing.T) {
	// AC10: 12<CRLF>345<CRLF>6 with --max-record-bytes=2.
	input := "12\r\n345\r\n6"
	code, out, errOut := runJSONLBytes(t, input, jsonlConfig{expression: "@", onError: "skip", maxRecordBytes: 2})
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
	if out != "12\n6\n" {
		t.Fatalf("out=%q", out)
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "too long") {
		t.Fatalf("stderr=%q missing line/category", errOut)
	}
}

func TestJSONLStopOnOverlong(t *testing.T) {
	input := "12\r\n345\r\n6"
	code, out, errOut := runJSONLBytes(t, input, jsonlConfig{expression: "@", onError: "stop", maxRecordBytes: 2})
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
	if out != "12\n" {
		t.Fatalf("out=%q, want only first result", out)
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "too long") {
		t.Fatalf("stderr=%q missing line/category", errOut)
	}
}

func TestJSONLEvaluationError(t *testing.T) {
	// sort(@) on a non-array value produces an evaluation error.
	input := "{\"a\":1}\n"
	code, out, errOut := runJSONLBytes(t, input, jsonlConfig{expression: "sort(@)", onError: "skip", maxRecordBytes: 1024})
	if code != 2 {
		t.Fatalf("code=%d stderr=%q", code, errOut)
	}
	if out != "" {
		t.Fatalf("out=%q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") || !strings.Contains(errOut, "evaluation error") {
		t.Fatalf("stderr=%q missing line/category", errOut)
	}
}

func TestJSONLCompileError(t *testing.T) {
	code, _, errOut := runJSONLBytes(t, "{\"a\":1}\n", jsonlConfig{expression: "bax[expre]ssion", onError: "skip", maxRecordBytes: 1024})
	if code != 1 {
		t.Fatalf("code=%d, want 1", code)
	}
	if errOut == "" {
		t.Fatalf("expected stderr output")
	}
}

type errReader struct{}

func (errReader) Read(p []byte) (int, error) { return 0, errors.New("boom read") }

type errWriter struct{}

func (errWriter) Write(p []byte) (int, error) { return 0, errors.New("boom write") }

func TestJSONLReadErrorNotSkipped(t *testing.T) {
	var errOut bytes.Buffer
	code := runJSONLStream(errReader{}, &bytes.Buffer{}, &errOut, jsonlConfig{expression: "@", onError: "skip", maxRecordBytes: 1024})
	if code != 3 {
		t.Fatalf("code=%d, want 3", code)
	}
}

func TestJSONLWriteError(t *testing.T) {
	var errOut bytes.Buffer
	code := runJSONLStream(strings.NewReader("{\"a\":1}\n"), errWriter{}, &errOut, jsonlConfig{expression: "@", onError: "skip", maxRecordBytes: 1024})
	if code != 3 {
		t.Fatalf("code=%d, want 3", code)
	}
}

func TestJSONLEOFBeforeOutput(t *testing.T) {
	pr, pw := io.Pipe()
	var out syncBuffer
	var errOut syncBuffer

	done := make(chan int, 1)
	go func() {
		done <- runJSONLStream(pr, &out, &errOut, jsonlConfig{expression: "a", onError: "stop", maxRecordBytes: 1024})
	}()

	if _, err := pw.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}

	deadline := time.Now().Add(2 * time.Second)
	for !strings.Contains(out.String(), "1\n") {
		if time.Now().After(deadline) {
			t.Fatalf("no output observed before EOF; got %q", out.String())
		}
		time.Sleep(time.Millisecond)
	}

	_ = pw.Close()
	code := <-done
	if code != 0 {
		t.Fatalf("code=%d stderr=%q", code, errOut.String())
	}
}

func TestLegacyQueryRegression(t *testing.T) {
	dir := t.TempDir()
	inputPath := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputPath, []byte(`{"foo": "bar"}`), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--filename", inputPath, "foo")
	var code int
	stdout, stderr := captureOutput(t, func() { code = runMain(ctx) })
	if code != 0 {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
	if stdout != "\"bar\"\n" {
		t.Fatalf("stdout=%q, want %q", stdout, "\"bar\"\n")
	}
}

func TestLegacyCompactAndUnquoted(t *testing.T) {
	dir := t.TempDir()
	inputPath := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputPath, []byte(`{"foo": "bar"}`), 0644); err != nil {
		t.Fatal(err)
	}

	compactCtx := newTestContext(t, "--compact", "--filename", inputPath, "foo")
	var code int
	stdout, stderr := captureOutput(t, func() { code = runMain(compactCtx) })
	if code != 0 || stdout != "\"bar\"\n" {
		t.Fatalf("compact: code=%d stdout=%q stderr=%q", code, stdout, stderr)
	}

	unquotedCtx := newTestContext(t, "--unquoted", "--filename", inputPath, "foo")
	stdout, stderr = captureOutput(t, func() { code = runMain(unquotedCtx) })
	if code != 0 || stdout != "bar\n" {
		t.Fatalf("unquoted: code=%d stdout=%q stderr=%q", code, stdout, stderr)
	}
}

func TestLegacyAST(t *testing.T) {
	ctx := newTestContext(t, "--ast", "foo")
	var code int
	stdout, _ := captureOutput(t, func() { code = runMain(ctx) })
	if code != 0 {
		t.Fatalf("code=%d", code)
	}
	if !strings.Contains(stdout, "ASTField") {
		t.Fatalf("stdout=%q missing ASTField", stdout)
	}
}

func TestLegacyNoArgs(t *testing.T) {
	ctx := newTestContext(t)
	var code int
	_, stderr := captureOutput(t, func() { code = runMain(ctx) })
	if code != 1 {
		t.Fatalf("code=%d, want 1", code)
	}
	if !strings.Contains(stderr, "argument") {
		t.Fatalf("stderr=%q", stderr)
	}
}

func TestLegacyExprFile(t *testing.T) {
	dir := t.TempDir()
	exprPath := filepath.Join(dir, "expr")
	inputPath := filepath.Join(dir, "input.json")
	if err := os.WriteFile(exprPath, []byte("foo.bar"), 0644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(inputPath, []byte(`{"foo": {"bar": "baz"}}`), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--expr-file", exprPath, "--filename", inputPath)
	var code int
	stdout, stderr := captureOutput(t, func() { code = runMain(ctx) })
	if code != 0 {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
	if stdout != "\"baz\"\n" {
		t.Fatalf("stdout=%q", stdout)
	}
}

func TestLegacyBadInputJSON(t *testing.T) {
	dir := t.TempDir()
	inputPath := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputPath, []byte(`{bad`), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--filename", inputPath, "foo")
	var code int
	stdout, _ := captureOutput(t, func() { code = runMain(ctx) })
	if code != 2 {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestLegacyBadExpression(t *testing.T) {
	dir := t.TempDir()
	inputPath := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputPath, []byte(`{"foo": "bar"}`), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--filename", inputPath, "bax[expre]ssion")
	var code int
	_, stderr := captureOutput(t, func() { code = runMain(ctx) })
	if code != 1 {
		t.Fatalf("code=%d, want 1", code)
	}
	if stderr == "" {
		t.Fatalf("expected stderr")
	}
}

func TestJSONLThroughRunMain(t *testing.T) {
	dir := t.TempDir()
	inputPath := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputPath, []byte("{\"a\":1}\n{\"a\":2}\n"), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--jsonl", "--filename", inputPath, "a")
	var code int
	stdout, stderr := captureOutput(t, func() { code = runMain(ctx) })
	if code != 0 {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
	if stdout != "1\n2\n" {
		t.Fatalf("stdout=%q", stdout)
	}
}

func TestJSONLInputFileOpenError(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "--filename", "/nonexistent/input.json", "a")
	var code int
	_, stderr := captureOutput(t, func() { code = runMain(ctx) })
	if code != 1 {
		t.Fatalf("code=%d, want 1", code)
	}
	if !strings.Contains(stderr, "input file") {
		t.Fatalf("stderr=%q", stderr)
	}
}
