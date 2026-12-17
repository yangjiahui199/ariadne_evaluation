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
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// newTestContext builds a *cli.Context from the same flag set that newApp uses
// so that runMain and its helpers can be exercised without shelling out.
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

// captureStdStreams runs fn while redirecting os.Stdout and os.Stderr into
// buffers, then restores them.
func captureStdStreams(t *testing.T, fn func()) (stdout, stderr string) {
	t.Helper()
	oldOut, oldErr := os.Stdout, os.Stderr

	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	os.Stdout, os.Stderr = outW, errW

	var outBuf, errBuf bytes.Buffer
	outDone := make(chan struct{})
	errDone := make(chan struct{})
	go func() {
		_, _ = io.Copy(&outBuf, outR)
		close(outDone)
	}()
	go func() {
		_, _ = io.Copy(&errBuf, errR)
		close(errDone)
	}()

	fn()

	os.Stdout, os.Stderr = oldOut, oldErr
	_ = outW.Close()
	_ = errW.Close()
	<-outDone
	<-errDone

	return outBuf.String(), errBuf.String()
}

func mustCompile(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	return compiled
}

func TestStreamJSONLinesBasic(t *testing.T) {
	compiled := mustCompile(t, "name")
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader("{\"name\":\"Ada\"}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if got, want := out.String(), "\"Ada\"\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
	if errOut.Len() != 0 {
		t.Fatalf("errOut = %q, want empty", errOut.String())
	}
}

func TestStreamJSONLinesNullOutput(t *testing.T) {
	compiled := mustCompile(t, "missing")
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader("{}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if got, want := out.String(), "null\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
}

func TestStreamJSONLinesEmptyInput(t *testing.T) {
	compiled := mustCompile(t, "@")
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader(""), &out, &errOut, compiled, "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.Len() != 0 {
		t.Fatalf("out = %q, want empty", out.String())
	}
}

func TestStreamJSONLinesSkipBadLines(t *testing.T) {
	compiled := mustCompile(t, "name")
	input := "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n"
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader(input), &out, &errOut, compiled, "skip", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if got, want := out.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("errOut = %q, want line 2 diagnostic", errOut.String())
	}
}

func TestStreamJSONLinesStopBadLines(t *testing.T) {
	compiled := mustCompile(t, "name")
	input := "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n"
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader(input), &out, &errOut, compiled, "stop", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if got, want := out.String(), "\"Ada\"\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
}

func TestStreamJSONLinesGarbageLine(t *testing.T) {
	compiled := mustCompile(t, "@")
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader("{}{}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.Len() != 0 {
		t.Fatalf("out = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("errOut = %q, want line 1 invalid JSON diagnostic", errOut.String())
	}
}

func TestStreamJSONLinesOverlongRecovery(t *testing.T) {
	compiled := mustCompile(t, "@")
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader("12\r\n345\r\n6"), &out, &errOut, compiled, "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if got, want := out.String(), "12\n6\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "too long") {
		t.Fatalf("errOut = %q, want line 2 too-long diagnostic", errOut.String())
	}
}

func TestStreamJSONLinesOverlongStop(t *testing.T) {
	compiled := mustCompile(t, "@")
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader("12\r\n345\r\n6"), &out, &errOut, compiled, "stop", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if got, want := out.String(), "12\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
}

func TestStreamJSONLinesOverlongDiscardBounded(t *testing.T) {
	compiled := mustCompile(t, "@")
	big := strings.Repeat("x", 100*1024)
	input := "1\n" + big + "\n2\n"
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader(input), &out, &errOut, compiled, "skip", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("errOut = %q, want line 2 diagnostic", errOut.String())
	}
}

func TestStreamJSONLinesEvaluationError(t *testing.T) {
	compiled := mustCompile(t, "length(a)")
	var out, errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader("{\"a\":42}\n"), &out, &errOut, compiled, "skip", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "evaluation error") {
		t.Fatalf("errOut = %q, want evaluation error", errOut.String())
	}
}

// TestStreamJSONLinesBeforeEOF proves results are flushed before the input
// stream reaches EOF: the first record must be readable while the pipe is
// still open.
func TestStreamJSONLinesBeforeEOF(t *testing.T) {
	inR, inW := io.Pipe()
	outR, outW := io.Pipe()
	compiled := mustCompile(t, "name")

	codeCh := make(chan int, 1)
	go func() {
		codeCh <- streamJSONLines(inR, outW, io.Discard, compiled, "stop", 1024)
	}()

	if _, err := inW.Write([]byte("{\"name\":\"Ada\"}\n")); err != nil {
		t.Fatal(err)
	}

	br := bufio.NewReader(outR)
	line, err := readWithTimeout(br, 2*time.Second)
	if err != nil {
		t.Fatalf("reading first result before EOF: %v", err)
	}
	if line != "\"Ada\"\n" {
		t.Fatalf("first line = %q, want %q", line, "\"Ada\"\n")
	}

	if _, err := inW.Write([]byte("{\"name\":\"Lin\"}\n")); err != nil {
		t.Fatal(err)
	}
	line, err = readWithTimeout(br, 2*time.Second)
	if err != nil {
		t.Fatalf("reading second result: %v", err)
	}
	if line != "\"Lin\"\n" {
		t.Fatalf("second line = %q, want %q", line, "\"Lin\"\n")
	}

	_ = inW.Close()
	if code := <-codeCh; code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
}

// readWithTimeout reads a full line from br, failing the read if it does not
// complete within timeout.
func readWithTimeout(br *bufio.Reader, timeout time.Duration) (string, error) {
	type result struct {
		line string
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		line, err := br.ReadString('\n')
		ch <- result{line, err}
	}()
	select {
	case r := <-ch:
		return r.line, r.err
	case <-time.After(timeout):
		return "", errors.New("timed out")
	}
}

type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) { return 0, errors.New("write boom") }

func TestStreamJSONLinesWriteFailure(t *testing.T) {
	compiled := mustCompile(t, "@")
	var errOut bytes.Buffer
	code := streamJSONLines(strings.NewReader("1\n"), failingWriter{}, &errOut, compiled, "stop", 1024)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

type failingReader struct{}

func (failingReader) Read(p []byte) (int, error) { return 0, errors.New("read boom") }

func TestStreamJSONLinesReadFailure(t *testing.T) {
	compiled := mustCompile(t, "@")
	var errOut bytes.Buffer
	// skip must not swallow a stream read failure.
	code := streamJSONLines(failingReader{}, io.Discard, &errOut, compiled, "skip", 1024)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

func TestReadRecordLF(t *testing.T) {
	record, status, err := readRecord(bufio.NewReaderSize(strings.NewReader("abc\n"), 32), 10, false)
	if err != nil || status != recordOK {
		t.Fatalf("status=%v err=%v, want recordOK", status, err)
	}
	if string(record) != "abc" {
		t.Fatalf("record = %q, want %q", record, "abc")
	}
}

func TestReadRecordCRLF(t *testing.T) {
	record, status, err := readRecord(bufio.NewReaderSize(strings.NewReader("abc\r\n"), 32), 10, false)
	if err != nil || status != recordOK {
		t.Fatalf("status=%v err=%v, want recordOK", status, err)
	}
	if string(record) != "abc" {
		t.Fatalf("record = %q, want %q", record, "abc")
	}
}

func TestReadRecordFinalLineNoNewline(t *testing.T) {
	record, status, err := readRecord(bufio.NewReaderSize(strings.NewReader("abc"), 32), 10, false)
	if err != nil || status != recordOK {
		t.Fatalf("status=%v err=%v, want recordOK", status, err)
	}
	if string(record) != "abc" {
		t.Fatalf("record = %q, want %q", record, "abc")
	}
}

func TestReadRecordCRLFAcrossBufferBoundary(t *testing.T) {
	// 15 content bytes plus CRLF straddles a 16-byte read buffer.
	content := strings.Repeat("a", 15)
	record, status, err := readRecord(bufio.NewReaderSize(strings.NewReader(content+"\r\n"), 16), 100, false)
	if err != nil || status != recordOK {
		t.Fatalf("status=%v err=%v, want recordOK", status, err)
	}
	if string(record) != content {
		t.Fatalf("record length = %d, want %d", len(record), len(content))
	}
}

func TestReadRecordExactLimit(t *testing.T) {
	record, status, err := readRecord(bufio.NewReaderSize(strings.NewReader("12\n"), 32), 2, false)
	if err != nil || status != recordOK {
		t.Fatalf("status=%v err=%v, want recordOK", status, err)
	}
	if string(record) != "12" {
		t.Fatalf("record = %q, want %q", record, "12")
	}
}

func TestReadRecordOverLimit(t *testing.T) {
	_, status, err := readRecord(bufio.NewReaderSize(strings.NewReader("123\n"), 32), 2, false)
	if err != nil {
		t.Fatalf("err = %v", err)
	}
	if status != recordTooLong {
		t.Fatalf("status = %v, want recordTooLong", status)
	}
}

func TestReadRecordOverLimitWithCRLF(t *testing.T) {
	// "12\r\n" is exactly 2 content bytes and must be accepted.
	record, status, err := readRecord(bufio.NewReaderSize(strings.NewReader("12\r\n"), 32), 2, false)
	if err != nil || status != recordOK {
		t.Fatalf("status=%v err=%v, want recordOK", status, err)
	}
	if string(record) != "12" {
		t.Fatalf("record = %q, want %q", record, "12")
	}
}

func TestReadRecordEOF(t *testing.T) {
	_, status, err := readRecord(bufio.NewReaderSize(strings.NewReader(""), 32), 10, false)
	if err != nil || status != recordEOF {
		t.Fatalf("status=%v err=%v, want recordEOF", status, err)
	}
}

func TestDecodeSingleJSON(t *testing.T) {
	var value interface{}
	if err := decodeSingleJSON([]byte(`{"a": 1}`), &value); err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
}

func TestDecodeSingleJSONMultipleValues(t *testing.T) {
	var value interface{}
	err := decodeSingleJSON([]byte(`{}{}`), &value)
	if err == nil || !strings.Contains(err.Error(), "multiple") {
		t.Fatalf("err = %v, want multiple values error", err)
	}
}

func TestDecodeSingleJSONTrailingGarbage(t *testing.T) {
	var value interface{}
	err := decodeSingleJSON([]byte(`{}x`), &value)
	if err == nil || !strings.Contains(err.Error(), "trailing") {
		t.Fatalf("err = %v, want trailing data error", err)
	}
}

func TestDecodeSingleJSONInvalid(t *testing.T) {
	var value interface{}
	if err := decodeSingleJSON([]byte(`{bad`), &value); err == nil {
		t.Fatal("err = nil, want decode error")
	}
}

func TestIsBlank(t *testing.T) {
	cases := []struct {
		in   string
		want bool
	}{
		{"", true},
		{"   ", true},
		{"\t \n", true},
		{"a", false},
		{" a ", false},
	}
	for _, c := range cases {
		if got := isBlank([]byte(c.in)); got != c.want {
			t.Errorf("isBlank(%q) = %v, want %v", c.in, got, c.want)
		}
	}
}

func TestAppendUpTo(t *testing.T) {
	got, overflow := appendUpTo(nil, []byte("abc"), 2)
	if !overflow {
		t.Fatal("overflow = false, want true")
	}
	if string(got) != "ab" {
		t.Fatalf("got = %q, want %q", got, "ab")
	}
	got, overflow = appendUpTo(nil, []byte("ab"), 2)
	if overflow || string(got) != "ab" {
		t.Fatalf("got = %q overflow=%v, want %q false", got, overflow, "ab")
	}
}

func TestRunSingleBasic(t *testing.T) {
	var out, errOut bytes.Buffer
	c := newTestContext(t, "foo")
	code := runSingle(c, "foo", strings.NewReader(`{"foo":"bar"}`), &out, &errOut)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "\"bar\"\n" {
		t.Fatalf("out = %q, want %q", out.String(), "\"bar\"\n")
	}
}

func TestRunSingleUnquoted(t *testing.T) {
	var out, errOut bytes.Buffer
	c := newTestContext(t, "--unquoted", "foo")
	code := runSingle(c, "foo", strings.NewReader(`{"foo":"bar"}`), &out, &errOut)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "bar\n" {
		t.Fatalf("out = %q, want %q", out.String(), "bar\n")
	}
}

func TestRunSingleCompact(t *testing.T) {
	var out, errOut bytes.Buffer
	c := newTestContext(t, "--compact", "foo")
	code := runSingle(c, "foo", strings.NewReader(`{"foo":{"a":1}}`), &out, &errOut)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "{\"a\":1}\n" {
		t.Fatalf("out = %q, want compact", out.String())
	}
}

func TestRunSinglePrettyByDefault(t *testing.T) {
	var out, errOut bytes.Buffer
	c := newTestContext(t, "foo")
	code := runSingle(c, "foo", strings.NewReader(`{"foo":{"a":1}}`), &out, &errOut)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if !strings.Contains(out.String(), "\n  ") {
		t.Fatalf("out = %q, want pretty-printed", out.String())
	}
}

func TestRunSingleParseError(t *testing.T) {
	var out, errOut bytes.Buffer
	c := newTestContext(t, "foo")
	code := runSingle(c, "foo", strings.NewReader("not json"), &out, &errOut)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
}

func TestRunSingleSyntaxError(t *testing.T) {
	var out, errOut bytes.Buffer
	c := newTestContext(t, "bax[expre]ssion")
	code := runSingle(c, "bax[expre]ssion", strings.NewReader(`{"foo":1}`), &out, &errOut)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunSingleEvaluationError(t *testing.T) {
	var out, errOut bytes.Buffer
	c := newTestContext(t, "length(a)")
	code := runSingle(c, "length(a)", strings.NewReader(`{"a":42}`), &out, &errOut)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestRunAST(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runAST("foo", &out, &errOut)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if !strings.Contains(out.String(), "ASTField") {
		t.Fatalf("out = %q, want AST", out.String())
	}
}

func TestRunASTSyntaxError(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runAST("bax[expre]ssion", &out, &errOut)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestReadExpressionArg(t *testing.T) {
	var errOut bytes.Buffer
	c := newTestContext(t, "foo.bar")
	expr, code := readExpression(c, &errOut)
	if code != 0 || expr != "foo.bar" {
		t.Fatalf("expr = %q code = %d, want foo.bar 0", expr, code)
	}
}

func TestReadExpressionMissingArg(t *testing.T) {
	var errOut bytes.Buffer
	c := newTestContext(t)
	_, code := readExpression(c, &errOut)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestReadExpressionFromFile(t *testing.T) {
	dir := t.TempDir()
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("foo.bar"), 0o644); err != nil {
		t.Fatal(err)
	}
	var errOut bytes.Buffer
	c := newTestContext(t, "--expr-file", exprFile)
	expr, code := readExpression(c, &errOut)
	if code != 0 || expr != "foo.bar" {
		t.Fatalf("expr = %q code = %d, want foo.bar 0", expr, code)
	}
}

func TestReadExpressionMissingFile(t *testing.T) {
	var errOut bytes.Buffer
	c := newTestContext(t, "--expr-file", "/nonexistent/expr")
	_, code := readExpression(c, &errOut)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestOpenInputMissingFile(t *testing.T) {
	var errOut bytes.Buffer
	c := newTestContext(t, "--filename", "/nonexistent/input.json")
	_, _, code := openInput(c, &errOut)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
}

func TestOpenInputFile(t *testing.T) {
	dir := t.TempDir()
	inputFile := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputFile, []byte(`{}`), 0o644); err != nil {
		t.Fatal(err)
	}
	var errOut bytes.Buffer
	c := newTestContext(t, "--filename", inputFile)
	in, closer, code := openInput(c, &errOut)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if in == nil || closer == nil {
		t.Fatal("in/closer = nil, want non-nil")
	}
	closer.Close()
}

func TestErrMsg(t *testing.T) {
	var buf bytes.Buffer
	code := errMsg(&buf, "hello %d", 7)
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if buf.String() != "hello 7\n" {
		t.Fatalf("buf = %q, want %q", buf.String(), "hello 7\n")
	}
}

func TestRunMainJSONLOptionWithoutJSONL(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--on-error", "skip", "foo")
		if code := runMain(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunMainMaxBytesWithoutJSONL(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--max-record-bytes", "2", "foo")
		if code := runMain(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunMainJSONLConflictAST(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--ast", "foo")
		if code := runMain(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunMainJSONLConflictUnquoted(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--unquoted", "foo")
		if code := runMain(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunMainJSONLInvalidOnError(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--on-error", "bogus", "foo")
		if code := runMain(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunMainJSONLInvalidMaxBytes(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--max-record-bytes", "0", "foo")
		if code := runMain(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunJSONLinesViaFile(t *testing.T) {
	dir := t.TempDir()
	inputFile := filepath.Join(dir, "input.jsonl")
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(inputFile, []byte("{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(exprFile, []byte("name"), 0o644); err != nil {
		t.Fatal(err)
	}
	stdout, stderr := captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--filename", inputFile, "--expr-file", exprFile)
		if code := runJSONLines(c); code != 0 {
			t.Fatalf("code = %d, want 0", code)
		}
	})
	if stdout != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("stdout = %q", stdout)
	}
	if stderr != "" {
		t.Fatalf("stderr = %q, want empty", stderr)
	}
}

func TestRunJSONLinesCompileError(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "bax[expre]ssion")
		// stdin would be read only after a successful compile; the expression
		// fails first, so no stdin input is required.
		if code := runJSONLines(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunLegacyFromStdin(t *testing.T) {
	r, w, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	oldStdin := os.Stdin
	os.Stdin = r
	defer func() { os.Stdin = oldStdin }()

	go func() {
		_, _ = w.Write([]byte(`{"foo":"bar"}`))
		_ = w.Close()
	}()

	stdout, _ := captureStdStreams(t, func() {
		c := newTestContext(t, "foo")
		if code := runLegacy(c); code != 0 {
			t.Fatalf("code = %d, want 0", code)
		}
	})
	if stdout != "\"bar\"\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "\"bar\"\n")
	}
}

func TestRunLegacyFromFile(t *testing.T) {
	dir := t.TempDir()
	inputFile := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputFile, []byte(`{"foo":"bar"}`), 0o644); err != nil {
		t.Fatal(err)
	}
	stdout, _ := captureStdStreams(t, func() {
		c := newTestContext(t, "--filename", inputFile, "foo")
		if code := runLegacy(c); code != 0 {
			t.Fatalf("code = %d, want 0", code)
		}
	})
	if stdout != "\"bar\"\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "\"bar\"\n")
	}
}

func TestRunLegacyAST(t *testing.T) {
	stdout, _ := captureStdStreams(t, func() {
		c := newTestContext(t, "--ast", "foo")
		if code := runLegacy(c); code != 0 {
			t.Fatalf("code = %d, want 0", code)
		}
	})
	if !strings.Contains(stdout, "ASTField") {
		t.Fatalf("stdout = %q, want AST", stdout)
	}
}

func TestRunMainLegacyViaFile(t *testing.T) {
	dir := t.TempDir()
	inputFile := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputFile, []byte(`{"foo":"bar"}`), 0o644); err != nil {
		t.Fatal(err)
	}
	stdout, _ := captureStdStreams(t, func() {
		c := newTestContext(t, "--filename", inputFile, "foo")
		if code := runMain(c); code != 0 {
			t.Fatalf("code = %d, want 0", code)
		}
	})
	if stdout != "\"bar\"\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "\"bar\"\n")
	}
}

func TestRunMainJSONLViaFile(t *testing.T) {
	dir := t.TempDir()
	inputFile := filepath.Join(dir, "input.jsonl")
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(inputFile, []byte("{\"name\":\"Ada\"}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(exprFile, []byte("name"), 0o644); err != nil {
		t.Fatal(err)
	}
	stdout, _ := captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--filename", inputFile, "--expr-file", exprFile)
		if code := runMain(c); code != 0 {
			t.Fatalf("code = %d, want 0", code)
		}
	})
	if stdout != "\"Ada\"\n" {
		t.Fatalf("stdout = %q, want %q", stdout, "\"Ada\"\n")
	}
}

func TestRunJSONLinesExprFileError(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--expr-file", "/nonexistent/expr")
		if code := runJSONLines(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunJSONLinesInputOpenError(t *testing.T) {
	_, _ = captureStdStreams(t, func() {
		c := newTestContext(t, "--jsonl", "--filename", "/nonexistent/input.jsonl", "foo")
		if code := runJSONLines(c); code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestDiscardRestOfLineNewline(t *testing.T) {
	br := bufio.NewReaderSize(strings.NewReader("rest\n"), 32)
	if err := discardRestOfLine(br); err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
}

func TestDiscardRestOfLineAcrossBuffer(t *testing.T) {
	// Long final fragment with no newline exercises ErrBufferFull and EOF.
	br := bufio.NewReaderSize(strings.NewReader(strings.Repeat("x", 40)), 16)
	if err := discardRestOfLine(br); err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
}

func TestDiscardRestOfLineError(t *testing.T) {
	br := bufio.NewReaderSize(failingReader{}, 16)
	if err := discardRestOfLine(br); err == nil {
		t.Fatal("err = nil, want read error")
	}
}
