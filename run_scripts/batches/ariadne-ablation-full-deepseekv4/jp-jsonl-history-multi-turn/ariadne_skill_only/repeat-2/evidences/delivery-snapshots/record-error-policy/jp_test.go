package main

import (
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

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// syncBuffer is a goroutine-safe bytes.Buffer used to observe output written
// from a background goroutine without introducing data races.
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

// errorReader returns its buffered data first and then a fixed error.
type errorReader struct {
	data []byte
	err  error
}

func (r *errorReader) Read(p []byte) (int, error) {
	if len(r.data) > 0 {
		n := copy(p, r.data)
		r.data = r.data[n:]
		return n, nil
	}
	return 0, r.err
}

// errorWriter fails every write.
type errorWriter struct{}

func (errorWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write failed")
}

func TestJSONLStdin(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n{\"foo\":3}\n")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n3\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLFile(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(path, []byte("{\"foo\":1}\n{\"foo\":2}\n"), 0644); err != nil {
		t.Fatal(err)
	}

	var out, errOut bytes.Buffer
	if code := runJSONL("foo", path, onErrorStop, strings.NewReader(""), &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLFileNotFound(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("foo", filepath.Join(t.TempDir(), "missing.jsonl"), onErrorStop, strings.NewReader(""), &out, &errOut)
	if code == 0 {
		t.Fatal("expected non-zero exit for missing file")
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestJSONLCompactOutput(t *testing.T) {
	in := strings.NewReader("{\"foo\": {\"bar\": [1, 2]}}\n")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "{\"bar\":[1,2]}\n" {
		t.Fatalf("unexpected compact output: %q", out.String())
	}
}

func TestJSONLNull(t *testing.T) {
	cases := []struct {
		name  string
		input string
		expr  string
		want  string
	}{
		{"missing key", "{}\n", "foo", "null\n"},
		{"literal null", "null\n", "@", "null\n"},
		{"null element", "[null]\n", "[0]", "null\n"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var out, errOut bytes.Buffer
			if code := runJSONL(tc.expr, "", onErrorStop, strings.NewReader(tc.input), &out, &errOut); code != 0 {
				t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
			}
			if out.String() != tc.want {
				t.Fatalf("unexpected output: %q, want %q", out.String(), tc.want)
			}
		})
	}
}

func TestJSONLBlankLinesSkippedInOutput(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\n\n   \n{\"foo\":2}\n")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLBlankLinesCountPhysicalLineNumber(t *testing.T) {
	// The blank line is a real input line, so the malformed record below is on
	// physical line 3 even though only two records precede it.
	in := strings.NewReader("{\"foo\":1}\n\nnot json\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", onErrorStop, in, &out, &errOut)
	if code == 0 {
		t.Fatal("expected non-zero exit for bad JSON")
	}
	if !strings.Contains(errOut.String(), "line 3") {
		t.Fatalf("expected error to reference physical line 3, got %q", errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("expected first record output before failure, got %q", out.String())
	}
}

func TestJSONLCRLF(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\r\n{\"foo\":2}\r\n")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLLastLineNoNewline(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\n{\"foo\":2}")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	in := strings.NewReader("")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestJSONLBlankOnlyInput(t *testing.T) {
	in := strings.NewReader("\n\n   \n")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestJSONLBadJSONNonZero(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\nnot json\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", onErrorStop, in, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d for bad JSON, got %d", exitRecord, code)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("expected error to reference physical line 2, got %q", errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("expected first record output before failure, got %q", out.String())
	}
}

func TestJSONLBadExpressionNonZero(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("bax[expre]ssion", "", onErrorStop, in, &out, &errOut)
	if code == 0 {
		t.Fatal("expected non-zero exit for bad expression")
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestJSONLCompilesExpressionOnce(t *testing.T) {
	original := compile
	defer func() { compile = original }()

	compiles := 0
	compile = func(expression string) (*jmespath.JMESPath, error) {
		compiles++
		return jmespath.Compile(expression)
	}

	in := strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n{\"foo\":3}\n")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if compiles != 1 {
		t.Fatalf("expected JMESPath expression compiled once, got %d", compiles)
	}
	if out.String() != "1\n2\n3\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

// newTestContext builds a cli.Context backed by a flag.FlagSet so the full
// run path (flag wiring included) can be exercised in unit tests.
func newTestContext(t *testing.T, args ...string) *cli.Context {
	t.Helper()
	set := flag.NewFlagSet("test", flag.ContinueOnError)
	set.String("filename", "", "")
	set.String("expr-file", "", "")
	set.Bool("compact", false, "")
	set.Bool("unquoted", false, "")
	set.Bool("ast", false, "")
	set.Bool("jsonl", false, "")
	set.String("on-error", "stop", "")
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse flags: %v", err)
	}
	return cli.NewContext(cli.NewApp(), set, nil)
}

func TestRunJSONLFlagWithFile(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(path, []byte("{\"foo\":1}\n{\"foo\":2}\n"), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--jsonl", "--filename", path, "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader(""), &out, &errOut); code != 0 {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestRunJSONLFlagWithStdin(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n"), &out, &errOut); code != 0 {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestRunSinglePreserved(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "input.json")
	if err := os.WriteFile(path, []byte("{\"foo\": {\"bar\": \"baz\"}}"), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--filename", path, "foo.bar")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader(""), &out, &errOut); code != 0 {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "\"baz\"\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestRunSingleUnquoted(t *testing.T) {
	ctx := newTestContext(t, "--unquoted", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\": \"bar\"}"), &out, &errOut); code != 0 {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "bar\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestRunAST(t *testing.T) {
	ctx := newTestContext(t, "--ast", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader(""), &out, &errOut); code != 0 {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if !strings.Contains(out.String(), "ASTField") {
		t.Fatalf("expected AST output, got %q", out.String())
	}
}

func TestJSONLOnErrorInvalidValue(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", "bogus", in, &out, &errOut)
	if code != exitErr {
		t.Fatalf("expected exit %d for invalid --on-error, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "on-error") {
		t.Fatalf("expected error mentioning --on-error, got %q", errOut.String())
	}
}

func TestJSONLOnErrorStopBadJSON(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\nnot json\n{\"foo\":3}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", onErrorStop, in, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "1\n" {
		t.Fatalf("expected only first record output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("expected error on line 2, got %q", errOut.String())
	}
}

func TestJSONLOnErrorSkipBadJSON(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\nnot json\n{\"foo\":3}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", onErrorSkip, in, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "1\n3\n" {
		t.Fatalf("expected records before and after error, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("expected error on line 2, got %q", errOut.String())
	}
}

func TestJSONLOnErrorMultipleValues(t *testing.T) {
	stopIn := strings.NewReader("{\"foo\":1} {\"foo\":2}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", onErrorStop, stopIn, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "multiple JSON values") {
		t.Fatalf("expected multiple-values message, got %q", errOut.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("expected error on line 1, got %q", errOut.String())
	}

	skipIn := strings.NewReader("{\"foo\":1} {\"foo\":2}\n{\"foo\":3}\n")
	out.Reset()
	errOut.Reset()
	code = runJSONL("foo", "", onErrorSkip, skipIn, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "3\n" {
		t.Fatalf("expected only the later record output, got %q", out.String())
	}
}

func TestJSONLOnErrorTrailingGarbage(t *testing.T) {
	stopIn := strings.NewReader("{\"foo\":1} garbage\n{\"foo\":3}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", onErrorStop, stopIn, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "trailing garbage") {
		t.Fatalf("expected trailing-garbage message, got %q", errOut.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("expected error on line 1, got %q", errOut.String())
	}

	skipIn := strings.NewReader("{\"foo\":1} garbage\n{\"foo\":3}\n")
	out.Reset()
	errOut.Reset()
	code = runJSONL("foo", "", onErrorSkip, skipIn, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "3\n" {
		t.Fatalf("expected only the later record output, got %q", out.String())
	}
}

func TestJSONLOnErrorEvaluationError(t *testing.T) {
	// length(@) fails on a JSON number (42) but succeeds on a string.
	stopIn := strings.NewReader("42\n\"hello\"\n")
	var out, errOut bytes.Buffer
	code := runJSONL("length(@)", "", onErrorStop, stopIn, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "evaluating JMESPath expression") {
		t.Fatalf("expected evaluation-error message, got %q", errOut.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("expected error on line 1, got %q", errOut.String())
	}

	skipIn := strings.NewReader("42\n\"hello\"\n")
	out.Reset()
	errOut.Reset()
	code = runJSONL("length(@)", "", onErrorSkip, skipIn, &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "5\n" {
		t.Fatalf("expected the later record output, got %q", out.String())
	}
}

func TestJSONLStreamReadError(t *testing.T) {
	compiled := jmespath.MustCompile("foo")
	in := &errorReader{
		data: []byte("{\"foo\":1}\n"),
		err:  errors.New("read failed"),
	}
	var out, errOut bytes.Buffer
	code := runJSONLStream(compiled, onErrorStop, in, &out, &errOut)
	if code != exitStream {
		t.Fatalf("expected exit %d for stream read error, got %d", exitStream, code)
	}
	if out.String() != "1\n" {
		t.Fatalf("expected first record output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "reading input") {
		t.Fatalf("expected read error message, got %q", errOut.String())
	}
}

func TestJSONLStreamWriteError(t *testing.T) {
	compiled := jmespath.MustCompile("foo")
	in := strings.NewReader("{\"foo\":1}\n")
	var errOut bytes.Buffer
	code := runJSONLStream(compiled, onErrorStop, in, errorWriter{}, &errOut)
	if code != exitStream {
		t.Fatalf("expected exit %d for stream write error, got %d", exitStream, code)
	}
	if !strings.Contains(errOut.String(), "writing output") {
		t.Fatalf("expected write error message, got %q", errOut.String())
	}
}

func TestRunJSONLOnErrorDefaultStop(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "foo")
	var out, errOut bytes.Buffer
	code := run(ctx, strings.NewReader("{\"foo\":1}\nnot json\n{\"foo\":3}\n"), &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected default stop to exit %d, got %d", exitRecord, code)
	}
	if out.String() != "1\n" {
		t.Fatalf("expected only first record output, got %q", out.String())
	}
}

func TestRunJSONLOnErrorSkip(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "--on-error", "skip", "foo")
	var out, errOut bytes.Buffer
	code := run(ctx, strings.NewReader("{\"foo\":1}\nnot json\n{\"foo\":3}\n"), &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "1\n3\n" {
		t.Fatalf("expected records before and after error, got %q", out.String())
	}
}

func TestRunJSONLOnErrorInvalidValue(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "--on-error", "bogus", "foo")
	var out, errOut bytes.Buffer
	code := run(ctx, strings.NewReader("{\"foo\":1}\n"), &out, &errOut)
	if code != exitErr {
		t.Fatalf("expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestRunJSONLStreamsOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	defer pw.Close()

	var out, errOut syncBuffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONL("foo", "", onErrorStop, pr, &out, &errOut)
	}()

	if _, err := pw.Write([]byte("{\"foo\":\"a\"}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}

	// The first record must be emitted while stdin is still open (before EOF).
	deadline := time.Now().Add(5 * time.Second)
	for {
		if out.String() == "\"a\"\n" {
			break
		}
		if time.Now().After(deadline) {
			t.Fatalf("first record was not emitted before EOF; output=%q", out.String())
		}
		time.Sleep(time.Millisecond)
	}

	if _, err := pw.Write([]byte("{\"foo\":\"b\"}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	if err := pw.Close(); err != nil {
		t.Fatalf("close: %v", err)
	}

	code := <-done
	if code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "\"a\"\n\"b\"\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}
