package main

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"io"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// newContext builds a cli.Context from args, mirroring the flag parsing and
// short/long alias normalization that cli.App.Run performs internally.
func newContext(t *testing.T, args []string) *cli.Context {
	t.Helper()
	app := newApp()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	set.SetOutput(io.Discard)
	for _, fl := range app.Flags {
		fl.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("flag parse %v: %v", args, err)
	}
	normalizeAliases(app.Flags, set)
	return cli.NewContext(app, set, nil)
}

// normalizeAliases copies a set short flag's value to its long alias (or vice
// versa), matching cli's normalizeFlags behavior for flags declared as
// "long, short".
func normalizeAliases(flags []cli.Flag, set *flag.FlagSet) {
	visited := map[string]bool{}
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
				if ff == nil {
					ff = set.Lookup(name)
				}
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

// runMainWithArgs builds a cli.Context from args and runs runMain with
// injectable stdin/stdout/stderr. It returns the exit code and the captured
// stdout/stderr text.
func runMainWithArgs(t *testing.T, stdin string, args ...string) (int, string, string) {
	t.Helper()
	c := newContext(t, args)

	oldIn, oldOut, oldErr := stdinStream, stdoutStream, stderrStream
	var outBuf, errBuf bytes.Buffer
	stdinStream = strings.NewReader(stdin)
	stdoutStream = &outBuf
	stderrStream = &errBuf
	defer func() {
		stdinStream, stdoutStream, stderrStream = oldIn, oldOut, oldErr
	}()

	code := runMain(c)
	return code, outBuf.String(), errBuf.String()
}

func newLineReader(s string, size int) *bufio.Reader {
	return bufio.NewReaderSize(strings.NewReader(s), size)
}

func TestReadPhysicalLineLF(t *testing.T) {
	br := newLineReader("foo\nbar\n", 4096)
	data, tooLong, eof, err := readPhysicalLine(br, 10)
	if err != nil || eof || tooLong {
		t.Fatalf("unexpected: data=%q tooLong=%v eof=%v err=%v", data, tooLong, eof, err)
	}
	if string(data) != "foo" {
		t.Fatalf("got %q, want %q", data, "foo")
	}
}

func TestReadPhysicalLineCRLF(t *testing.T) {
	br := newLineReader("foo\r\nbar\r\n", 4096)
	data, tooLong, eof, err := readPhysicalLine(br, 10)
	if err != nil || eof || tooLong || string(data) != "foo" {
		t.Fatalf("unexpected: data=%q tooLong=%v eof=%v err=%v", data, tooLong, eof, err)
	}
}

func TestReadPhysicalLineNoTrailingNewline(t *testing.T) {
	br := newLineReader("foo", 4096)
	data, tooLong, eof, err := readPhysicalLine(br, 10)
	if err != nil || eof || tooLong || string(data) != "foo" {
		t.Fatalf("unexpected: data=%q tooLong=%v eof=%v err=%v", data, tooLong, eof, err)
	}
	_, _, eof, _ = readPhysicalLine(br, 10)
	if !eof {
		t.Fatalf("expected clean EOF")
	}
}

func TestReadPhysicalLineOverlong(t *testing.T) {
	br := newLineReader("12345\n", 4096)
	data, tooLong, _, err := readPhysicalLine(br, 3)
	if err != nil || !tooLong || data != nil {
		t.Fatalf("unexpected: data=%q tooLong=%v err=%v", data, tooLong, err)
	}
}

func TestReadPhysicalLineExactLimit(t *testing.T) {
	br := newLineReader("12\n", 4096)
	data, tooLong, _, err := readPhysicalLine(br, 2)
	if err != nil || tooLong || string(data) != "12" {
		t.Fatalf("unexpected: data=%q tooLong=%v err=%v", data, tooLong, err)
	}
}

func TestReadPhysicalLineExactLimitCRLF(t *testing.T) {
	br := newLineReader("12\r\n", 4096)
	data, tooLong, _, err := readPhysicalLine(br, 2)
	if err != nil || tooLong || string(data) != "12" {
		t.Fatalf("unexpected: data=%q tooLong=%v err=%v", data, tooLong, err)
	}
}

func TestReadPhysicalLineBoundarySplitCRLF(t *testing.T) {
	// Tiny buffer forces the CRLF terminator to straddle read boundaries.
	br := newLineReader("12\r\n", 2)
	data, tooLong, _, err := readPhysicalLine(br, 2)
	if err != nil || tooLong || string(data) != "12" {
		t.Fatalf("unexpected: data=%q tooLong=%v err=%v", data, tooLong, err)
	}
}

func TestReadPhysicalLineReadError(t *testing.T) {
	br := bufio.NewReaderSize(&errReader{err: errors.New("boom")}, 4096)
	_, _, _, err := readPhysicalLine(br, 10)
	if err == nil {
		t.Fatalf("expected read error")
	}
}

type errReader struct{ err error }

func (r *errReader) Read([]byte) (int, error) { return 0, r.err }

func TestIsBlankLine(t *testing.T) {
	cases := map[string]bool{
		"":          true,
		"   ":       true,
		"\t \r\n":   true,
		"  {}  ":    false,
		"a":         false,
		" \t x \t ": false,
	}
	for in, want := range cases {
		if got := isBlankLine([]byte(in)); got != want {
			t.Fatalf("isBlankLine(%q) = %v, want %v", in, got, want)
		}
	}
}

func TestParseSingleJSON(t *testing.T) {
	var v interface{}
	if err := parseSingleJSON([]byte(`{"a":1}`), &v); err != nil {
		t.Fatalf("valid JSON rejected: %v", err)
	}
	if err := parseSingleJSON([]byte(`{bad`), &v); err == nil {
		t.Fatalf("invalid JSON accepted")
	}
	if err := parseSingleJSON([]byte(`{}{}`), &v); err == nil {
		t.Fatalf("trailing data accepted")
	}
	if err := parseSingleJSON([]byte(`1 2`), &v); err == nil {
		t.Fatalf("two values accepted")
	}
	if err := parseSingleJSON([]byte(`{"a":1}   `), &v); err != nil {
		t.Fatalf("trailing whitespace rejected: %v", err)
	}
}

func compiledOrFatal(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	return compiled
}

func runStream(compiled *jmespath.JMESPath, opts jsonlOptions, in string, out io.Writer) int {
	return runJSONLStream(compiled, opts, strings.NewReader(in), out, io.Discard)
}

func TestJSONLStreamBasic(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "stop", maxRecordBytes: 100}, "1\n2\n3\n", &out)
	if code != 0 {
		t.Fatalf("exit code %d", code)
	}
	if got := out.String(); got != "1\n2\n3\n" {
		t.Fatalf("output %q", got)
	}
}

func TestJSONLStreamNullResult(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "missing"),
		jsonlOptions{onError: "stop", maxRecordBytes: 100}, "{}\n", &out)
	if code != 0 || out.String() != "null\n" {
		t.Fatalf("code=%d output=%q", code, out.String())
	}
}

func TestJSONLStreamEmptyInput(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "stop", maxRecordBytes: 100}, "", &out)
	if code != 0 {
		t.Fatalf("exit code %d", code)
	}
}

func TestJSONLStreamStopOnBad(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "stop", maxRecordBytes: 100}, "1\n{bad\n3\n", &out)
	if code != 2 {
		t.Fatalf("exit code %d", code)
	}
	if out.String() != "1\n" {
		t.Fatalf("output %q", out.String())
	}
}

func TestJSONLStreamSkipOnBad(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "skip", maxRecordBytes: 100}, "1\n{bad\n3\n", &out)
	if code != 2 {
		t.Fatalf("exit code %d", code)
	}
	if out.String() != "1\n3\n" {
		t.Fatalf("output %q", out.String())
	}
}

func TestJSONLStreamOverlongSkipRecovery(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "skip", maxRecordBytes: 2}, "12\n345\n6\n", &out)
	if code != 2 {
		t.Fatalf("exit code %d", code)
	}
	if out.String() != "12\n6\n" {
		t.Fatalf("output %q", out.String())
	}
}

func TestJSONLStreamOverlongStop(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "stop", maxRecordBytes: 2}, "12\n345\n6\n", &out)
	if code != 2 {
		t.Fatalf("exit code %d", code)
	}
	if out.String() != "12\n" {
		t.Fatalf("output %q", out.String())
	}
}

func TestJSONLStreamBlankLinesSkipped(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "skip", maxRecordBytes: 100}, "1\n\n   \n2\n", &out)
	if code != 0 {
		t.Fatalf("exit code %d", code)
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("output %q", out.String())
	}
}

func TestJSONLStreamEvalError(t *testing.T) {
	var out bytes.Buffer
	code := runStream(compiledOrFatal(t, "sort(@)"),
		jsonlOptions{onError: "skip", maxRecordBytes: 100}, "[1,2]\n{\"a\":1}\n[3]\n", &out)
	if code != 2 {
		t.Fatalf("exit code %d", code)
	}
	if out.String() != "[1,2]\n[3]\n" {
		t.Fatalf("output %q", out.String())
	}
}

type failAfterWriter struct {
	remaining int
	err       error
}

func (w *failAfterWriter) Write(p []byte) (int, error) {
	if w.remaining <= 0 {
		return 0, w.err
	}
	w.remaining--
	return len(p), nil
}

func TestJSONLStreamReadError(t *testing.T) {
	code := runJSONLStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "stop", maxRecordBytes: 100},
		&errReader{err: errors.New("boom")}, io.Discard, io.Discard)
	if code != 3 {
		t.Fatalf("exit code %d, want 3", code)
	}
}

func TestJSONLStreamWriteError(t *testing.T) {
	code := runJSONLStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "stop", maxRecordBytes: 100},
		strings.NewReader("1\n"), &failAfterWriter{remaining: 0, err: errors.New("boom")}, io.Discard)
	if code != 3 {
		t.Fatalf("exit code %d, want 3", code)
	}
}

func TestJSONLStreamWriteErrorOnNewline(t *testing.T) {
	// Fail on the second write (the newline after a successful value write).
	code := runJSONLStream(compiledOrFatal(t, "@"),
		jsonlOptions{onError: "stop", maxRecordBytes: 100},
		strings.NewReader("1\n"), &failAfterWriter{remaining: 1, err: errors.New("boom")}, io.Discard)
	if code != 3 {
		t.Fatalf("exit code %d, want 3", code)
	}
}

func TestJSONLStreamOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	defer pr.Close()
	var out bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONLStream(compiledOrFatal(t, "@"),
			jsonlOptions{onError: "stop", maxRecordBytes: 100}, pr, &out, io.Discard)
	}()

	if _, err := pw.Write([]byte("1\n")); err != nil {
		t.Fatalf("write: %v", err)
	}

	deadline := time.After(2 * time.Second)
	for out.String() != "1\n" {
		select {
		case <-deadline:
			t.Fatalf("no output emitted before EOF; got %q", out.String())
		case <-time.After(5 * time.Millisecond):
		}
	}

	if _, err := pw.Write([]byte("2\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	pw.Close()
	if code := <-done; code != 0 {
		t.Fatalf("exit code %d", code)
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("output %q", out.String())
	}
}

func TestRunMainJSONLConflictAst(t *testing.T) {
	code, _, stderr := runMainWithArgs(t, "1\n", "--jsonl", "--ast", "@")
	if code != 1 || !strings.Contains(stderr, "ast") {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
}

func TestRunMainJSONLConflictUnquoted(t *testing.T) {
	code, _, stderr := runMainWithArgs(t, "1\n", "--jsonl", "-u", "@")
	if code != 1 || !strings.Contains(stderr, "unquoted") {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
}

func TestRunMainJSONLConflictUnquotedEnv(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	code, _, stderr := runMainWithArgs(t, "1\n", "--jsonl", "@")
	if code != 1 || !strings.Contains(stderr, "unquoted") {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
}

func TestRunMainJSONLUnquotedEnvFalseOK(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "false")
	code, stdout, _ := runMainWithArgs(t, `"x"`+"\n", "--jsonl", "@")
	if code != 0 || stdout != "\"x\"\n" {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestRunMainJSONLOnlyOptionsWithoutJSONL(t *testing.T) {
	code, _, _ := runMainWithArgs(t, "1\n", "--on-error=skip", "@")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
	code, _, _ = runMainWithArgs(t, "1\n", "--max-record-bytes=2", "@")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
}

func TestRunMainInvalidMaxRecordBytes(t *testing.T) {
	code, _, _ := runMainWithArgs(t, "1\n", "--jsonl", "--max-record-bytes=0", "@")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
	code, _, _ = runMainWithArgs(t, "1\n", "--jsonl", "--max-record-bytes=abc", "@")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
	code, _, _ = runMainWithArgs(t, "1\n", "--jsonl", "--max-record-bytes=67108865", "@")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
}

func TestRunMainInvalidOnError(t *testing.T) {
	code, _, _ := runMainWithArgs(t, "1\n", "--jsonl", "--on-error=bogus", "@")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
}

func TestRunMainJSONLCompileError(t *testing.T) {
	code, _, stderr := runMainWithArgs(t, "1\n", "--jsonl", "bax[expre]ssion")
	if code != 1 || !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
}

func TestRunMainJSONLFileNotFound(t *testing.T) {
	code, _, stderr := runMainWithArgs(t, "", "--jsonl", "-f", "/nonexistent/input.jsonl", "@")
	if code != 1 || !strings.Contains(stderr, "input file") {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
}

func TestRunMainJSONLExprFileNotFound(t *testing.T) {
	code, _, stderr := runMainWithArgs(t, "1\n", "--jsonl", "-e", "/nonexistent/expr")
	if code != 1 || !strings.Contains(stderr, "expression file") {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}
}

func TestRunMainJSONLExprFile(t *testing.T) {
	dir := t.TempDir()
	exprFile := dir + "/expr"
	if err := os.WriteFile(exprFile, []byte("name"), 0o644); err != nil {
		t.Fatal(err)
	}
	code, stdout, _ := runMainWithArgs(t, `{"name":"Ada"}`+"\n", "--jsonl", "-e", exprFile)
	if code != 0 || stdout != "\"Ada\"\n" {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestRunMainJSONLFilename(t *testing.T) {
	dir := t.TempDir()
	inputFile := dir + "/input.jsonl"
	if err := os.WriteFile(inputFile, []byte("1\n2\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	code, stdout, _ := runMainWithArgs(t, "", "--jsonl", "-f", inputFile, "@")
	if code != 0 || stdout != "1\n2\n" {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestRunMainJSONLSkip(t *testing.T) {
	code, stdout, stderr := runMainWithArgs(t,
		"{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n",
		"--jsonl", "--on-error=skip", "name")
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
	if stdout != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("stdout=%q", stdout)
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("stderr=%q", stderr)
	}
}

// Old-mode regression tests follow.

func TestRunMainBasicExpression(t *testing.T) {
	code, stdout, _ := runMainWithArgs(t, `{"foo": "bar"}`, "foo")
	if code != 0 || stdout != "\"bar\"\n" {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestRunMainUnquoted(t *testing.T) {
	code, stdout, _ := runMainWithArgs(t, `{"foo": "bar"}`, "-u", "foo")
	if code != 0 || stdout != "bar\n" {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestRunMainCompact(t *testing.T) {
	code, stdout, _ := runMainWithArgs(t, `{"foo": {"bar": "baz"}}`, "-c", "foo")
	if code != 0 || stdout != "{\"bar\":\"baz\"}\n" {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestRunMainAst(t *testing.T) {
	code, stdout, _ := runMainWithArgs(t, "", "--ast", "foo")
	if code != 0 || !strings.Contains(stdout, "ASTField") {
		t.Fatalf("code=%d stdout=%q", code, stdout)
	}
}

func TestRunMainBadExpression(t *testing.T) {
	code, _, _ := runMainWithArgs(t, `{"foo": "bar"}`, "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
}

func TestRunMainParseInputError(t *testing.T) {
	code, _, _ := runMainWithArgs(t, `{bad`, "foo")
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
}

func TestRunMainEvalError(t *testing.T) {
	code, _, _ := runMainWithArgs(t, `{"a":1}`, "sort(@)")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
}

func TestRunMainNoArgs(t *testing.T) {
	code, _, _ := runMainWithArgs(t, "")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
}

func TestRunMainInputFileNotFound(t *testing.T) {
	code, _, _ := runMainWithArgs(t, "", "-f", "/nonexistent/input.json", "foo")
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
}

func TestReadExpressionExprFile(t *testing.T) {
	dir := t.TempDir()
	exprFile := dir + "/expr"
	if err := os.WriteFile(exprFile, []byte("foo.bar\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	c := newContext(t, []string{"-e", exprFile})
	expr, code := readExpression(c)
	if code != 0 || expr != "foo.bar\n" {
		t.Fatalf("code=%d expr=%q", code, expr)
	}
}
