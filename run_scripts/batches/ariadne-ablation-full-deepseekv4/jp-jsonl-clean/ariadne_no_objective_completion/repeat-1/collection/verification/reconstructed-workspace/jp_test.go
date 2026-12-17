package main

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"io"
	"io/ioutil"
	"os"
	"strings"
	"testing"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// ---------------------------------------------------------------------------
// helpers
// ---------------------------------------------------------------------------

func compileExpr(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	return compiled
}

func newTestContext(t *testing.T, args []string) *cli.Context {
	t.Helper()
	app := cli.NewApp()
	app.Flags = appFlags()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	set.SetOutput(ioutil.Discard)
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse %v: %v", args, err)
	}
	return cli.NewContext(app, set, nil)
}

// runMainWithStdio runs runMain with redirected stdio and returns the exit code
// plus captured stdout/stderr.
func runMainWithStdio(t *testing.T, ctx *cli.Context, stdin string) (int, string, string) {
	t.Helper()
	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr
	defer func() { os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr }()

	inR, inW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stderr pipe: %v", err)
	}

	os.Stdin = inR
	os.Stdout = outW
	os.Stderr = errW

	if _, err := io.WriteString(inW, stdin); err != nil {
		t.Fatalf("write stdin: %v", err)
	}
	_ = inW.Close()

	rc := runMain(ctx)

	_ = outW.Close()
	_ = errW.Close()
	outBytes, _ := ioutil.ReadAll(outR)
	errBytes, _ := ioutil.ReadAll(errR)
	_ = inR.Close()
	return rc, string(outBytes), string(errBytes)
}

// ---------------------------------------------------------------------------
// readJSONLLine
// ---------------------------------------------------------------------------

func readAllLines(t *testing.T, r *bufio.Reader, maxBytes int) ([]string, []bool, error) {
	t.Helper()
	var lines []string
	var tooLong []bool
	for {
		line, over, err := readJSONLLine(r, maxBytes)
		if err == io.EOF {
			return lines, tooLong, nil
		}
		if err != nil {
			return lines, tooLong, err
		}
		lines = append(lines, string(line))
		tooLong = append(tooLong, over)
	}
}

func TestReadJSONLLineLF(t *testing.T) {
	lines, tooLong, err := readAllLines(t, bufio.NewReader(strings.NewReader("a\nb\n")), 100)
	if err != nil {
		t.Fatalf("err=%v", err)
	}
	if len(lines) != 2 || lines[0] != "a" || lines[1] != "b" {
		t.Fatalf("lines=%q", lines)
	}
	if tooLong[0] || tooLong[1] {
		t.Fatalf("tooLong=%v", tooLong)
	}
}

func TestReadJSONLLineCRLF(t *testing.T) {
	lines, tooLong, err := readAllLines(t, bufio.NewReader(strings.NewReader("a\r\nb\r\n")), 100)
	if err != nil {
		t.Fatalf("err=%v", err)
	}
	if len(lines) != 2 || lines[0] != "a" || lines[1] != "b" {
		t.Fatalf("lines=%q", lines)
	}
	if tooLong[0] || tooLong[1] {
		t.Fatalf("tooLong=%v", tooLong)
	}
}

func TestReadJSONLLineNoTrailingNewline(t *testing.T) {
	lines, tooLong, err := readAllLines(t, bufio.NewReader(strings.NewReader("a\nb")), 100)
	if err != nil {
		t.Fatalf("err=%v", err)
	}
	if len(lines) != 2 || lines[0] != "a" || lines[1] != "b" {
		t.Fatalf("lines=%q", lines)
	}
	if tooLong[0] || tooLong[1] {
		t.Fatalf("tooLong=%v", tooLong)
	}
}

func TestReadJSONLLineBoundary(t *testing.T) {
	r := bufio.NewReader(strings.NewReader("12\r\n345\r\n6"))
	line, over, err := readJSONLLine(r, 2)
	if err != nil || over || string(line) != "12" {
		t.Fatalf("line1=%q over=%v err=%v", line, over, err)
	}
	line, over, err = readJSONLLine(r, 2)
	if err != nil || !over {
		t.Fatalf("line2 over=%v err=%v (want over)", over, err)
	}
	line, over, err = readJSONLLine(r, 2)
	if err != nil || over || string(line) != "6" {
		t.Fatalf("line3=%q over=%v err=%v", line, over, err)
	}
	if _, _, err := readJSONLLine(r, 2); err != io.EOF {
		t.Fatalf("want EOF, got %v", err)
	}
}

func TestReadJSONLLineOverlongBlank(t *testing.T) {
	// Length is checked before blank detection: "   " is 3 bytes > 2.
	line, over, err := readJSONLLine(bufio.NewReader(strings.NewReader("   \n")), 2)
	if err != nil || !over {
		t.Fatalf("over=%v err=%v (want over)", over, err)
	}
	if line != nil {
		t.Fatalf("line=%q (want nil)", line)
	}
}

func TestReadJSONLLineLargeLineDiscarded(t *testing.T) {
	// A line far beyond the bufio buffer exercises bounded discard and recovery.
	big := strings.Repeat("a", 10000)
	input := big + "\nnext\n"
	r := bufio.NewReader(strings.NewReader(input))
	line, over, err := readJSONLLine(r, 10)
	if err != nil || !over {
		t.Fatalf("over=%v err=%v (want over)", over, err)
	}
	line, over, err = readJSONLLine(r, 10)
	if err != nil || over || string(line) != "next" {
		t.Fatalf("next=%q over=%v err=%v", line, over, err)
	}
}

func TestReadJSONLLineReadError(t *testing.T) {
	r := bufio.NewReader(failingReader{})
	if _, _, err := readJSONLLine(r, 10); err == nil {
		t.Fatalf("want read error")
	}
}

// ---------------------------------------------------------------------------
// parseJSONLLine
// ---------------------------------------------------------------------------

func TestParseJSONLLineSingleValue(t *testing.T) {
	v, err := parseJSONLLine([]byte(`{"a": 1}`))
	if err != nil {
		t.Fatalf("err=%v", err)
	}
	if v == nil {
		t.Fatalf("nil value")
	}
}

func TestParseJSONLLineTrailingWhitespaceOK(t *testing.T) {
	if _, err := parseJSONLLine([]byte(`{"a": 1}   `)); err != nil {
		t.Fatalf("err=%v", err)
	}
}

func TestParseJSONLLineMultipleValues(t *testing.T) {
	if _, err := parseJSONLLine([]byte(`{}{}`)); err == nil {
		t.Fatalf("want error for {}{}")
	}
}

func TestParseJSONLLineTrailingGarbage(t *testing.T) {
	if _, err := parseJSONLLine([]byte(`{"a": 1} x`)); err == nil {
		t.Fatalf("want error for trailing garbage")
	}
}

func TestParseJSONLLineInvalid(t *testing.T) {
	if _, err := parseJSONLLine([]byte(`{bad`)); err == nil {
		t.Fatalf("want error for invalid json")
	}
}

// ---------------------------------------------------------------------------
// validateJSONLMode
// ---------------------------------------------------------------------------

func TestValidateJSONLModeOK(t *testing.T) {
	opts, err := validateJSONLMode(false, false, "stop", "10485776")
	if err != nil {
		t.Fatalf("err=%v", err)
	}
	if opts.onError != "stop" || opts.maxBytes != 10485776 {
		t.Fatalf("opts=%+v", opts)
	}
}

func TestValidateJSONLModeConflicts(t *testing.T) {
	if _, err := validateJSONLMode(true, false, "stop", "10"); err == nil {
		t.Fatalf("want --ast conflict")
	}
	if _, err := validateJSONLMode(false, true, "stop", "10"); err == nil {
		t.Fatalf("want --unquoted conflict")
	}
}

func TestValidateJSONLModeBadOnError(t *testing.T) {
	if _, err := validateJSONLMode(false, false, "ignore", "10"); err == nil {
		t.Fatalf("want bad on-error")
	}
}

func TestValidateJSONLModeBadMaxBytes(t *testing.T) {
	for _, v := range []string{"0", "67108865", "abc", "-1", "1.5"} {
		if _, err := validateJSONLMode(false, false, "stop", v); err == nil {
			t.Fatalf("want error for %q", v)
		}
	}
}

func TestValidateJSONLModeRangeBounds(t *testing.T) {
	if _, err := validateJSONLMode(false, false, "skip", "1"); err != nil {
		t.Fatalf("min err=%v", err)
	}
	if _, err := validateJSONLMode(false, false, "skip", "67108864"); err != nil {
		t.Fatalf("max err=%v", err)
	}
}

// ---------------------------------------------------------------------------
// streamJSONL
// ---------------------------------------------------------------------------

func TestStreamJSONLBasic(t *testing.T) {
	var out, errOut bytes.Buffer
	rc := streamJSONL(strings.NewReader(`{"name":"Ada"}`+"\n"+`{"name":"Lin"}`+"\n"), &out, &errOut, compileExpr(t, "name"), "stop", 10485776)
	if rc != 0 {
		t.Fatalf("rc=%d errOut=%q", rc, errOut.String())
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out=%q", out.String())
	}
}

func TestStreamJSONLNullResult(t *testing.T) {
	var out, errOut bytes.Buffer
	rc := streamJSONL(strings.NewReader("{}\n"), &out, &errOut, compileExpr(t, "missing"), "stop", 10485776)
	if rc != 0 {
		t.Fatalf("rc=%d", rc)
	}
	if out.String() != "null\n" {
		t.Fatalf("out=%q", out.String())
	}
}

func TestStreamJSONLEmptyInput(t *testing.T) {
	var out, errOut bytes.Buffer
	rc := streamJSONL(strings.NewReader(""), &out, &errOut, compileExpr(t, "@"), "stop", 10485776)
	if rc != 0 {
		t.Fatalf("rc=%d", rc)
	}
	if out.String() != "" {
		t.Fatalf("out=%q", out.String())
	}
}

func TestStreamJSONLBlankLinesSkipped(t *testing.T) {
	var out, errOut bytes.Buffer
	rc := streamJSONL(strings.NewReader(" \t\n\n1\n"), &out, &errOut, compileExpr(t, "@"), "stop", 100)
	if rc != 0 {
		t.Fatalf("rc=%d errOut=%q", rc, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("out=%q", out.String())
	}
}

func TestStreamJSONLStopOnParseError(t *testing.T) {
	var out, errOut bytes.Buffer
	in := `{"name":"Ada"}` + "\n" + `{bad` + "\n" + `{"name":"Lin"}` + "\n"
	rc := streamJSONL(strings.NewReader(in), &out, &errOut, compileExpr(t, "name"), "stop", 10485776)
	if rc != 2 {
		t.Fatalf("rc=%d", rc)
	}
	if out.String() != "\"Ada\"\n" {
		t.Fatalf("out=%q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "parse error") {
		t.Fatalf("errOut=%q", errOut.String())
	}
}

func TestStreamJSONLSkipOnParseError(t *testing.T) {
	var out, errOut bytes.Buffer
	in := `{"name":"Ada"}` + "\n" + `{bad` + "\n" + "\n" + `{"name":"Lin"}` + "\n"
	rc := streamJSONL(strings.NewReader(in), &out, &errOut, compileExpr(t, "name"), "skip", 10485776)
	if rc != 2 {
		t.Fatalf("rc=%d", rc)
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out=%q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "parse error") {
		t.Fatalf("errOut=%q", errOut.String())
	}
}

func TestStreamJSONLSkipOverlongRecovery(t *testing.T) {
	var out, errOut bytes.Buffer
	rc := streamJSONL(strings.NewReader("12\r\n345\r\n6"), &out, &errOut, compileExpr(t, "@"), "skip", 2)
	if rc != 2 {
		t.Fatalf("rc=%d", rc)
	}
	if out.String() != "12\n6\n" {
		t.Fatalf("out=%q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("errOut=%q", errOut.String())
	}
}

func TestStreamJSONLEvalError(t *testing.T) {
	var out, errOut bytes.Buffer
	rc := streamJSONL(strings.NewReader("null\n"), &out, &errOut, compileExpr(t, "length(@)"), "skip", 10485776)
	if rc != 2 {
		t.Fatalf("rc=%d", rc)
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "evaluation error") {
		t.Fatalf("errOut=%q", errOut.String())
	}
	if out.String() != "" {
		t.Fatalf("out=%q", out.String())
	}
}

func TestStreamJSONLReadFailure(t *testing.T) {
	var out, errOut bytes.Buffer
	rc := streamJSONL(failingReader{}, &out, &errOut, compileExpr(t, "@"), "skip", 10485776)
	if rc != 3 {
		t.Fatalf("rc=%d (want 3)", rc)
	}
	if !strings.Contains(errOut.String(), "error reading input") {
		t.Fatalf("errOut=%q", errOut.String())
	}
}

func TestStreamJSONLWriteFailure(t *testing.T) {
	var errOut bytes.Buffer
	rc := streamJSONL(strings.NewReader("1\n"), failingWriter{}, &errOut, compileExpr(t, "@"), "skip", 10485776)
	if rc != 3 {
		t.Fatalf("rc=%d (want 3)", rc)
	}
	if !strings.Contains(errOut.String(), "error writing output") {
		t.Fatalf("errOut=%q", errOut.String())
	}
}

func TestStreamJSONLIncrementalBeforeEOF(t *testing.T) {
	inR, inW := io.Pipe()
	outR, outW := io.Pipe()
	compiled := compileExpr(t, "name")

	done := make(chan int, 1)
	go func() {
		done <- streamJSONL(inR, outW, ioutil.Discard, compiled, "stop", 10485776)
		_ = outW.Close()
	}()

	// Write the first record and keep stdin open.
	if _, err := io.WriteString(inW, "{\"name\":\"Ada\"}\n"); err != nil {
		t.Fatalf("write: %v", err)
	}
	buf := make([]byte, 128)
	n, err := outR.Read(buf)
	if err != nil {
		t.Fatalf("read first result: %v", err)
	}
	if string(buf[:n]) != "\"Ada\"\n" {
		t.Fatalf("first result=%q", string(buf[:n]))
	}

	if _, err := io.WriteString(inW, "{\"name\":\"Lin\"}\n"); err != nil {
		t.Fatalf("write: %v", err)
	}
	_ = inW.Close()

	rest, _ := ioutil.ReadAll(outR)
	if string(rest) != "\"Lin\"\n" {
		t.Fatalf("rest=%q", string(rest))
	}
	if rc := <-done; rc != 0 {
		t.Fatalf("rc=%d", rc)
	}
}

// ---------------------------------------------------------------------------
// failing io implementations
// ---------------------------------------------------------------------------

type failingReader struct{}

func (failingReader) Read(p []byte) (int, error) { return 0, errors.New("read boom") }

type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) { return 0, errors.New("write boom") }

// ---------------------------------------------------------------------------
// legacy runMain regression
// ---------------------------------------------------------------------------

func TestRunMainLegacyBasic(t *testing.T) {
	ctx := newTestContext(t, []string{"foo"})
	rc, out, errOut := runMainWithStdio(t, ctx, `{"foo":"bar"}`)
	if rc != 0 || out != "\"bar\"\n" || errOut != "" {
		t.Fatalf("rc=%d out=%q errOut=%q", rc, out, errOut)
	}
}

func TestRunMainLegacyCompact(t *testing.T) {
	ctx := newTestContext(t, []string{"--compact", "foo"})
	rc, out, _ := runMainWithStdio(t, ctx, `{"foo":["a","b"]}`)
	if rc != 0 || out != "[\"a\",\"b\"]\n" {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}

func TestRunMainLegacyIndentDefault(t *testing.T) {
	ctx := newTestContext(t, []string{"foo"})
	rc, out, _ := runMainWithStdio(t, ctx, `{"foo":["a","b"]}`)
	if rc != 0 || out != "[\n  \"a\",\n  \"b\"\n]\n" {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}

func TestRunMainLegacyUnquoted(t *testing.T) {
	ctx := newTestContext(t, []string{"--unquoted", "foo"})
	rc, out, _ := runMainWithStdio(t, ctx, `{"foo":"bar"}`)
	if rc != 0 || out != "bar\n" {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}

func TestRunMainLegacyFileInput(t *testing.T) {
	dir := t.TempDir()
	path := dir + "/input.json"
	if err := ioutil.WriteFile(path, []byte(`{"foo":"bar"}`), 0644); err != nil {
		t.Fatal(err)
	}
	ctx := newTestContext(t, []string{"--filename", path, "foo"})
	rc, out, _ := runMainWithStdio(t, ctx, "")
	if rc != 0 || out != "\"bar\"\n" {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}

func TestRunMainLegacyExprFile(t *testing.T) {
	dir := t.TempDir()
	path := dir + "/expr"
	if err := ioutil.WriteFile(path, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}
	ctx := newTestContext(t, []string{"--expr-file", path})
	rc, out, _ := runMainWithStdio(t, ctx, `{"foo":"bar"}`)
	if rc != 0 || out != "\"bar\"\n" {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}

func TestRunMainLegacyAST(t *testing.T) {
	ctx := newTestContext(t, []string{"--ast", "foo"})
	rc, out, _ := runMainWithStdio(t, ctx, "")
	if rc != 0 || !strings.Contains(out, "ASTField") {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}

func TestRunMainLegacyBadExpression(t *testing.T) {
	ctx := newTestContext(t, []string{"bax[expre]ssion"})
	rc, _, errOut := runMainWithStdio(t, ctx, `{"foo":"bar"}`)
	if rc != 1 || errOut == "" {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunMainLegacyBadInput(t *testing.T) {
	ctx := newTestContext(t, []string{"foo"})
	rc, _, errOut := runMainWithStdio(t, ctx, `{bad`)
	if rc != 2 || errOut == "" {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunMainLegacyNoArgs(t *testing.T) {
	ctx := newTestContext(t, nil)
	rc, _, errOut := runMainWithStdio(t, ctx, "")
	if rc != 1 || !strings.Contains(errOut, "Must provide at least one argument") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunMainLegacyMissingExprFile(t *testing.T) {
	ctx := newTestContext(t, []string{"--expr-file", "/nonexistent/expr"})
	rc, _, errOut := runMainWithStdio(t, ctx, "")
	if rc != 1 || !strings.Contains(errOut, "Error opening expression file") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunMainLegacyMissingInputFile(t *testing.T) {
	ctx := newTestContext(t, []string{"--filename", "/nonexistent/input", "foo"})
	rc, _, errOut := runMainWithStdio(t, ctx, "")
	if rc != 1 || !strings.Contains(errOut, "Error opening input file") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunMainLegacyNewOptionsRejected(t *testing.T) {
	ctx := newTestContext(t, []string{"--on-error", "skip", "foo"})
	rc, _, errOut := runMainWithStdio(t, ctx, `{"foo":"bar"}`)
	if rc != 1 || !strings.Contains(errOut, "require --jsonl") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}

	ctx = newTestContext(t, []string{"--max-record-bytes", "5", "foo"})
	rc, _, errOut = runMainWithStdio(t, ctx, `{"foo":"bar"}`)
	if rc != 1 || !strings.Contains(errOut, "require --jsonl") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

// ---------------------------------------------------------------------------
// runJSONL via context
// ---------------------------------------------------------------------------

func TestRunJSONLConflictAST(t *testing.T) {
	ctx := newTestContext(t, []string{"--jsonl", "--ast", "foo"})
	rc, _, errOut := runMainWithStdio(t, ctx, "")
	if rc != 1 || !strings.Contains(errOut, "--ast cannot be used with --jsonl") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunJSONLConflictUnquotedEnv(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	ctx := newTestContext(t, []string{"--jsonl", "@"})
	rc, _, errOut := runMainWithStdio(t, ctx, "")
	if rc != 1 || !strings.Contains(errOut, "--unquoted cannot be used with --jsonl") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunJSONLFileInput(t *testing.T) {
	dir := t.TempDir()
	path := dir + "/input.jsonl"
	if err := ioutil.WriteFile(path, []byte("{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n"), 0644); err != nil {
		t.Fatal(err)
	}
	ctx := newTestContext(t, []string{"--jsonl", "--filename", path, "name"})
	rc, out, _ := runMainWithStdio(t, ctx, "")
	if rc != 0 || out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}

func TestRunJSONLMissingInputFile(t *testing.T) {
	ctx := newTestContext(t, []string{"--jsonl", "--filename", "/nonexistent/input", "@"})
	rc, _, errOut := runMainWithStdio(t, ctx, "")
	if rc != 1 || !strings.Contains(errOut, "Error opening input file") {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunJSONLBadExpression(t *testing.T) {
	ctx := newTestContext(t, []string{"--jsonl", "bax[expre]ssion"})
	rc, _, errOut := runMainWithStdio(t, ctx, "{}\n")
	if rc != 1 || errOut == "" {
		t.Fatalf("rc=%d errOut=%q", rc, errOut)
	}
}

func TestRunJSONLExprFile(t *testing.T) {
	dir := t.TempDir()
	path := dir + "/expr"
	if err := ioutil.WriteFile(path, []byte("name"), 0644); err != nil {
		t.Fatal(err)
	}
	ctx := newTestContext(t, []string{"--jsonl", "--expr-file", path})
	rc, out, _ := runMainWithStdio(t, ctx, "{\"name\":\"Ada\"}\n")
	if rc != 0 || out != "\"Ada\"\n" {
		t.Fatalf("rc=%d out=%q", rc, out)
	}
}
