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
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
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
	if code := runJSONL("foo", path, onErrorStop, defaultMaxRecordBytes, strings.NewReader(""), &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLFileNotFound(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("foo", filepath.Join(t.TempDir(), "missing.jsonl"), onErrorStop, defaultMaxRecordBytes, strings.NewReader(""), &out, &errOut)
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
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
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
			if code := runJSONL(tc.expr, "", onErrorStop, defaultMaxRecordBytes, strings.NewReader(tc.input), &out, &errOut); code != 0 {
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
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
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
	code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut)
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
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLLastLineNoNewline(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\n{\"foo\":2}")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	in := strings.NewReader("")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestJSONLBlankOnlyInput(t *testing.T) {
	in := strings.NewReader("\n\n   \n")
	var out, errOut bytes.Buffer
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
		t.Fatalf("runJSONL returned %d, stderr=%q", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestJSONLBadJSONNonZero(t *testing.T) {
	in := strings.NewReader("{\"foo\":1}\nnot json\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut)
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
	code := runJSONL("bax[expre]ssion", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut)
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
	if code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut); code != 0 {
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
	set.Int("max-record-bytes", defaultMaxRecordBytes, "")
	set.String("query-alias", "", "")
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
	code := runJSONL("foo", "", "bogus", defaultMaxRecordBytes, in, &out, &errOut)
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
	code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, in, &out, &errOut)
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
	code := runJSONL("foo", "", onErrorSkip, defaultMaxRecordBytes, in, &out, &errOut)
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
	code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, stopIn, &out, &errOut)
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
	code = runJSONL("foo", "", onErrorSkip, defaultMaxRecordBytes, skipIn, &out, &errOut)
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
	code := runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, stopIn, &out, &errOut)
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
	code = runJSONL("foo", "", onErrorSkip, defaultMaxRecordBytes, skipIn, &out, &errOut)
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
	code := runJSONL("length(@)", "", onErrorStop, defaultMaxRecordBytes, stopIn, &out, &errOut)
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
	code = runJSONL("length(@)", "", onErrorSkip, defaultMaxRecordBytes, skipIn, &out, &errOut)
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
	code := runJSONLStream(compiled, onErrorStop, defaultMaxRecordBytes, in, &out, &errOut)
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
	code := runJSONLStream(compiled, onErrorStop, defaultMaxRecordBytes, in, errorWriter{}, &errOut)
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
		done <- runJSONL("foo", "", onErrorStop, defaultMaxRecordBytes, pr, &out, &errOut)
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

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	// Exactly N bytes is allowed.
	var out, errOut bytes.Buffer
	if code := runJSONL("@", "", onErrorStop, 5, strings.NewReader("12345\n"), &out, &errOut); code != exitOK {
		t.Fatalf("exactly-N record: exit %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "12345\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}

	// N+1 bytes is a record error (stop).
	out.Reset()
	errOut.Reset()
	if code := runJSONL("@", "", onErrorStop, 5, strings.NewReader("123456\n"), &out, &errOut); code != exitRecord {
		t.Fatalf("N+1 record: exit %d, stderr=%q", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("expected error on line 1, got %q", errOut.String())
	}
	if !strings.Contains(errOut.String(), "exceeds 5 bytes") {
		t.Fatalf("expected over-size message, got %q", errOut.String())
	}
}

func TestJSONLMaxRecordBytesCRLF(t *testing.T) {
	// CRLF terminator is not counted: "12345\r\n" is a 5-byte record.
	var out, errOut bytes.Buffer
	if code := runJSONL("@", "", onErrorStop, 5, strings.NewReader("12345\r\n"), &out, &errOut); code != exitOK {
		t.Fatalf("CRLF exactly-N record: exit %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "12345\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}

	// "123456\r\n" is 6 bytes and must be rejected.
	out.Reset()
	errOut.Reset()
	if code := runJSONL("@", "", onErrorStop, 5, strings.NewReader("123456\r\n"), &out, &errOut); code != exitRecord {
		t.Fatalf("CRLF N+1 record: exit %d, stderr=%q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("expected error on line 1, got %q", errOut.String())
	}
}

func TestJSONLMaxRecordBytesBlankLine(t *testing.T) {
	// A blank line within the limit is still skipped with no output.
	var out, errOut bytes.Buffer
	if code := runJSONL("@", "", onErrorStop, 5, strings.NewReader("   \n"), &out, &errOut); code != exitOK {
		t.Fatalf("short blank line: exit %d, stderr=%q", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}

	// A blank line longer than the limit is a record error.
	out.Reset()
	errOut.Reset()
	if code := runJSONL("@", "", onErrorStop, 5, strings.NewReader("      \n"), &out, &errOut); code != exitRecord {
		t.Fatalf("over-long blank line: exit %d, stderr=%q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("expected error on line 1, got %q", errOut.String())
	}
}

func TestJSONLMaxRecordBytesStopKeepsPriorOutput(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("@", "", onErrorStop, 4, strings.NewReader("123\n12345\n456\n"), &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "123\n" {
		t.Fatalf("expected only first record output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("expected error on line 2, got %q", errOut.String())
	}
}

func TestJSONLMaxRecordBytesSkipRecovers(t *testing.T) {
	// Skip discards the over-long record and continues with the next one.
	var out, errOut bytes.Buffer
	code := runJSONL("@", "", onErrorSkip, 4, strings.NewReader("12345\n123\n"), &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "123\n" {
		t.Fatalf("expected only the later record output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("expected error on line 1, got %q", errOut.String())
	}

	// A much larger over-long record is discarded in bounded memory and the
	// following record is still found.
	out.Reset()
	errOut.Reset()
	big := strings.Repeat("x", 1000) + "\n123\n"
	code = runJSONL("@", "", onErrorSkip, 4, strings.NewReader(big), &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "123\n" {
		t.Fatalf("expected only the later record output, got %q", out.String())
	}
}

func TestJSONLMaxRecordBytesInvalidValue(t *testing.T) {
	for _, n := range []int{0, -1, maxMaxRecordBytes + 1} {
		var out, errOut bytes.Buffer
		code := runJSONL("@", "", onErrorStop, n, strings.NewReader("1\n"), &out, &errOut)
		if code != exitErr {
			t.Fatalf("n=%d: expected exit %d, got %d", n, exitErr, code)
		}
		if out.Len() != 0 {
			t.Fatalf("n=%d: expected no output, got %q", n, out.String())
		}
		if !strings.Contains(errOut.String(), "max-record-bytes") {
			t.Fatalf("n=%d: expected error mentioning --max-record-bytes, got %q", n, errOut.String())
		}
	}
}

func TestJSONLMaxRecordBytesValidBounds(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runJSONL("@", "", onErrorStop, 1, strings.NewReader("1\n"), &out, &errOut); code != exitOK {
		t.Fatalf("min bound: exit %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("min bound: unexpected output: %q", out.String())
	}

	out.Reset()
	errOut.Reset()
	if code := runJSONL("@", "", onErrorStop, maxMaxRecordBytes, strings.NewReader("1\n"), &out, &errOut); code != exitOK {
		t.Fatalf("max bound: exit %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("max bound: unexpected output: %q", out.String())
	}
}

func TestJSONLMaxRecordBytesDefaultBoundary(t *testing.T) {
	if defaultMaxRecordBytes != 1048576 {
		t.Fatalf("unexpected default max-record-bytes: %d", defaultMaxRecordBytes)
	}

	// Exactly 1048576 bytes is allowed.
	payload := "\"" + strings.Repeat("a", defaultMaxRecordBytes-2) + "\""
	var out, errOut bytes.Buffer
	if code := runJSONL("@", "", onErrorStop, defaultMaxRecordBytes, strings.NewReader(payload+"\n"), &out, &errOut); code != exitOK {
		t.Fatalf("default-size record: exit %d, stderr=%q", code, errOut.String())
	}

	// One byte more is a record error.
	out.Reset()
	errOut.Reset()
	over := "\"" + strings.Repeat("b", defaultMaxRecordBytes-1) + "\""
	if code := runJSONL("@", "", onErrorStop, defaultMaxRecordBytes, strings.NewReader(over+"\n"), &out, &errOut); code != exitRecord {
		t.Fatalf("default+1 record: exit %d, stderr=%q", code, errOut.String())
	}
}

func TestRunNonJSONLRejectsJSONLOnlyFlags(t *testing.T) {
	cases := [][]string{
		{"--on-error", "skip", "foo"},
		{"--max-record-bytes", "100", "foo"},
	}
	for _, args := range cases {
		ctx := newTestContext(t, args...)
		var out, errOut bytes.Buffer
		code := run(ctx, strings.NewReader("{\"foo\":1}"), &out, &errOut)
		if code != exitErr {
			t.Fatalf("args=%v: expected exit %d, got %d", args, exitErr, code)
		}
		if out.Len() != 0 {
			t.Fatalf("args=%v: expected no output, got %q", args, out.String())
		}
	}
}

func TestRunJSONLMaxRecordBytesFlag(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "--max-record-bytes", "4", "@")
	var out, errOut bytes.Buffer
	code := run(ctx, strings.NewReader("123\n12345\n"), &out, &errOut)
	if code != exitRecord {
		t.Fatalf("expected exit %d, got %d", exitRecord, code)
	}
	if out.String() != "123\n" {
		t.Fatalf("expected only first record output, got %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("expected error on line 2, got %q", errOut.String())
	}
}

func TestRunJSONLMaxRecordBytesInvalidValue(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "--max-record-bytes", "0", "@")
	var out, errOut bytes.Buffer
	code := run(ctx, strings.NewReader("1\n"), &out, &errOut)
	if code != exitErr {
		t.Fatalf("expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestRunJSONLPositionalExpression(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n"), &out, &errOut); code != exitOK {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestRunJSONLExprFileExpression(t *testing.T) {
	dir := t.TempDir()
	exprPath := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprPath, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--jsonl", "--expr-file", exprPath)
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n"), &out, &errOut); code != exitOK {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestRunJSONLBothExpressionEntries(t *testing.T) {
	dir := t.TempDir()
	exprPath := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprPath, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--jsonl", "--expr-file", exprPath, "foo.bar")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\":1}\n"), &out, &errOut); code != exitErr {
		t.Fatalf("expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestRunJSONLWithAST(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "--ast", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader(""), &out, &errOut); code != exitErr {
		t.Fatalf("expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestRunJSONLWithUnquoted(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "--unquoted", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\":\"bar\"}\n"), &out, &errOut); code != exitErr {
		t.Fatalf("expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestRunJSONLExpressionSyntaxError(t *testing.T) {
	ctx := newTestContext(t, "--jsonl", "bax[expre]ssion")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\":1}\n"), &out, &errOut); code != exitErr {
		t.Fatalf("expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestRunJSONLUnquotedFalse(t *testing.T) {
	// --unquoted=false is not "enabled", so it must not trigger the
	// --unquoted + --jsonl usage error.
	ctx := newTestContext(t, "--jsonl", "--unquoted=false", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\":\"bar\"}\n"), &out, &errOut); code != exitOK {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "\"bar\"\n" {
		t.Fatalf("expected compact quoted output, got %q", out.String())
	}
}

func TestRunSingleExprFileWinsOverPositional(t *testing.T) {
	// Old (non-JSONL) behavior: -e/--expr-file still takes precedence over a
	// positional expression when both are present.
	dir := t.TempDir()
	exprPath := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprPath, []byte("foo.bar"), 0644); err != nil {
		t.Fatal(err)
	}

	ctx := newTestContext(t, "--expr-file", exprPath, "ignored")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{\"foo\": {\"bar\": \"baz\"}}"), &out, &errOut); code != exitOK {
		t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
	}
	if out.String() != "\"baz\"\n" {
		t.Fatalf("expected expr-file result, got %q", out.String())
	}
}

func TestRunJSONLQueryAliasMappings(t *testing.T) {
	cases := []struct {
		name  string
		alias string
		input string
		want  string
	}{
		{
			name:  "alias_k037",
			alias: "alias_k037",
			input: `{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":"v037"}}}` + "\n",
			want:  `"v037"` + "\n",
		},
		{
			name:  "alias_k081",
			alias: "alias_k081",
			input: `{"record":{"payload":{"f_c8720bffcec25512f88bd5f401cb0ed0":"v081"}}}` + "\n",
			want:  `"v081"` + "\n",
		},
		{
			name:  "alias_k109",
			alias: "alias_k109",
			input: `{"record":{"payload":{"f_969998fa68ffb5e4c030958b7bf68743":"v109"}}}` + "\n",
			want:  `"v109"` + "\n",
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			ctx := newTestContext(t, "--jsonl", "--query-alias", tc.alias)
			var out, errOut bytes.Buffer
			if code := run(ctx, strings.NewReader(tc.input), &out, &errOut); code != exitOK {
				t.Fatalf("run returned %d, stderr=%q", code, errOut.String())
			}
			if out.String() != tc.want {
				t.Fatalf("unexpected output: %q, want %q", out.String(), tc.want)
			}
		})
	}
}

func TestRunJSONLQueryAliasUnknown(t *testing.T) {
	// alias_k001 and alias_k002 appear in the legacy table but are not among the
	// three supported aliases, so they must be rejected as unknown.
	for _, alias := range []string{"alias_k001", "alias_k002", "bogus"} {
		ctx := newTestContext(t, "--jsonl", "--query-alias", alias)
		var out, errOut bytes.Buffer
		if code := run(ctx, strings.NewReader("{}\n"), &out, &errOut); code != exitErr {
			t.Fatalf("alias=%s: expected exit %d, got %d", alias, exitErr, code)
		}
		if out.Len() != 0 {
			t.Fatalf("alias=%s: expected no output, got %q", alias, out.String())
		}
		if !strings.Contains(errOut.String(), "unknown query alias") {
			t.Fatalf("alias=%s: expected unknown-alias message, got %q", alias, errOut.String())
		}
	}
}

func TestRunJSONLQueryAliasMutuallyExclusive(t *testing.T) {
	// --query-alias conflicts with a positional expression.
	ctx := newTestContext(t, "--jsonl", "--query-alias", "alias_k037", "foo")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{}\n"), &out, &errOut); code != exitErr {
		t.Fatalf("positional: expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("positional: expected no output, got %q", out.String())
	}

	// --query-alias conflicts with -e/--expr-file.
	dir := t.TempDir()
	exprPath := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprPath, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}
	ctx = newTestContext(t, "--jsonl", "--query-alias", "alias_k037", "--expr-file", exprPath)
	out.Reset()
	errOut.Reset()
	if code := run(ctx, strings.NewReader("{}\n"), &out, &errOut); code != exitErr {
		t.Fatalf("expr-file: expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expr-file: expected no output, got %q", out.String())
	}
}

func TestRunNonJSONLQueryAlias(t *testing.T) {
	ctx := newTestContext(t, "--query-alias", "alias_k037")
	var out, errOut bytes.Buffer
	if code := run(ctx, strings.NewReader("{}"), &out, &errOut); code != exitErr {
		t.Fatalf("expected exit %d, got %d", exitErr, code)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}
