package main

import (
	"bytes"
	"errors"
	"flag"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

func TestJSONLConstants(t *testing.T) {
	if defaultMaxRecordBytes != 10485776 {
		t.Fatalf("defaultMaxRecordBytes = %d, want 10485776", defaultMaxRecordBytes)
	}
	if maxRecordBytesLimit != 67108864 {
		t.Fatalf("maxRecordBytesLimit = %d, want 67108864", maxRecordBytesLimit)
	}
}

type jsonlRecord struct {
	content  string
	overlong bool
}

func readRecords(t *testing.T, input string, maxBytes int) []jsonlRecord {
	t.Helper()
	r := newJSONLReader(strings.NewReader(input))
	var out []jsonlRecord
	for {
		content, overlong, err := r.nextRecord(maxBytes)
		if err == io.EOF {
			return out
		}
		if err != nil {
			t.Fatalf("nextRecord error: %v", err)
		}
		out = append(out, jsonlRecord{content: string(content), overlong: overlong})
	}
}

func TestNextRecordDelimiters(t *testing.T) {
	// LF, CRLF and a final line without a trailing newline.
	got := readRecords(t, "a\nb\r\nc", 1024)
	want := []jsonlRecord{
		{content: "a"},
		{content: "b"},
		{content: "c"},
	}
	if len(got) != len(want) {
		t.Fatalf("got %d records %#v, want %#v", len(got), got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("record %d = %#v, want %#v", i, got[i], want[i])
		}
	}
}

func TestNextRecordCRLFStripped(t *testing.T) {
	got := readRecords(t, "{\"a\":1}\r\n{\"a\":2}\r\n", 1024)
	if len(got) != 2 || got[0].content != `{"a":1}` || got[1].content != `{"a":2}` {
		t.Fatalf("got %#v", got)
	}
	if got[0].overlong || got[1].overlong {
		t.Fatalf("unexpected overlong: %#v", got)
	}
}

func TestNextRecordBlankLineReturnedAsRecord(t *testing.T) {
	// Blank lines must be returned as separate (empty) records so that the
	// caller can advance the physical line number past them.
	got := readRecords(t, "a\n\n  \t\nb\n", 1024)
	if len(got) != 4 {
		t.Fatalf("got %d records, want 4: %#v", len(got), got)
	}
	if got[0].content != "a" || got[1].content != "" || got[2].content != "  \t" || got[3].content != "b" {
		t.Fatalf("got %#v", got)
	}
}

func TestNextRecordByteBoundary(t *testing.T) {
	// The delimiter is not counted: "abc" is exactly 3 bytes whether followed
	// by LF or CRLF.
	got := readRecords(t, "abc\n", 3)
	if len(got) != 1 || got[0].content != "abc" || got[0].overlong {
		t.Fatalf("got %#v, want single non-overlong record 'abc'", got)
	}
	got = readRecords(t, "abc\r\n", 3)
	if len(got) != 1 || got[0].content != "abc" || got[0].overlong {
		t.Fatalf("CRLF delimiter counted: got %#v", got)
	}
	// Exactly N bytes is allowed, N+1 bytes is overlong.
	got = readRecords(t, "abcd\n", 3)
	if len(got) != 1 || !got[0].overlong || got[0].content != "" {
		t.Fatalf("got %#v, want overlong record", got)
	}
}

func TestNextRecordInlineWhitespaceCounted(t *testing.T) {
	// Inline whitespace is part of the raw byte count.
	got := readRecords(t, "a b\n", 3)
	if len(got) != 1 || got[0].content != "a b" || got[0].overlong {
		t.Fatalf("got %#v, want 'a b' (3 bytes) non-overlong", got)
	}
	got = readRecords(t, "a b \n", 3)
	if len(got) != 1 || !got[0].overlong {
		t.Fatalf("got %#v, want overlong ('a b ' is 4 bytes)", got)
	}
}

func TestNextRecordLengthBeforeBlankCheck(t *testing.T) {
	// A whitespace-only line that exceeds the limit must be reported as
	// overlong, not silently treated as a blank line.
	got := readRecords(t, "     \n", 4)
	if len(got) != 1 || !got[0].overlong {
		t.Fatalf("got %#v, want overlong for 5-space line with limit 4", got)
	}
}

func TestNextRecordBoundedDiscard(t *testing.T) {
	// An overlong record is discarded and the following record is intact.
	long := strings.Repeat("x", 1<<20)
	got := readRecords(t, long+"\n{\"a\":2}\n", 16)
	if len(got) != 2 {
		t.Fatalf("got %d records, want 2", len(got))
	}
	if !got[0].overlong || got[0].content != "" {
		t.Fatalf("first record = %#v, want overlong with no content", got[0])
	}
	if got[1].overlong || got[1].content != `{"a":2}` {
		t.Fatalf("second record = %#v", got[1])
	}
}

func TestIsBlankLine(t *testing.T) {
	for _, s := range []string{"", " ", "\t", " \t \v\f", "\r"} {
		if !isBlankLine([]byte(s)) {
			t.Fatalf("isBlankLine(%q) = false, want true", s)
		}
	}
	for _, s := range []string{"a", " a", "a ", " \t x"} {
		if isBlankLine([]byte(s)) {
			t.Fatalf("isBlankLine(%q) = true, want false", s)
		}
	}
}

func runStream(t *testing.T, input, expr, onError string, maxBytes int) (int, string, string) {
	t.Helper()
	query := jmespath.MustCompile(expr)
	var stdout, stderr bytes.Buffer
	code := runJSONLStream(strings.NewReader(input), &stdout, &stderr, query, onError, maxBytes)
	return code, stdout.String(), stderr.String()
}

func TestRunJSONLStreamPhysicalLineNumbers(t *testing.T) {
	input := "{\"a\":1}\n\n  \t\nnot-json\n{\"a\":2}\n"
	code, stdout, stderr := runStream(t, input, "a", "stop", 10485776)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if stdout != "1\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "1\n")
	}
	// The bad record is physical line 4 (blank lines 2 and 3 are counted).
	if !strings.Contains(stderr, "line 4") || !strings.Contains(stderr, "invalid JSON") {
		t.Fatalf("stderr = %q, want physical line 4 and invalid JSON category", stderr)
	}
}

func TestRunJSONLStreamSkip(t *testing.T) {
	input := "{\"a\":1}\nnot-json\n{\"a\":3}\n"
	code, stdout, stderr := runStream(t, input, "a", "skip", 10485776)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "1\n3\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "1\n3\n")
	}
	if !strings.Contains(stderr, "line 2") || !strings.Contains(stderr, "invalid JSON") {
		t.Fatalf("stderr = %q, want line 2 invalid JSON", stderr)
	}
}

func TestRunJSONLStreamOverlongSkipBoundedDiscard(t *testing.T) {
	long := strings.Repeat("x", 1<<20)
	input := long + "\n{\"a\":2}\n"
	code, stdout, stderr := runStream(t, input, "a", "skip", 16)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "2\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "2\n")
	}
	if !strings.Contains(stderr, "line 1") || !strings.Contains(stderr, "record too long") {
		t.Fatalf("stderr = %q, want line 1 record too long", stderr)
	}
}

func TestRunJSONLStreamOverlongStop(t *testing.T) {
	code, stdout, stderr := runStream(t, "{\"a\":1}\n{\"a\":12345678901234567890}\n", "a", "stop", 16)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if stdout != "1\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "1\n")
	}
	if !strings.Contains(stderr, "line 2") || !strings.Contains(stderr, "record too long") {
		t.Fatalf("stderr = %q, want line 2 record too long", stderr)
	}
}

func TestRunJSONLStreamNullOutput(t *testing.T) {
	code, stdout, _ := runStream(t, "{\"a\":1}\n{\"b\":2}\n", "a", "stop", 10485776)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "1\nnull\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "1\nnull\n")
	}
}

func TestNextRecordTrailingCRAtEOF(t *testing.T) {
	// A trailing '\r' not followed by '\n' is record content, not a separator.
	got := readRecords(t, "abc\r", 4)
	if len(got) != 1 || got[0].content != "abc\r" || got[0].overlong {
		t.Fatalf("got %#v, want single record \"abc\\r\" non-overlong", got)
	}
	got = readRecords(t, "abcd\r", 4)
	if len(got) != 1 || !got[0].overlong {
		t.Fatalf("got %#v, want overlong for \"abcd\\r\" with limit 4", got)
	}
}

// ---------------------------------------------------------------------------
// Whole-process helpers: exercise runMain/runJSONL through a real cli.Context
// so that jp.go (the classic path and dispatch logic) is covered by unit tests.
// ---------------------------------------------------------------------------

func testFlags() []cli.Flag {
	return []cli.Flag{
		cli.BoolFlag{Name: "compact, c"},
		cli.StringFlag{Name: "filename, f"},
		cli.StringFlag{Name: "expr-file, e"},
		cli.BoolFlag{Name: "unquoted, u", EnvVar: "JP_UNQUOTED"},
		cli.BoolFlag{Name: "ast"},
		cli.BoolFlag{Name: "jsonl"},
		cli.StringFlag{Name: "on-error", Value: "stop"},
		cli.IntFlag{Name: "max-record-bytes", Value: defaultMaxRecordBytes},
	}
}

func buildTestContext(t *testing.T, args []string) *cli.Context {
	t.Helper()
	app := cli.NewApp()
	app.Flags = testFlags()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	set.SetOutput(io.Discard)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse %v: %v", args, err)
	}
	return cli.NewContext(app, set, nil)
}

// runMainTest runs runMain with the given argv and optional stdin content,
// capturing stdout/stderr. It returns the exit code and both streams.
func runMainTest(t *testing.T, args []string, stdin string) (code int, stdout, stderr string) {
	t.Helper()
	ctx := buildTestContext(t, args)

	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr
	defer func() { os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr }()

	if stdin != "" {
		r, w, err := os.Pipe()
		if err != nil {
			t.Fatal(err)
		}
		if _, err := w.WriteString(stdin); err != nil {
			t.Fatal(err)
		}
		w.Close()
		os.Stdin = r
	}

	rOut, wOut, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	rErr, wErr, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	os.Stdout, os.Stderr = wOut, wErr

	code = runMain(ctx)

	wOut.Close()
	wErr.Close()
	var bufOut, bufErr bytes.Buffer
	io.Copy(&bufOut, rOut)
	io.Copy(&bufErr, rErr)
	return code, bufOut.String(), bufErr.String()
}

func writeTemp(t *testing.T, name, content string) string {
	t.Helper()
	p := filepath.Join(t.TempDir(), name)
	if err := os.WriteFile(p, []byte(content), 0644); err != nil {
		t.Fatal(err)
	}
	return p
}

// silenceStderr redirects os.Stderr to devnull for the duration of a test that
// intentionally exercises an error diagnostic path.
func silenceStderr(t *testing.T) {
	t.Helper()
	old := os.Stderr
	devnull, err := os.OpenFile(os.DevNull, os.O_WRONLY, 0)
	if err != nil {
		t.Fatal(err)
	}
	os.Stderr = devnull
	t.Cleanup(func() {
		os.Stderr = old
		devnull.Close()
	})
}

func TestErrMsg(t *testing.T) {
	old := os.Stderr
	r, w, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	os.Stderr = w
	code := errMsg("boom %d", 42)
	w.Close()
	os.Stderr = old
	var buf bytes.Buffer
	io.Copy(&buf, r)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if buf.String() != "boom 42\n" {
		t.Fatalf("stderr = %q, want %q", buf.String(), "boom 42\n")
	}
}

func TestReadExpression(t *testing.T) {
	exprFile := writeTemp(t, "expr", "a\n")

	t.Run("positional", func(t *testing.T) {
		ctx := buildTestContext(t, []string{"a"})
		expr, code := readExpression(ctx)
		if code != 0 || expr != "a" {
			t.Fatalf("expr=%q code=%d, want %q/0", expr, code, "a")
		}
	})

	t.Run("expr-file", func(t *testing.T) {
		ctx := buildTestContext(t, []string{"--expr-file", exprFile})
		expr, code := readExpression(ctx)
		if code != 0 || expr != "a\n" {
			t.Fatalf("expr=%q code=%d, want %q/0", expr, code, "a\n")
		}
	})

	t.Run("missing", func(t *testing.T) {
		silenceStderr(t)
		ctx := buildTestContext(t, nil)
		_, code := readExpression(ctx)
		if code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})

	t.Run("expr-file-error", func(t *testing.T) {
		silenceStderr(t)
		ctx := buildTestContext(t, []string{"--expr-file", "/nonexistent/expr"})
		_, code := readExpression(ctx)
		if code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunMainClassicBasic(t *testing.T) {
	f := writeTemp(t, "in.json", `{"a":1}`)
	code, stdout, stderr := runMainTest(t, []string{"--filename", f, "a"}, "")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
	if stdout != "1\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "1\n")
	}
}

func TestRunMainClassicStdin(t *testing.T) {
	code, stdout, _ := runMainTest(t, []string{"a"}, `{"a":2}`)
	if code != 0 || stdout != "2\n" {
		t.Fatalf("code = %d, stdout = %q", code, stdout)
	}
}

func TestRunMainCompact(t *testing.T) {
	f := writeTemp(t, "in.json", `{"a":{"b":1}}`)
	code, stdout, _ := runMainTest(t, []string{"--compact", "--filename", f, "a"}, "")
	if code != 0 || stdout != "{\"b\":1}\n" {
		t.Fatalf("code = %d, stdout = %q", code, stdout)
	}
}

func TestRunMainUnquoted(t *testing.T) {
	f := writeTemp(t, "in.json", `{"a":"x"}`)
	code, stdout, _ := runMainTest(t, []string{"--unquoted", "--filename", f, "a"}, "")
	if code != 0 || stdout != "x\n" {
		t.Fatalf("code = %d, stdout = %q", code, stdout)
	}
}

func TestRunMainAst(t *testing.T) {
	code, stdout, _ := runMainTest(t, []string{"--ast", "a"}, "")
	if code != 0 || stdout == "" {
		t.Fatalf("code = %d, stdout = %q", code, stdout)
	}
}

func TestRunMainExprFile(t *testing.T) {
	expr := writeTemp(t, "expr", "a")
	f := writeTemp(t, "in.json", `{"a":1}`)
	code, stdout, _ := runMainTest(t, []string{"--expr-file", expr, "--filename", f}, "")
	if code != 0 || stdout != "1\n" {
		t.Fatalf("code = %d, stdout = %q", code, stdout)
	}
}

func TestRunMainSyntaxError(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"a["}, "{}")
	if code != 1 || !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunMainRuntimeError(t *testing.T) {
	f := writeTemp(t, "in.json", `1`)
	code, _, stderr := runMainTest(t, []string{"--filename", f, "length(@)"}, "")
	if code != 1 || !strings.Contains(stderr, "Error evaluating JMESPath expression") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunMainBadInputJSON(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"a"}, "not-json")
	if code != 2 || !strings.Contains(stderr, "Error parsing input json") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunMainMissingExpression(t *testing.T) {
	code, _, stderr := runMainTest(t, nil, "")
	if code != 1 || !strings.Contains(stderr, "Must provide at least one argument") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunMainNewOptionsRequireJSONL(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"--on-error=skip", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "--on-error may only be used with --jsonl") {
		t.Fatalf("on-error: code = %d, stderr = %q", code, stderr)
	}
	code, _, stderr = runMainTest(t, []string{"--max-record-bytes=16", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "--max-record-bytes may only be used with --jsonl") {
		t.Fatalf("max-record-bytes: code = %d, stderr = %q", code, stderr)
	}
}

func TestRunJSONLFileSuccess(t *testing.T) {
	f := writeTemp(t, "in.jsonl", "{\"a\":1}\n{\"a\":2}\n")
	code, stdout, _ := runMainTest(t, []string{"--jsonl", "--filename", f, "a"}, "")
	if code != 0 || stdout != "1\n2\n" {
		t.Fatalf("code = %d, stdout = %q", code, stdout)
	}
}

func TestRunJSONLStdinSuccess(t *testing.T) {
	code, stdout, _ := runMainTest(t, []string{"--jsonl", "a"}, "{\"a\":1}\n")
	if code != 0 || stdout != "1\n" {
		t.Fatalf("code = %d, stdout = %q", code, stdout)
	}
}

func TestRunJSONLFileOpenError(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"--jsonl", "--filename", "/nonexistent/in.jsonl", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "Error opening input file") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunJSONLAstConflict(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"--jsonl", "--ast", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "ast") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunJSONLUnquotedConflict(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"--jsonl", "--unquoted", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "unquoted") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunJSONLInvalidOnError(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"--jsonl", "--on-error=bogus", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "stop") || !strings.Contains(stderr, "skip") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

func TestRunJSONLInvalidMaxRecordBytes(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"--jsonl", "--max-record-bytes=0", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "between 1 and") {
		t.Fatalf("0: code = %d, stderr = %q", code, stderr)
	}
	code, _, stderr = runMainTest(t, []string{"--jsonl", "--max-record-bytes=67108865", "a"}, "")
	if code != 1 || !strings.Contains(stderr, "between 1 and") {
		t.Fatalf("67108865: code = %d, stderr = %q", code, stderr)
	}
}

func TestRunJSONLCompileError(t *testing.T) {
	code, _, stderr := runMainTest(t, []string{"--jsonl", "a["}, "")
	if code != 1 || !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("code = %d, stderr = %q", code, stderr)
	}
}

// ---------------------------------------------------------------------------
// Stream read/write failure and output-before-EOF coverage for runJSONLStream.
// ---------------------------------------------------------------------------

type errReader struct{}

func (errReader) Read([]byte) (int, error) { return 0, errors.New("read failed") }

type errWriter struct{}

func (errWriter) Write([]byte) (int, error) { return 0, errors.New("write failed") }

// failingNthWriter succeeds until the n-th Write call, then fails.
type failingNthWriter struct {
	n     int
	calls int
}

func (w *failingNthWriter) Write(p []byte) (int, error) {
	w.calls++
	if w.calls == w.n {
		return 0, errors.New("write failed")
	}
	return len(p), nil
}

func TestRunJSONLStreamReadError(t *testing.T) {
	query := jmespath.MustCompile("a")
	var stdout, stderr bytes.Buffer
	code := runJSONLStream(errReader{}, &stdout, &stderr, query, "stop", 10485776)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if stdout.Len() != 0 {
		t.Fatalf("stdout = %q, want empty", stdout.String())
	}
	if !strings.Contains(stderr.String(), "read error") || !strings.Contains(stderr.String(), "read failed") {
		t.Fatalf("stderr = %q, want read error diagnostic", stderr.String())
	}
}

func TestRunJSONLStreamWriteError(t *testing.T) {
	query := jmespath.MustCompile("a")
	var stderr bytes.Buffer
	code := runJSONLStream(strings.NewReader("{\"a\":1}\n"), errWriter{}, &stderr, query, "stop", 10485776)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if !strings.Contains(stderr.String(), "write failed") {
		t.Fatalf("stderr = %q, want write error diagnostic", stderr.String())
	}
}

func TestRunJSONLStreamNewlineWriteError(t *testing.T) {
	// The result write succeeds, the trailing newline write fails.
	query := jmespath.MustCompile("a")
	var stderr bytes.Buffer
	w := &failingNthWriter{n: 2}
	code := runJSONLStream(strings.NewReader("{\"a\":1}\n"), w, &stderr, query, "stop", 10485776)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if !strings.Contains(stderr.String(), "write failed") {
		t.Fatalf("stderr = %q, want write error diagnostic", stderr.String())
	}
}

// chanWriter forwards each Write to a channel so output can be observed from
// another goroutine without a data race.
type chanWriter struct{ ch chan string }

func (w chanWriter) Write(p []byte) (int, error) {
	w.ch <- string(p)
	return len(p), nil
}

func TestRunJSONLStreamOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	query := jmespath.MustCompile("a")
	ch := make(chan string, 8)
	var stderr bytes.Buffer
	codeCh := make(chan int, 1)
	go func() {
		codeCh <- runJSONLStream(pr, chanWriter{ch}, &stderr, query, "stop", 10485776)
	}()

	if _, err := pw.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatal(err)
	}

	// The pipe is still open (no EOF). A streaming implementation must emit the
	// record's result before it ever observes EOF.
	var parts []string
	deadline := time.After(2 * time.Second)
	for len(parts) < 2 {
		select {
		case p := <-ch:
			parts = append(parts, p)
		case <-deadline:
			t.Fatalf("no output before EOF; got %q", strings.Join(parts, ""))
		}
	}
	if got := strings.Join(parts, ""); got != "1\n" {
		t.Fatalf("output = %q, want %q", got, "1\n")
	}

	pw.Close()
	if code := <-codeCh; code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
}
