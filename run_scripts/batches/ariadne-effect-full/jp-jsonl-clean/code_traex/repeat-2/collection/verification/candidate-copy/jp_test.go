package main

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"io"
	"os"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// newBufioReader builds a reader with the same buffer size as the jsonl stream.
func newBufioReader(r io.Reader) *bufio.Reader {
	return bufio.NewReaderSize(r, jsonlBufferSize)
}

// ---- test helpers ----

// newTestContext builds a *cli.Context with the same flags as the real app so
// that runMain can be exercised directly in unit tests.
func newTestContext(t *testing.T, args ...string) *cli.Context {
	t.Helper()
	app := cli.NewApp()
	app.Flags = appFlags()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse flags %v: %v", args, err)
	}
	normalizeTestFlags(app.Flags, set)
	return cli.NewContext(app, set, nil)
}

// normalizeTestFlags mirrors urfave/cli's unexported normalizeFlags so that
// short aliases (e.g. -c) resolve to the canonical flag name (compact) when
// looked up through the Context accessors.
func normalizeTestFlags(flags []cli.Flag, set *flag.FlagSet) {
	visited := make(map[string]bool)
	set.Visit(func(f *flag.Flag) {
		visited[f.Name] = true
	})
	for _, f := range flags {
		parts := strings.Split(f.GetName(), ",")
		if len(parts) == 1 {
			continue
		}
		var src *flag.Flag
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if visited[name] {
				src = set.Lookup(name)
				break
			}
		}
		if src == nil {
			continue
		}
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if !visited[name] {
				_ = set.Set(name, src.Value.String())
			}
		}
	}
}

// runMainIsolated runs runMain with stdin/stdout/stderr redirected to temp
// files so the legacy and jsonl entry points can be tested without touching
// the real process streams.
func runMainIsolated(t *testing.T, stdin string, args ...string) (string, int) {
	t.Helper()
	oldStdin, oldStdout, oldStderr := os.Stdin, os.Stdout, os.Stderr
	defer func() { os.Stdin, os.Stdout, os.Stderr = oldStdin, oldStdout, oldStderr }()

	inFile, err := os.CreateTemp("", "jp-test-in-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(inFile.Name())
	if _, err := inFile.WriteString(stdin); err != nil {
		t.Fatal(err)
	}
	if _, err := inFile.Seek(0, io.SeekStart); err != nil {
		t.Fatal(err)
	}
	os.Stdin = inFile

	outFile, err := os.CreateTemp("", "jp-test-out-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(outFile.Name())
	errFile, err := os.CreateTemp("", "jp-test-err-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(errFile.Name())
	os.Stdout = outFile
	os.Stderr = errFile

	code := runMain(newTestContext(t, args...))

	_ = outFile.Close()
	_ = errFile.Close()
	os.Stdout, os.Stderr = oldStdout, oldStderr

	out, err := os.ReadFile(outFile.Name())
	if err != nil {
		t.Fatal(err)
	}
	return string(out), code
}

// withStderrCapture runs fn with stderr redirected and returns what was written.
func withStderrCapture(t *testing.T, fn func()) string {
	t.Helper()
	old := os.Stderr
	defer func() { os.Stderr = old }()
	f, err := os.CreateTemp("", "jp-test-err-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(f.Name())
	os.Stderr = f
	fn()
	_ = f.Close()
	os.Stderr = old
	data, err := os.ReadFile(f.Name())
	if err != nil {
		t.Fatal(err)
	}
	return string(data)
}

// runStream compiles expr and runs streamJSONL over input, capturing stdout
// and stderr.
func runStream(t *testing.T, input, expr, onError string, maxBytes int) (string, int, string) {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	var buf bytes.Buffer
	var code int
	stderr := withStderrCapture(t, func() {
		code = streamJSONL(strings.NewReader(input), &buf, compiled, onError, maxBytes)
	})
	return buf.String(), code, stderr
}

type failReader struct{}

func (failReader) Read([]byte) (int, error) { return 0, errors.New("boom read") }

type failWriter struct{}

func (failWriter) Write([]byte) (int, error) { return 0, errors.New("boom write") }

// lockedBuffer is a thread-safe buffer for tests that read output while the
// producer is still running.
type lockedBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *lockedBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *lockedBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

// ---- readRecord tests ----

func TestReadRecordBasic(t *testing.T) {
	tests := []struct {
		name      string
		input     string
		maxBytes  int
		want      string
		wantLong  bool
		wantError error
	}{
		{name: "lf", input: "abc\n", maxBytes: 10, want: "abc"},
		{name: "crlf", input: "abc\r\n", maxBytes: 10, want: "abc"},
		{name: "no trailing newline", input: "abc", maxBytes: 10, want: "abc"},
		{name: "empty line", input: "\n", maxBytes: 10, want: ""},
		{name: "crlf empty line", input: "\r\n", maxBytes: 10, want: ""},
		{name: "exactly max", input: "abc\n", maxBytes: 3, want: "abc"},
		{name: "one over max", input: "abcd\n", maxBytes: 3, wantLong: true},
		{name: "crlf delimiter excluded from length", input: "abc\r\n", maxBytes: 3, want: "abc"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			br := newBufioReader(strings.NewReader(tt.input))
			record, tooLong, err := readRecord(br, tt.maxBytes)
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			if tooLong != tt.wantLong {
				t.Fatalf("tooLong = %v, want %v", tooLong, tt.wantLong)
			}
			if !tt.wantLong && string(record) != tt.want {
				t.Fatalf("record = %q, want %q", string(record), tt.want)
			}
		})
	}
}

func TestReadRecordEOF(t *testing.T) {
	br := newBufioReader(strings.NewReader(""))
	record, tooLong, err := readRecord(br, 10)
	if err != io.EOF {
		t.Fatalf("err = %v, want io.EOF", err)
	}
	if tooLong || record != nil {
		t.Fatalf("unexpected record %q tooLong=%v", record, tooLong)
	}
}

func TestReadRecordMultiFragment(t *testing.T) {
	// A line longer than the internal buffer exercises the ErrBufferFull path
	// and must be discarded with bounded memory.
	long := strings.Repeat("x", jsonlBufferSize+1024)
	br := newBufioReader(strings.NewReader(long + "\nnext\n"))
	record, tooLong, err := readRecord(br, 100)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !tooLong {
		t.Fatalf("expected tooLong for oversized record")
	}
	record, tooLong, err = readRecord(br, 100)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if tooLong || string(record) != "next" {
		t.Fatalf("record = %q tooLong=%v, want %q", record, tooLong, "next")
	}
}

func TestReadRecordReadError(t *testing.T) {
	br := newBufioReader(failReader{})
	_, _, err := readRecord(br, 10)
	if err == nil || err == io.EOF {
		t.Fatalf("err = %v, want a non-EOF read error", err)
	}
}

// ---- streamJSONL tests ----

func TestStreamJSONLEmptyInput(t *testing.T) {
	out, code, _ := runStream(t, "", "@", "stop", jsonlDefaultRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
}

func TestStreamJSONLSingleRecord(t *testing.T) {
	out, code, _ := runStream(t, "{\"a\":1}\n", "a", "stop", jsonlDefaultRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out != "1\n" {
		t.Fatalf("out = %q, want %q", out, "1\n")
	}
}

func TestStreamJSONLNullResult(t *testing.T) {
	out, code, _ := runStream(t, "{}\n", "missing", "stop", jsonlDefaultRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out != "null\n" {
		t.Fatalf("out = %q, want %q", out, "null\n")
	}
}

func TestStreamJSONLBlankLinesSkipped(t *testing.T) {
	out, code, _ := runStream(t, "\n   \n\t\n{\"a\":1}\n", "a", "stop", jsonlDefaultRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out != "1\n" {
		t.Fatalf("out = %q, want %q", out, "1\n")
	}
}

func TestStreamJSONLParseErrorStop(t *testing.T) {
	out, code, stderr := runStream(t, "{\"a\":1}\n{bad\n{\"a\":2}\n", "a", "stop", jsonlDefaultRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "1\n" {
		t.Fatalf("out = %q, want %q", out, "1\n")
	}
	if !strings.Contains(stderr, "line 2") || !strings.Contains(stderr, "parse error") {
		t.Fatalf("stderr = %q, want line 2 parse error", stderr)
	}
}

func TestStreamJSONLParseErrorSkip(t *testing.T) {
	out, code, stderr := runStream(t, "{\"a\":1}\n{bad\n{\"a\":2}\n", "a", "skip", jsonlDefaultRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("out = %q, want %q", out, "1\n2\n")
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("stderr = %q, want line 2", stderr)
	}
}

func TestStreamJSONLTrailingData(t *testing.T) {
	out, code, stderr := runStream(t, "{}{}\n", "@", "stop", jsonlDefaultRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(stderr, "line 1") || !strings.Contains(stderr, "parse error") {
		t.Fatalf("stderr = %q, want line 1 parse error", stderr)
	}
}

func TestStreamJSONLOverlongStop(t *testing.T) {
	out, code, stderr := runStream(t, "12\n345\n6\n", "@", "stop", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "12\n" {
		t.Fatalf("out = %q, want %q", out, "12\n")
	}
	if !strings.Contains(stderr, "line 2") || !strings.Contains(stderr, "record too long") {
		t.Fatalf("stderr = %q, want line 2 record too long", stderr)
	}
}

func TestStreamJSONLOverlongSkipRecovers(t *testing.T) {
	out, code, stderr := runStream(t, "12\n345\n6\n", "@", "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "12\n6\n" {
		t.Fatalf("out = %q, want %q", out, "12\n6\n")
	}
	if !strings.Contains(stderr, "line 2") || !strings.Contains(stderr, "record too long") {
		t.Fatalf("stderr = %q, want line 2 record too long", stderr)
	}
}

func TestStreamJSONLOverlongSkipRecoversAcrossFragments(t *testing.T) {
	long := strings.Repeat("x", jsonlBufferSize+1024)
	input := "12\n" + long + "\n6\n"
	out, code, _ := runStream(t, input, "@", "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "12\n6\n" {
		t.Fatalf("out = %q, want %q", out, "12\n6\n")
	}
}

func TestStreamJSONLCRLF(t *testing.T) {
	out, code, stderr := runStream(t, "12\r\n345\r\n6", "@", "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "12\n6\n" {
		t.Fatalf("out = %q, want %q", out, "12\n6\n")
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("stderr = %q, want line 2", stderr)
	}
}

func TestStreamJSONLEvaluationErrorStop(t *testing.T) {
	out, code, stderr := runStream(t, "42\n{\"a\":1}\n", "sort(@)", "stop", jsonlDefaultRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(stderr, "line 1") || !strings.Contains(stderr, "evaluation error") {
		t.Fatalf("stderr = %q, want line 1 evaluation error", stderr)
	}
}

func TestStreamJSONLEvaluationErrorSkip(t *testing.T) {
	out, code, _ := runStream(t, "42\n{\"a\":1}\n", "sort(@)", "skip", jsonlDefaultRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	// The second record is a valid object but sort(@) also fails on it.
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
}

func TestStreamJSONLReadError(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var buf bytes.Buffer
	var code int
	withStderrCapture(t, func() {
		code = streamJSONL(failReader{}, &buf, compiled, "skip", jsonlDefaultRecordBytes)
	})
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

func TestStreamJSONLWriteError(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var code int
	withStderrCapture(t, func() {
		code = streamJSONL(strings.NewReader("{\"a\":1}\n"), failWriter{}, compiled, "stop", jsonlDefaultRecordBytes)
	})
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

// ---- immediate output before EOF ----

func TestStreamJSONLOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	defer pr.Close()

	compiled := jmespath.MustCompile("name")
	var buf lockedBuffer
	done := make(chan int, 1)
	go func() {
		done <- streamJSONL(pr, &buf, compiled, "stop", jsonlDefaultRecordBytes)
	}()

	if _, err := pw.Write([]byte("{\"name\":\"Ada\"}\n")); err != nil {
		t.Fatalf("write first record: %v", err)
	}

	deadline := time.Now().Add(3 * time.Second)
	for !strings.Contains(buf.String(), "\"Ada\"") {
		if time.Now().After(deadline) {
			t.Fatalf("timed out waiting for first record output before EOF")
		}
		time.Sleep(time.Millisecond)
	}

	if _, err := pw.Write([]byte("{\"name\":\"Lin\"}\n")); err != nil {
		t.Fatalf("write second record: %v", err)
	}
	if err := pw.Close(); err != nil {
		t.Fatalf("close pipe: %v", err)
	}

	if code := <-done; code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if got, want := buf.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
}

// ---- runMain legacy mode regression ----

func TestRunMainLegacyBasic(t *testing.T) {
	out, code := runMainIsolated(t, "{\"foo\":\"bar\"}", "foo")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("out = %q, want %q", out, "\"bar\"\n")
	}
}

func TestRunMainLegacyCompact(t *testing.T) {
	out, code := runMainIsolated(t, "{\"a\":[1,2]}", "-c", "a")
	if code != 0 || out != "[1,2]\n" {
		t.Fatalf("code=%d out=%q, want 0 and %q", code, out, "[1,2]\n")
	}
}

func TestRunMainLegacyUnquoted(t *testing.T) {
	out, code := runMainIsolated(t, "{\"foo\":\"bar\"}", "-u", "foo")
	if code != 0 || out != "bar\n" {
		t.Fatalf("code=%d out=%q, want 0 and %q", code, out, "bar\n")
	}
}

func TestRunMainLegacyAst(t *testing.T) {
	out, code := runMainIsolated(t, "", "--ast", "foo")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if !strings.Contains(out, "ASTField") {
		t.Fatalf("out = %q, want AST output", out)
	}
}

func TestRunMainLegacyFilename(t *testing.T) {
	f, err := os.CreateTemp("", "jp-test-file-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(f.Name())
	if _, err := f.WriteString("{\"foo\":\"bar\"}"); err != nil {
		t.Fatal(err)
	}
	_ = f.Close()
	out, code := runMainIsolated(t, "", "-f", f.Name(), "foo")
	if code != 0 || out != "\"bar\"\n" {
		t.Fatalf("code=%d out=%q, want 0 and %q", code, out, "\"bar\"\n")
	}
}

func TestRunMainLegacyExprFile(t *testing.T) {
	f, err := os.CreateTemp("", "jp-test-expr-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(f.Name())
	if _, err := f.WriteString("foo.bar"); err != nil {
		t.Fatal(err)
	}
	_ = f.Close()
	out, code := runMainIsolated(t, "{\"foo\":{\"bar\":\"baz\"}}", "-e", f.Name())
	if code != 0 || out != "\"baz\"\n" {
		t.Fatalf("code=%d out=%q, want 0 and %q", code, out, "\"baz\"\n")
	}
}

func TestRunMainLegacyMissingArg(t *testing.T) {
	_, code := runMainIsolated(t, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainLegacyBadExpression(t *testing.T) {
	_, code := runMainIsolated(t, "{\"foo\":\"bar\"}", "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainLegacyInputParseError(t *testing.T) {
	_, code := runMainIsolated(t, "not json", "foo")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
}

func TestRunMainLegacyRejectsJSONLOptions(t *testing.T) {
	_, code := runMainIsolated(t, "{}", "--on-error=skip", "@")
	if code != 1 {
		t.Fatalf("on-error code = %d, want 1", code)
	}
	_, code = runMainIsolated(t, "{}", "--max-record-bytes=5", "@")
	if code != 1 {
		t.Fatalf("max-record-bytes code = %d, want 1", code)
	}
}

// ---- runMain jsonl mode ----

func TestRunMainJSONLBasic(t *testing.T) {
	out, code := runMainIsolated(t, "{\"a\":1}\n{\"a\":2}\n", "--jsonl", "a")
	if code != 0 || out != "1\n2\n" {
		t.Fatalf("code=%d out=%q, want 0 and %q", code, out, "1\n2\n")
	}
}

func TestRunMainJSONLAstConflict(t *testing.T) {
	_, code := runMainIsolated(t, "{}", "--jsonl", "--ast", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLUnquotedConflict(t *testing.T) {
	_, code := runMainIsolated(t, "{}", "--jsonl", "-u", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLUnquotedEnvConflict(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	_, code := runMainIsolated(t, "{}", "--jsonl", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLInvalidOnError(t *testing.T) {
	_, code := runMainIsolated(t, "{}", "--jsonl", "--on-error=bogus", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLInvalidMaxRecordBytesRange(t *testing.T) {
	_, code := runMainIsolated(t, "{}", "--jsonl", "--max-record-bytes=0", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLInvalidMaxRecordBytesNonInt(t *testing.T) {
	_, code := runMainIsolated(t, "{}", "--jsonl", "--max-record-bytes=abc", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLBadExpression(t *testing.T) {
	_, code := runMainIsolated(t, "{}", "--jsonl", "foo[")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLMissingInputFile(t *testing.T) {
	_, code := runMainIsolated(t, "", "--jsonl", "-f", "/nonexistent/jp-input.json", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainJSONLFilename(t *testing.T) {
	f, err := os.CreateTemp("", "jp-test-jsonl-file-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(f.Name())
	if _, err := f.WriteString("{\"a\":1}\n{\"a\":2}\n"); err != nil {
		t.Fatal(err)
	}
	_ = f.Close()
	out, code := runMainIsolated(t, "", "--jsonl", "-f", f.Name(), "a")
	if code != 0 || out != "1\n2\n" {
		t.Fatalf("code=%d out=%q, want 0 and %q", code, out, "1\n2\n")
	}
}

// ---- additional legacy error paths ----

func TestRunMainLegacyExprFileOpenError(t *testing.T) {
	_, code := runMainIsolated(t, "", "-e", "/nonexistent/expr")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainLegacyAstParseError(t *testing.T) {
	_, code := runMainIsolated(t, "", "--ast", "foo[")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainLegacyFilenameOpenError(t *testing.T) {
	_, code := runMainIsolated(t, "", "-f", "/nonexistent/jp-input.json", "@")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunMainLegacyEvaluationError(t *testing.T) {
	_, code := runMainIsolated(t, "42", "sort(@)")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

// ---- additional streamJSONL error paths ----

func TestStreamJSONLTrailingDataSkip(t *testing.T) {
	out, code, stderr := runStream(t, "{}{}\n{\"a\":1}\n", "@", "skip", jsonlDefaultRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "{\"a\":1}\n" {
		t.Fatalf("out = %q, want %q", out, "{\"a\":1}\n")
	}
	if !strings.Contains(stderr, "line 1") {
		t.Fatalf("stderr = %q, want line 1", stderr)
	}
}

type secondWriteFailer struct{ calls int }

func (w *secondWriteFailer) Write(p []byte) (int, error) {
	w.calls++
	if w.calls == 2 {
		return 0, errors.New("boom newline")
	}
	return len(p), nil
}

func TestStreamJSONLWriteNewlineError(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var code int
	withStderrCapture(t, func() {
		code = streamJSONL(strings.NewReader("{\"a\":1}\n"), &secondWriteFailer{}, compiled, "stop", jsonlDefaultRecordBytes)
	})
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

// ---- additional readRecord multi-fragment paths ----

func TestReadRecordAccumulateAcrossFragments(t *testing.T) {
	long := strings.Repeat("a", jsonlBufferSize+100)
	br := newBufioReader(strings.NewReader(long + "\n"))
	record, tooLong, err := readRecord(br, jsonlBufferSize+200)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if tooLong {
		t.Fatalf("expected not tooLong")
	}
	if string(record) != long {
		t.Fatalf("record length = %d, want %d", len(record), len(long))
	}
}

func TestReadRecordFinalLineAcrossFragmentsWithinLimit(t *testing.T) {
	long := strings.Repeat("b", jsonlBufferSize+100)
	br := newBufioReader(strings.NewReader(long))
	record, tooLong, err := readRecord(br, jsonlBufferSize+200)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if tooLong {
		t.Fatalf("expected not tooLong")
	}
	if string(record) != long {
		t.Fatalf("record length = %d, want %d", len(record), len(long))
	}
}

func TestReadRecordFinalLineAcrossFragmentsOverLimit(t *testing.T) {
	long := strings.Repeat("c", jsonlBufferSize+100)
	br := newBufioReader(strings.NewReader(long))
	_, tooLong, err := readRecord(br, 100)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !tooLong {
		t.Fatalf("expected tooLong")
	}
}
