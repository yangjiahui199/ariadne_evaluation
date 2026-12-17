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

	"github.com/urfave/cli"
)

// newTestContext builds a cli.Context from the same flags the real app uses,
// so option resolution and validation can be exercised without shelling out.
func newTestContext(t *testing.T, args ...string) *cli.Context {
	t.Helper()
	app := newApp()
	set := flag.NewFlagSet("test", flag.ContinueOnError)
	set.SetOutput(io.Discard)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse args %q: %v", args, err)
	}
	normalizeTestFlags(app.Flags, set)
	return cli.NewContext(app, set, nil)
}

// normalizeTestFlags mirrors urfave/cli's normalizeFlags: when a flag has a
// comma-separated name such as "filename, f", a value given to any alias is
// copied to the other aliases. This lets short options behave in tests exactly
// as they do under the real app.
func normalizeTestFlags(flags []cli.Flag, set *flag.FlagSet) {
	visited := make(map[string]bool)
	set.Visit(func(f *flag.Flag) { visited[f.Name] = true })
	for _, f := range flags {
		parts := strings.Split(f.GetName(), ",")
		if len(parts) == 1 {
			continue
		}
		var ff *flag.Flag
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if visited[name] {
				ff = set.Lookup(name)
				break
			}
		}
		if ff == nil {
			continue
		}
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if !visited[name] {
				_ = set.Set(name, ff.Value.String())
			}
		}
	}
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

func (failingWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write failed")
}

type failingReader struct{}

func (failingReader) Read(p []byte) (int, error) {
	return 0, errors.New("read failed")
}

func streamConfig(expr string) jsonlConfig {
	return jsonlConfig{
		expression:     expr,
		onError:        "stop",
		maxRecordBytes: defaultMaxRecordBytes,
	}
}

func TestStripLineTerminator(t *testing.T) {
	cases := []struct {
		in, want string
	}{
		{"", ""},
		{"a", "a"},
		{"a\n", "a"},
		{"a\r\n", "a"},
		{"a\r", "a\r"}, // lone CR is not a terminator
		{"\n", ""},
		{"\r\n", ""},
	}
	for _, c := range cases {
		if got := string(stripLineTerminator([]byte(c.in))); got != c.want {
			t.Errorf("stripLineTerminator(%q) = %q, want %q", c.in, got, c.want)
		}
	}
}

func TestIsBlankLine(t *testing.T) {
	cases := []struct {
		in   string
		want bool
	}{
		{"", true},
		{"   ", true},
		{"\t\t", true},
		{" \t \r ", true},
		{"a", false},
		{" { ", false},
	}
	for _, c := range cases {
		if got := isBlankLine([]byte(c.in)); got != c.want {
			t.Errorf("isBlankLine(%q) = %v, want %v", c.in, got, c.want)
		}
	}
}

func TestDecodeRecord(t *testing.T) {
	var v interface{}

	if err := decodeRecord([]byte(`{"a":1}`), &v); err != nil {
		t.Fatalf("valid record: %v", err)
	}
	if err := decodeRecord([]byte(`{bad`), &v); err == nil {
		t.Fatalf("invalid record: expected error")
	}
	if err := decodeRecord([]byte(`{}{}`), &v); err == nil {
		t.Fatalf("multiple values: expected error")
	}
	if err := decodeRecord([]byte(`{}x`), &v); err == nil {
		t.Fatalf("trailing garbage: expected error")
	}
	if err := decodeRecord([]byte(`{} `), &v); err != nil {
		t.Fatalf("trailing whitespace should be allowed: %v", err)
	}
}

func TestReadRecordLine(t *testing.T) {
	cases := []struct {
		name       string
		input      string
		bufSize    int
		maxBytes   int
		wantRecord string
		wantOver   bool
		wantErrIs  error // compared with ==
	}{
		{"lf", "12\n", 16, 2, "12", false, nil},
		{"crlf", "12\r\n", 16, 2, "12", false, nil},
		{"no trailing newline", "12", 16, 2, "12", false, io.EOF},
		{"exactly limit", "12\n", 16, 2, "12", false, nil},
		{"one over limit in buffer", "123\n", 16, 2, "", true, nil},
		{"over limit no newline", "123", 16, 2, "", true, io.EOF},
		{"over limit across buffer", "12345678901234567890\n", 16, 8, "", true, nil},
		{"empty input", "", 16, 2, "", false, io.EOF},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			br := bufio.NewReaderSize(strings.NewReader(c.input), c.bufSize)
			record, over, err := readRecordLine(br, c.maxBytes)
			if string(record) != c.wantRecord {
				t.Errorf("record = %q, want %q", record, c.wantRecord)
			}
			if over != c.wantOver {
				t.Errorf("overLong = %v, want %v", over, c.wantOver)
			}
			if err != c.wantErrIs {
				t.Errorf("err = %v, want %v", err, c.wantErrIs)
			}
		})
	}
}

func TestRunJSONLStreamBasic(t *testing.T) {
	in := strings.NewReader("{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n")
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("name"), in, &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if errOut.String() != "" {
		t.Fatalf("unexpected stderr = %q", errOut.String())
	}
}

func TestRunJSONLStreamNullResult(t *testing.T) {
	in := strings.NewReader("{}\n")
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("missing"), in, &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d", code)
	}
	if got, want := out.String(), "null\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestRunJSONLStreamEmptyInput(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("name"), strings.NewReader(""), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d", code)
	}
	if out.String() != "" {
		t.Fatalf("stdout = %q, want empty", out.String())
	}
}

func TestRunJSONLStreamSkipBadLines(t *testing.T) {
	in := strings.NewReader("{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n")
	var out, errOut bytes.Buffer
	cfg := streamConfig("name")
	cfg.onError = "skip"
	code := runJSONLStream(cfg, in, &out, &errOut)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "parse error") {
		t.Fatalf("stderr = %q, want line 2 parse error", errOut.String())
	}
}

func TestRunJSONLStreamStopOnBadLine(t *testing.T) {
	in := strings.NewReader("{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n")
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("name"), in, &out, &errOut)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "\"Ada\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestRunJSONLStreamOverLongSkipThenRecover(t *testing.T) {
	in := strings.NewReader("12\r\n345\r\n6")
	var out, errOut bytes.Buffer
	cfg := streamConfig("@")
	cfg.onError = "skip"
	cfg.maxRecordBytes = 2
	code := runJSONLStream(cfg, in, &out, &errOut)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "12\n6\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want line 2 record too long", errOut.String())
	}
}

func TestRunJSONLStreamWhitespaceLinesSkipped(t *testing.T) {
	in := strings.NewReader(" \t \n\n1\n")
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("@"), in, &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestRunJSONLStreamMultipleValuesOnOneLine(t *testing.T) {
	in := strings.NewReader("{}{}\n")
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("@"), in, &out, &errOut)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if out.String() != "" {
		t.Fatalf("stdout = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "parse error") {
		t.Fatalf("stderr = %q, want line 1 parse error", errOut.String())
	}
}

func TestRunJSONLStreamEvaluationError(t *testing.T) {
	in := strings.NewReader("5\n1\n")
	var out, errOut bytes.Buffer
	cfg := streamConfig("sort(@)")
	cfg.onError = "skip"
	code := runJSONLStream(cfg, in, &out, &errOut)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "evaluation error") {
		t.Fatalf("stderr = %q, want line 1 evaluation error", errOut.String())
	}
}

func TestRunJSONLStreamCompileError(t *testing.T) {
	in := strings.NewReader("{}\n")
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("bax[expre]ssion"), in, &out, &errOut)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if out.String() != "" {
		t.Fatalf("stdout = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "SyntaxError") {
		t.Fatalf("stderr = %q, want SyntaxError", errOut.String())
	}
}

func TestRunJSONLStreamReadFailure(t *testing.T) {
	in := io.MultiReader(strings.NewReader("1\n"), failingReader{})
	var out, errOut bytes.Buffer
	code := runJSONLStream(streamConfig("@"), in, &out, &errOut)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3", code)
	}
	if got := out.String(); got != "1\n" {
		t.Fatalf("stdout = %q, want \"1\\n\" (prior results preserved)", got)
	}
}

func TestRunJSONLStreamWriteFailure(t *testing.T) {
	in := strings.NewReader("1\n")
	var errOut bytes.Buffer
	code := runJSONLStream(streamConfig("@"), in, failingWriter{}, &errOut)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3", code)
	}
}

func TestRunJSONLStreamOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	defer pr.Close()

	var out syncBuffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONLStream(streamConfig("name"), pr, &out, io.Discard)
	}()

	// Write the first record while stdin remains open and assert the result is
	// readable before EOF.
	if _, err := io.WriteString(pw, "{\"name\":\"Ada\"}\n"); err != nil {
		t.Fatalf("write: %v", err)
	}
	deadline := time.Now().Add(5 * time.Second)
	for out.String() == "" {
		if time.Now().After(deadline) {
			t.Fatal("no output produced before EOF")
		}
		time.Sleep(time.Millisecond)
	}
	if got := out.String(); got != "\"Ada\"\n" {
		t.Fatalf("output before EOF = %q, want %q", got, "\"Ada\"\n")
	}

	if _, err := io.WriteString(pw, "{\"name\":\"Lin\"}\n"); err != nil {
		t.Fatalf("write: %v", err)
	}
	if err := pw.Close(); err != nil {
		t.Fatalf("close: %v", err)
	}
	if code := <-done; code != 0 {
		t.Fatalf("exit code = %d", code)
	}
	if got, want := out.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("final stdout = %q, want %q", got, want)
	}
}

func TestRunJSONLOptionValidation(t *testing.T) {
	cases := []struct {
		name string
		args []string
		env  map[string]string
	}{
		{"ast conflict", []string{"--jsonl", "--ast", "foo"}, nil},
		{"unquoted conflict", []string{"--jsonl", "-u", "foo"}, nil},
		{"unquoted env conflict", []string{"--jsonl", "foo"}, map[string]string{"JP_UNQUOTED": "true"}},
		{"invalid on-error", []string{"--jsonl", "--on-error", "bogus", "foo"}, nil},
		{"max-record-bytes too small", []string{"--jsonl", "--max-record-bytes", "0", "foo"}, nil},
		{"max-record-bytes too large", []string{"--jsonl", "--max-record-bytes", "67108865", "foo"}, nil},
		{"missing expression", []string{"--jsonl"}, nil},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			for k, v := range c.env {
				t.Setenv(k, v)
			}
			ctx := newTestContext(t, c.args...)
			if code := runJSONL(ctx); code != 1 {
				t.Errorf("exit code = %d, want 1", code)
			}
		})
	}
}

func TestRunJSONLExprFileUnreadable(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "-e", "/nonexistent/expr", "ignored")
	if code := runJSONL(ctx); code != 1 {
		t.Errorf("exit code = %d, want 1", code)
	}
}

func TestRunJSONLInputFileUnopenable(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "-f", "/nonexistent/input", "foo")
	if code := runJSONL(ctx); code != 1 {
		t.Errorf("exit code = %d, want 1", code)
	}
}

// captureRunMain runs runMain with the given args and stdin, capturing the
// process streams. runMain reads os.Stdin/os.Stdout/os.Stderr directly, so
// they are redirected for the duration of the call.
func captureRunMain(t *testing.T, args []string, stdin string) (code int, stdout, stderr string) {
	t.Helper()

	oldStdin, oldStdout, oldStderr := os.Stdin, os.Stdout, os.Stderr
	restore := func() {
		os.Stdin, os.Stdout, os.Stderr = oldStdin, oldStdout, oldStderr
	}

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
		_, _ = io.WriteString(inW, stdin)
		_ = inW.Close()
	}()

	code = runMain(newTestContext(t, args...))
	restore()

	_ = inR.Close()
	_ = outW.Close()
	_ = errW.Close()
	_ = inW.Close()

	outBytes, _ := io.ReadAll(outR)
	errBytes, _ := io.ReadAll(errR)
	return code, string(outBytes), string(errBytes)
}

func TestLegacyBasicSearchStdin(t *testing.T) {
	code, stdout, stderr := captureRunMain(t, []string{"foo"}, `{"foo": [1, 2]}`)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if got, want := stdout, "[\n  1,\n  2\n]\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestLegacyCompact(t *testing.T) {
	code, stdout, _ := captureRunMain(t, []string{"-c", "foo"}, `{"foo": [1, 2]}`)
	if code != 0 {
		t.Fatalf("exit code = %d", code)
	}
	if got, want := stdout, "[1,2]\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestLegacyFileInput(t *testing.T) {
	f := writeTempFile(t, `{"foo": "bar"}`)
	code, stdout, stderr := captureRunMain(t, []string{"-f", f, "foo"}, "")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if got, want := stdout, "\"bar\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestLegacyExprFile(t *testing.T) {
	f := writeTempFile(t, "foo.bar")
	code, stdout, stderr := captureRunMain(t, []string{"-e", f}, `{"foo": {"bar": "baz"}}`)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if got, want := stdout, "\"baz\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestLegacyUnquoted(t *testing.T) {
	code, stdout, stderr := captureRunMain(t, []string{"-u", "foo"}, `{"foo": "bar"}`)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if got, want := stdout, "bar\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestLegacyAST(t *testing.T) {
	code, stdout, stderr := captureRunMain(t, []string{"--ast", "foo"}, "")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if !strings.Contains(stdout, "ASTField {\n  value: \"foo\"\n}") {
		t.Fatalf("stdout = %q, want ASTField output", stdout)
	}
}

func TestLegacyBadExpression(t *testing.T) {
	code, _, stderr := captureRunMain(t, []string{"bax[expre]ssion"}, `{"foo": "bar"}`)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("stderr = %q, want SyntaxError", stderr)
	}
}

func TestLegacyEvalError(t *testing.T) {
	code, _, stderr := captureRunMain(t, []string{"sort(@)"}, `5`)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Error evaluating JMESPath expression") {
		t.Fatalf("stderr = %q, want evaluation error", stderr)
	}
}

func TestLegacyInvalidInputJSON(t *testing.T) {
	code, _, stderr := captureRunMain(t, []string{"foo"}, `{bad`)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if !strings.Contains(stderr, "Error parsing input json") {
		t.Fatalf("stderr = %q, want parse error", stderr)
	}
}

func TestLegacyMissingArgument(t *testing.T) {
	code, _, _ := captureRunMain(t, nil, "")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
}

func TestLegacyExprFileUnreadable(t *testing.T) {
	code, _, stderr := captureRunMain(t, []string{"-e", "/nonexistent/expr"}, "")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Error opening expression file") {
		t.Fatalf("stderr = %q, want expression file error", stderr)
	}
}

func TestLegacyInputFileUnopenable(t *testing.T) {
	code, _, stderr := captureRunMain(t, []string{"-f", "/nonexistent/input", "foo"}, "")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Error opening input file") {
		t.Fatalf("stderr = %q, want input file error", stderr)
	}
}

func writeTempFile(t *testing.T, content string) string {
	t.Helper()
	f, err := os.CreateTemp(t.TempDir(), "jp-test-*")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := f.WriteString(content); err != nil {
		t.Fatal(err)
	}
	if err := f.Close(); err != nil {
		t.Fatal(err)
	}
	return f.Name()
}

func TestLegacyRejectsJSONLOnlyOptions(t *testing.T) {
	if code := runMain(newTestContext(t, "--on-error", "skip", "foo")); code != 1 {
		t.Errorf("--on-error without --jsonl: exit code = %d, want 1", code)
	}
	if code := runMain(newTestContext(t, "--max-record-bytes", "5", "foo")); code != 1 {
		t.Errorf("--max-record-bytes without --jsonl: exit code = %d, want 1", code)
	}
}
