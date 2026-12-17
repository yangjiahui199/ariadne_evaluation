package main

import (
	"bufio"
	"bytes"
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// runJSONLForTest compiles expr once and runs processJSONL over input with the
// default (stop) on-error mode, returning the stdout text, stderr text and
// exit code.
func runJSONLForTest(t *testing.T, expr, input string) (string, string, int) {
	t.Helper()
	return runJSONLForTestWithMode(t, expr, input, "stop")
}

// runJSONLForTestWithMode is runJSONLForTest with an explicit on-error mode.
func runJSONLForTestWithMode(t *testing.T, expr, input, onError string) (string, string, int) {
	t.Helper()
	return runJSONLForTestWithMax(t, expr, input, onError, defaultMaxRecordBytes)
}

// runJSONLForTestWithMax is runJSONLForTestWithMode with an explicit
// --max-record-bytes limit.
func runJSONLForTestWithMax(t *testing.T, expr, input, onError string, maxRecordBytes int) (string, string, int) {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	var out, errOut bytes.Buffer
	code := processJSONL(compiled, strings.NewReader(input), &out, &errOut, onError, maxRecordBytes)
	return out.String(), errOut.String(), code
}

func TestJSONLBasicOutput(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLNullResult(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "{\"a\":1}\n{\"b\":2}\n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "null\nnull\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "\n{\"foo\":\"bar\"}\n\n{\"foo\":\"baz\"}\n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLWhitespaceOnlyLineSkipped(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "   \n{\"foo\":\"bar\"}\n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLCRLF(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "{\"foo\":\"bar\"}\r\n{\"foo\":\"baz\"}\r\n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLLastLineNoNewline(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLOnlyBlankLines(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "\n\n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLArrayResult(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "{\"foo\":[1,2,3]}\n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "[1,2,3]\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLTrailingWhitespaceAfterJSON(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "{\"foo\":\"bar\"}   \n")
	if code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLBadJSONStopsWithLineNumber(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo", "{\"foo\":\"bar\"}\nnot-json\n{\"foo\":\"baz\"}\n")
	if code == 0 {
		t.Fatalf("exit = 0, want non-zero")
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q, want only first line", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want physical line number 2", errOut)
	}
}

func TestJSONLBadJSONLineNumberCountsBlankLines(t *testing.T) {
	_, errOut, code := runJSONLForTest(t, "foo", "\n{\"foo\":\"bar\"}\nnot-json\n")
	if code == 0 {
		t.Fatalf("exit = 0, want non-zero")
	}
	if !strings.Contains(errOut, "line 3") {
		t.Fatalf("stderr = %q, want physical line number 3", errOut)
	}
}

func TestJSONLSyntaxErrorBeforeReading(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newJSONLCLIContext()
		if code := runJSONL(ctx, "bax[expre]ssion"); code == 0 {
			t.Errorf("exit = 0, want non-zero")
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "SyntaxError") {
		t.Fatalf("stderr = %q, want SyntaxError", errOut)
	}
}

func TestJSONLRuntimeErrorStops(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "length(@, @)", "{\"a\":1}\n{\"a\":2}\n")
	if code == 0 {
		t.Fatalf("exit = 0, want non-zero")
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want line 1", errOut)
	}
}

// newJSONLCLIContext builds a minimal cli.Context for runJSONL. runJSONL only
// reads the "filename", "on-error" and "max-record-bytes" flags, which default
// to "", "stop" and defaultMaxRecordBytes respectively when absent from the
// set.
func newJSONLCLIContext() *cli.Context {
	return newJSONLCLIContextWithFlags("", "")
}

// newJSONLCLIContextWithOnError builds a minimal cli.Context with the
// "on-error" flag set to onError (empty means the flag is unset, so runJSONL
// observes the stop default).
func newJSONLCLIContextWithOnError(onError string) *cli.Context {
	return newJSONLCLIContextWithFlags(onError, "")
}

// newJSONLCLIContextWithMaxRecordBytes builds a minimal cli.Context with the
// "max-record-bytes" flag set to maxRecordBytes (empty means the flag is
// unset, so runJSONL observes the default).
func newJSONLCLIContextWithMaxRecordBytes(maxRecordBytes string) *cli.Context {
	return newJSONLCLIContextWithFlags("", maxRecordBytes)
}

// newJSONLCLIContextWithFlags builds a minimal cli.Context with "on-error" and
// "max-record-bytes" defined and optionally set. An empty value leaves the
// corresponding flag unset (so the default applies).
func newJSONLCLIContextWithFlags(onError, maxRecordBytes string) *cli.Context {
	set := flag.NewFlagSet("test", flag.ContinueOnError)
	set.String("on-error", "stop", "")
	if onError != "" {
		if err := set.Set("on-error", onError); err != nil {
			panic(err)
		}
	}
	set.Int("max-record-bytes", defaultMaxRecordBytes, "")
	if maxRecordBytes != "" {
		if err := set.Set("max-record-bytes", maxRecordBytes); err != nil {
			panic(err)
		}
	}
	return cli.NewContext(cli.NewApp(), set, nil)
}

// newFullCLIContext parses args against the application's real flag set and
// returns a cli.Context, letting tests exercise runMain with realistic flag
// parsing (including explicit vs. default flags, which IsSet relies on).
func newFullCLIContext(t *testing.T, args []string) *cli.Context {
	t.Helper()
	app := cli.NewApp()
	app.Name = "jp"
	app.Flags = appFlags()
	set := flag.NewFlagSet("test", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse %v: %v", args, err)
	}
	return cli.NewContext(app, set, nil)
}

// captureStdoutStderr runs fn while redirecting os.Stdout and os.Stderr to
// pipes, then returns the captured output. It is not safe for parallel tests.
func captureStdoutStderr(t *testing.T, fn func()) (string, string) {
	t.Helper()
	oldOut, oldErr := os.Stdout, os.Stderr
	rOut, wOut, err := os.Pipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	rErr, wErr, err := os.Pipe()
	if err != nil {
		t.Fatalf("stderr pipe: %v", err)
	}
	os.Stdout, os.Stderr = wOut, wErr
	fn()
	wOut.Close()
	wErr.Close()
	os.Stdout, os.Stderr = oldOut, oldErr

	var bOut, bErr bytes.Buffer
	io.Copy(&bOut, rOut)
	io.Copy(&bErr, rErr)
	return bOut.String(), bErr.String()
}

// syncBuffer is a mutex-guarded bytes.Buffer for cross-goroutine use in the
// streaming test.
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

// TestJSONLStreamsOutputBeforeEOF verifies that a complete line's result is
// written as soon as it is read, before the input reaches EOF.
func TestJSONLStreamsOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	out := &syncBuffer{}
	errOut := &syncBuffer{}
	compiled, err := jmespath.Compile("foo")
	if err != nil {
		t.Fatalf("compile: %v", err)
	}

	done := make(chan int, 1)
	go func() {
		done <- processJSONL(compiled, pr, out, errOut, "stop", defaultMaxRecordBytes)
	}()

	if _, err := pw.Write([]byte("{\"foo\":\"bar\"}\n")); err != nil {
		t.Fatalf("pipe write: %v", err)
	}

	deadline := time.Now().Add(3 * time.Second)
	for !strings.Contains(out.String(), "\"bar\"") {
		if time.Now().After(deadline) {
			pw.Close()
			t.Fatalf("expected output to be streamed before EOF; got %q", out.String())
		}
		time.Sleep(5 * time.Millisecond)
	}

	if err := pw.Close(); err != nil {
		t.Fatalf("pipe close: %v", err)
	}
	if code := <-done; code != 0 {
		t.Fatalf("exit = %d, stderr = %s", code, errOut.String())
	}
	if got, want := out.String(), "\"bar\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

// errReader always fails its Read calls, exercising the stream read-error path.
type errReader struct{ err error }

func (r errReader) Read([]byte) (int, error) { return 0, r.err }

// errWriter always fails its Write calls, exercising the stream write-error
// path.
type errWriter struct{ err error }

func (w errWriter) Write([]byte) (int, error) { return 0, w.err }

func TestJSONLOnErrorSkipContinuesPastBadJSON(t *testing.T) {
	out, errOut, code := runJSONLForTestWithMode(t, "foo",
		"{\"foo\":\"a\"}\nnot-json\n{\"foo\":\"b\"}\n", "skip")
	if code != 2 {
		t.Fatalf("exit = %d, want 2 (stderr=%s)", code, errOut)
	}
	if out != "\"a\"\n\"b\"\n" {
		t.Fatalf("output = %q, want good lines only", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want physical line number 2", errOut)
	}
}

func TestJSONLOnErrorSkipContinuesPastEvalError(t *testing.T) {
	out, errOut, code := runJSONLForTestWithMode(t, "length(@, @)",
		"{\"a\":1}\n{\"a\":2}\n", "skip")
	if code != 2 {
		t.Fatalf("exit = %d, want 2 (stderr=%s)", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (both lines are eval errors)", out)
	}
	if !strings.Contains(errOut, "line 1") || !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want line numbers 1 and 2", errOut)
	}
}

func TestJSONLOnErrorSkipNoErrorsExitsZero(t *testing.T) {
	out, errOut, code := runJSONLForTestWithMode(t, "foo",
		"{\"foo\":\"a\"}\n{\"foo\":\"b\"}\n", "skip")
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr=%s)", code, errOut)
	}
	if out != "\"a\"\n\"b\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestJSONLMultipleJSONValuesLineNumber(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo",
		"{\"foo\":\"a\"}\n{\"a\":1} {\"b\":2}\n{\"foo\":\"c\"}\n")
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "\"a\"\n" {
		t.Fatalf("output = %q, want only first line before stop", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want physical line number 2", errOut)
	}
}

func TestJSONLTrailingGarbageLineNumber(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "foo",
		"{\"foo\":\"a\"}\n{\"foo\":\"b\"} junk\n")
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "\"a\"\n" {
		t.Fatalf("output = %q, want only first line before stop", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want physical line number 2", errOut)
	}
}

func TestJSONLEvalErrorExitsTwo(t *testing.T) {
	out, errOut, code := runJSONLForTest(t, "length(@, @)", "{\"a\":1}\n")
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want line 1", errOut)
	}
}

func TestJSONLReadErrorExitsThree(t *testing.T) {
	compiled, err := jmespath.Compile("foo")
	if err != nil {
		t.Fatalf("compile: %v", err)
	}
	var out, errOut bytes.Buffer
	code := processJSONL(compiled, errReader{errors.New("read boom")}, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit = %d, want 3 (stderr=%s)", code, errOut.String())
	}
}

func TestJSONLWriteErrorExitsThree(t *testing.T) {
	compiled, err := jmespath.Compile("foo")
	if err != nil {
		t.Fatalf("compile: %v", err)
	}
	var errOut bytes.Buffer
	code := processJSONL(compiled, strings.NewReader("{\"foo\":\"bar\"}\n"), errWriter{errors.New("write boom")}, &errOut, "stop", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit = %d, want 3 (stderr=%s)", code, errOut.String())
	}
}

func TestJSONLOnErrorInvalidValueExitsOne(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newJSONLCLIContextWithOnError("invalid")
		if code := runJSONL(ctx, "foo"); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "Invalid value for --on-error") {
		t.Fatalf("stderr = %q, want --on-error validation message", errOut)
	}
}

func TestResolveOnError(t *testing.T) {
	cases := []struct {
		raw      string
		wantMode string
		wantCode int
	}{
		{"", "stop", 0},
		{"stop", "stop", 0},
		{"skip", "skip", 0},
		{"invalid", "", 1},
		{"STOP", "", 1},
	}
	for _, tc := range cases {
		mode, code := resolveOnError(tc.raw)
		if mode != tc.wantMode || code != tc.wantCode {
			t.Errorf("resolveOnError(%q) = (%q, %d), want (%q, %d)",
				tc.raw, mode, code, tc.wantMode, tc.wantCode)
		}
	}
}

func TestResolveMaxRecordBytes(t *testing.T) {
	cases := []struct {
		n        int
		wantCode int
	}{
		{1, 0},
		{1048576, 0},
		{67108864, 0},
		{0, 1},
		{-1, 1},
		{67108865, 1},
	}
	for _, tc := range cases {
		if _, code := resolveMaxRecordBytes(tc.n); code != tc.wantCode {
			t.Errorf("resolveMaxRecordBytes(%d) = code %d, want %d", tc.n, code, tc.wantCode)
		}
	}
}

func TestMaxRecordBytesNonIntegerFailsFlagParse(t *testing.T) {
	set := flag.NewFlagSet("test", flag.ContinueOnError)
	set.SetOutput(io.Discard)
	set.Int("max-record-bytes", defaultMaxRecordBytes, "")
	if err := set.Parse([]string{"--max-record-bytes=abc"}); err == nil {
		t.Fatalf("expected non-integer --max-record-bytes to fail flag parsing")
	}
}

func TestJSONLInvalidMaxRecordBytesExitsOne(t *testing.T) {
	for _, v := range []string{"0", "-1", "67108865"} {
		out, errOut := captureStdoutStderr(t, func() {
			ctx := newJSONLCLIContextWithMaxRecordBytes(v)
			if code := runJSONL(ctx, "foo"); code != 1 {
				t.Errorf("max-record-bytes=%s: exit = %d, want 1", v, code)
			}
		})
		if out != "" {
			t.Fatalf("max-record-bytes=%s: output = %q, want empty", v, out)
		}
		if !strings.Contains(errOut, "Invalid value for --max-record-bytes") {
			t.Fatalf("max-record-bytes=%s: stderr = %q, want --max-record-bytes validation message", v, errOut)
		}
	}
}

// TestJSONLMaxRecordBytesBoundary verifies that a record of exactly N content
// bytes is accepted and one of N+1 content bytes is a record error.
func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	const n = 10
	_, errOut, code := runJSONLForTestWithMax(t, "foo", strings.Repeat("1", n)+"\n", "stop", n)
	if code != 0 {
		t.Fatalf("%d-byte record: exit = %d, stderr = %s", n, code, errOut)
	}
	out, errOut, code := runJSONLForTestWithMax(t, "foo", strings.Repeat("1", n+1)+"\n", "stop", n)
	if code != 2 {
		t.Fatalf("%d-byte record: exit = %d, want 2 (stderr=%s)", n+1, code, errOut)
	}
	if out != "" {
		t.Fatalf("overlong output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want line 1", errOut)
	}
}

// TestJSONLMaxRecordBytesCRLF verifies that a CRLF terminator is not counted
// toward the record length.
func TestJSONLMaxRecordBytesCRLF(t *testing.T) {
	const n = 10
	_, errOut, code := runJSONLForTestWithMax(t, "foo", strings.Repeat("1", n)+"\r\n", "stop", n)
	if code != 0 {
		t.Fatalf("%d-byte CRLF record: exit = %d, stderr = %s", n, code, errOut)
	}
	_, errOut, code = runJSONLForTestWithMax(t, "foo", strings.Repeat("1", n+1)+"\r\n", "stop", n)
	if code != 2 {
		t.Fatalf("%d-byte CRLF record: exit = %d, want 2 (stderr=%s)", n+1, code, errOut)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want line 1", errOut)
	}
}

// TestJSONLMaxRecordBytesBlankLineOverlong verifies that a blank
// (whitespace-only) line is length-checked before being skipped.
func TestJSONLMaxRecordBytesBlankLineOverlong(t *testing.T) {
	out, errOut, code := runJSONLForTestWithMax(t, "foo", "12\n   \n34\n", "stop", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2 (stderr=%s)", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("output = %q, want only the first record", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut)
	}
}

// TestJSONLMaxRecordBytesSkipRecovers verifies that skip discards an overlong
// record and keeps processing later records, but still exits 2.
func TestJSONLMaxRecordBytesSkipRecovers(t *testing.T) {
	out, errOut, code := runJSONLForTestWithMax(t, "foo", "12\n345\n67\n", "skip", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2 (stderr=%s)", code, errOut)
	}
	if out != "null\nnull\n" {
		t.Fatalf("output = %q, want records 1 and 3", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut)
	}
}

// TestJSONLMaxRecordBytesStopExitsTwo verifies that stop halts at the first
// overlong record after keeping already-written output.
func TestJSONLMaxRecordBytesStopExitsTwo(t *testing.T) {
	out, errOut, code := runJSONLForTestWithMax(t, "foo", "12\n345\n67\n", "stop", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2 (stderr=%s)", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("output = %q, want only the first record", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut)
	}
}

// TestReadJSONLRecordBoundedMemory verifies that an arbitrarily long record is
// not accumulated in memory: only up to maxRecordBytes+2 raw bytes are
// retained and the rest is discarded.
func TestReadJSONLRecordBoundedMemory(t *testing.T) {
	const max = 16
	huge := strings.Repeat("a", 1024*1024)
	r := bufio.NewReaderSize(strings.NewReader(huge+"\n"), jsonlReadBufferSize)
	content, overlong, err := readJSONLRecord(r, max)
	if err != nil {
		t.Fatalf("readJSONLRecord: %v", err)
	}
	if !overlong {
		t.Fatalf("overlong = false, want true")
	}
	if len(content) > max+2 {
		t.Fatalf("retained %d bytes, want <= %d", len(content), max+2)
	}
}

// TestJSONLMaxRecordBytesSkipHugeOverlong combines a genuinely overlong record
// with skip recovery to confirm bounded discard and continued processing.
func TestJSONLMaxRecordBytesSkipHugeOverlong(t *testing.T) {
	huge := strings.Repeat("x", 1024*1024)
	input := "12\n" + huge + "\n34\n"
	out, errOut, code := runJSONLForTestWithMax(t, "foo", input, "skip", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2 (stderr=%s)", code, errOut)
	}
	if out != "null\nnull\n" {
		t.Fatalf("output = %q, want records 1 and 3", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut)
	}
}

func TestLegacyModeExplicitOnErrorExitsOne(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--on-error=skip", "foo"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--on-error") {
		t.Fatalf("stderr = %q, want --on-error usage message", errOut)
	}
}

func TestLegacyModeExplicitMaxRecordBytesExitsOne(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--max-record-bytes=10", "foo"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--max-record-bytes") {
		t.Fatalf("stderr = %q, want --max-record-bytes usage message", errOut)
	}
}

// TestLegacyModeWithoutJSONLFlagsKeepsWorking verifies that leaving the
// jsonl-only flags unset keeps the legacy single-document mode unchanged.
func TestLegacyModeWithoutJSONLFlagsKeepsWorking(t *testing.T) {
	dir := t.TempDir()
	file := filepath.Join(dir, "input.json")
	if err := os.WriteFile(file, []byte(`{"foo":"bar"}`), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	var code int
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--filename", file, "foo"})
		code = runMain(ctx)
	})
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr=%s)", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q, want %q", out, "\"bar\"\n")
	}
}

// TestJSONLPositionalExpressionEntry verifies that in --jsonl mode the
// expression can be provided as a positional argument.
func TestJSONLPositionalExpressionEntry(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n"), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	var code int
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--filename", input, "foo"})
		code = runMain(ctx)
	})
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr=%s)", code, errOut)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("output = %q, want %q", out, "\"bar\"\n\"baz\"\n")
	}
}

// TestJSONLExprFileEntry verifies that in --jsonl mode the expression can be
// read from a file via -e/--expr-file.
func TestJSONLExprFileEntry(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"bar\"}\n"), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	expr := filepath.Join(dir, "expr.txt")
	if err := os.WriteFile(expr, []byte("foo"), 0o644); err != nil {
		t.Fatalf("write expr: %v", err)
	}
	var code int
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--filename", input, "--expr-file", expr})
		code = runMain(ctx)
	})
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr=%s)", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q, want %q", out, "\"bar\"\n")
	}
}

// TestJSONLBothExpressionEntriesExitsOne verifies that providing both a
// positional expression and -e/--expr-file is a usage error.
func TestJSONLBothExpressionEntriesExitsOne(t *testing.T) {
	dir := t.TempDir()
	expr := filepath.Join(dir, "expr.txt")
	if err := os.WriteFile(expr, []byte("foo"), 0o644); err != nil {
		t.Fatalf("write expr: %v", err)
	}
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--expr-file", expr, "foo"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "expr-file") {
		t.Fatalf("stderr = %q, want expr-file usage message", errOut)
	}
}

// TestJSONLPositionalSyntaxErrorExitsOne verifies a positional expression with
// a syntax error is reported as a usage error and exits 1.
func TestJSONLPositionalSyntaxErrorExitsOne(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"bar\"}\n"), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--filename", input, "bax[expre]ssion"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "SyntaxError") {
		t.Fatalf("stderr = %q, want SyntaxError", errOut)
	}
}

// TestJSONLExprFileSyntaxErrorExitsOne verifies an expression read from
// -e/--expr-file with a syntax error is reported as a usage error and exits 1.
func TestJSONLExprFileSyntaxErrorExitsOne(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"bar\"}\n"), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	expr := filepath.Join(dir, "expr.txt")
	if err := os.WriteFile(expr, []byte("bax[expre]ssion"), 0o644); err != nil {
		t.Fatalf("write expr: %v", err)
	}
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--filename", input, "--expr-file", expr})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "SyntaxError") {
		t.Fatalf("stderr = %q, want SyntaxError", errOut)
	}
}

// TestJSONLASTWithJSONLExitsOne verifies --ast combined with --jsonl is a
// usage error and exits 1 without printing an AST.
func TestJSONLASTWithJSONLExitsOne(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--ast", "foo"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--ast") {
		t.Fatalf("stderr = %q, want --ast usage message", errOut)
	}
}

// TestJSONLUnquotedWithJSONLExitsOne verifies an actually-enabled --unquoted
// combined with --jsonl is a usage error and exits 1.
func TestJSONLUnquotedWithJSONLExitsOne(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--unquoted", "foo"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--unquoted") {
		t.Fatalf("stderr = %q, want --unquoted usage message", errOut)
	}
}

// TestJSONLUnquotedFalseAllowed verifies --unquoted=false is not treated as
// enabled, so --jsonl keeps working with quoted output.
func TestJSONLUnquotedFalseAllowed(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"bar\"}\n"), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	var code int
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--unquoted=false", "--filename", input, "foo"})
		code = runMain(ctx)
	})
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr=%s)", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q, want %q", out, "\"bar\"\n")
	}
}

// TestQueryAliasFlagRegistered verifies --query-alias is part of the real flag
// set (and therefore shown by --help).
func TestQueryAliasFlagRegistered(t *testing.T) {
	for _, f := range appFlags() {
		if sf, ok := f.(cli.StringFlag); ok && sf.Name == "query-alias" {
			return
		}
	}
	t.Fatal("--query-alias flag not registered in appFlags")
}

// TestResolveQueryAlias verifies the three supported aliases map to the exact
// JMESPath expressions and that anything else is rejected.
func TestResolveQueryAlias(t *testing.T) {
	cases := []struct {
		alias    string
		wantExpr string
		wantCode int
	}{
		{"alias_k037", "record.payload.f_7c63307562bc291e9770d2643d3e8dbc", 0},
		{"alias_k081", "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0", 0},
		{"alias_k109", "record.payload.f_969998fa68ffb5e4c030958b7bf68743", 0},
		{"alias_k001", "", 1},
		{"alias_k128", "", 1},
		{"alias_k038", "", 1},
		{"foo", "", 1},
		{"", "", 1},
	}
	for _, tc := range cases {
		expr, code := resolveQueryAlias(tc.alias)
		if expr != tc.wantExpr || code != tc.wantCode {
			t.Errorf("resolveQueryAlias(%q) = (%q, %d), want (%q, %d)",
				tc.alias, expr, code, tc.wantExpr, tc.wantCode)
		}
	}
}

// TestJSONLQueryAliasResolvesAndEvaluates verifies that each supported alias is
// resolved to its JMESPath expression and evaluated against every input line.
func TestJSONLQueryAliasResolvesAndEvaluates(t *testing.T) {
	aliases := []struct {
		alias string
		field string
	}{
		{"alias_k037", "f_7c63307562bc291e9770d2643d3e8dbc"},
		{"alias_k081", "f_c8720bffcec25512f88bd5f401cb0ed0"},
		{"alias_k109", "f_969998fa68ffb5e4c030958b7bf68743"},
	}
	for _, tc := range aliases {
		dir := t.TempDir()
		input := filepath.Join(dir, "input.jsonl")
		content := fmt.Sprintf("{\"record\":{\"payload\":{\"%s\":\"%s\"}}}\n", tc.field, tc.alias)
		if err := os.WriteFile(input, []byte(content), 0o644); err != nil {
			t.Fatalf("write input: %v", err)
		}
		var code int
		out, errOut := captureStdoutStderr(t, func() {
			ctx := newFullCLIContext(t, []string{"--jsonl", "--query-alias", tc.alias, "--filename", input})
			code = runMain(ctx)
		})
		if code != 0 {
			t.Fatalf("%s: exit = %d, want 0 (stderr=%s)", tc.alias, code, errOut)
		}
		if want := fmt.Sprintf("%q\n", tc.alias); out != want {
			t.Fatalf("%s: output = %q, want %q", tc.alias, out, want)
		}
	}
}

// TestJSONLQueryAliasUnknownExitsOne verifies that any unknown alias (including
// other aliases from the reference table) is a usage error and exits 1.
func TestJSONLQueryAliasUnknownExitsOne(t *testing.T) {
	for _, alias := range []string{"alias_k001", "alias_k128", "alias_k038", "foo"} {
		out, errOut := captureStdoutStderr(t, func() {
			ctx := newFullCLIContext(t, []string{"--jsonl", "--query-alias", alias})
			if code := runMain(ctx); code != 1 {
				t.Errorf("%s: exit = %d, want 1", alias, code)
			}
		})
		if out != "" {
			t.Fatalf("%s: output = %q, want empty", alias, out)
		}
		if !strings.Contains(errOut, "--query-alias") {
			t.Fatalf("%s: stderr = %q, want --query-alias usage message", alias, errOut)
		}
	}
}

// TestJSONLQueryAliasWithPositionalExitsOne verifies --query-alias combined with
// a positional expression is a usage error and exits 1.
func TestJSONLQueryAliasWithPositionalExitsOne(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--query-alias", "alias_k037", "foo"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--query-alias") {
		t.Fatalf("stderr = %q, want --query-alias usage message", errOut)
	}
}

// TestJSONLQueryAliasWithExprFileExitsOne verifies --query-alias combined with
// -e/--expr-file is a usage error and exits 1.
func TestJSONLQueryAliasWithExprFileExitsOne(t *testing.T) {
	dir := t.TempDir()
	expr := filepath.Join(dir, "expr.txt")
	if err := os.WriteFile(expr, []byte("foo"), 0o644); err != nil {
		t.Fatalf("write expr: %v", err)
	}
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--jsonl", "--query-alias", "alias_k037", "--expr-file", expr})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--query-alias") {
		t.Fatalf("stderr = %q, want --query-alias usage message", errOut)
	}
}

// TestQueryAliasWithoutJSONLExitsOne verifies --query-alias used outside
// --jsonl mode is a usage error and exits 1.
func TestQueryAliasWithoutJSONLExitsOne(t *testing.T) {
	out, errOut := captureStdoutStderr(t, func() {
		ctx := newFullCLIContext(t, []string{"--query-alias", "alias_k037", "foo"})
		if code := runMain(ctx); code != 1 {
			t.Errorf("exit = %d, want 1", code)
		}
	})
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if !strings.Contains(errOut, "--query-alias") {
		t.Fatalf("stderr = %q, want --query-alias usage message", errOut)
	}
}

// buildJPBinary compiles the real jp CLI into dir and returns the binary path.
// Building and running the actual binary (rather than calling runJSONL directly)
// exercises the full CLI end to end: flag parsing, the main entrypoint, exit
// codes and the os.Stdout pipe the subprocess writes to.
func buildJPBinary(t *testing.T, dir string) string {
	t.Helper()
	_, thisFile, _, ok := runtime.Caller(0)
	if !ok {
		t.Fatal("runtime.Caller failed")
	}
	bin := filepath.Join(dir, "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	cmd.Dir = filepath.Dir(thisFile)
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	return bin
}

// readLineWithTimeout reads one line from r, failing the test if no line is
// available within d. The buffered channel lets a reader goroutine left blocked
// by a failed test exit without leaking once the subprocess is reaped.
func readLineWithTimeout(t *testing.T, r *bufio.Reader, d time.Duration) string {
	t.Helper()
	type result struct {
		line string
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		line, err := r.ReadString('\n')
		ch <- result{line, err}
	}()
	select {
	case res := <-ch:
		if res.err != nil {
			t.Fatalf("read line: %v", res.err)
		}
		return res.line
	case <-time.After(d):
		t.Fatalf("timed out after %v waiting for output", d)
		return ""
	}
}

// reapOnCleanup closes stdin and, if the test body has not already waited for
// the process, kills and reaps it so a failing test never leaks a child.
func reapOnCleanup(t *testing.T, cmd *exec.Cmd, stdin io.Closer) {
	t.Helper()
	t.Cleanup(func() {
		stdin.Close()
		if cmd.ProcessState == nil {
			cmd.Process.Kill()
			cmd.Wait()
		}
	})
}

// TestJSONLSubprocessStreamsOutputBeforeEOF starts the real jp binary as a
// subprocess, writes one complete record while keeping stdin open, and verifies
// the first result is already readable from stdout before stdin reaches EOF.
func TestJSONLSubprocessStreamsOutputBeforeEOF(t *testing.T) {
	bin := buildJPBinary(t, t.TempDir())

	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, bin, "--jsonl", "foo")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	stderr, err := cmd.StderrPipe()
	if err != nil {
		t.Fatalf("stderr pipe: %v", err)
	}

	if err := cmd.Start(); err != nil {
		t.Fatalf("start: %v", err)
	}
	reapOnCleanup(t, cmd, stdin)

	// Write the first complete record but keep stdin open: the result must be
	// readable now, before any EOF is sent.
	if _, err := stdin.Write([]byte("{\"foo\":\"bar\"}\n")); err != nil {
		t.Fatalf("write stdin: %v", err)
	}
	line := readLineWithTimeout(t, bufio.NewReader(stdout), 5*time.Second)
	if line != "\"bar\"\n" {
		t.Fatalf("first output line = %q, want %q", line, "\"bar\"\n")
	}

	// Close stdin and confirm the process finishes cleanly with no further
	// output and exit code 0.
	if err := stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}
	var rest, errBuf bytes.Buffer
	if _, err := io.Copy(&rest, stdout); err != nil {
		t.Fatalf("read rest of stdout: %v", err)
	}
	if _, err := io.Copy(&errBuf, stderr); err != nil {
		t.Fatalf("read stderr: %v", err)
	}
	if err := cmd.Wait(); err != nil {
		t.Fatalf("wait: %v (stderr=%s)", err, errBuf.String())
	}
	if rest.String() != "" {
		t.Fatalf("unexpected extra stdout = %q", rest.String())
	}
}

// TestJSONLSubprocessSkipOverlongRecovers starts the real jp binary with
// --jsonl --on-error=skip and a small --max-record-bytes, feeds it a normal
// record, an overlong record, then another normal record, and verifies the
// overlong record is discarded with the correct physical line number, the later
// record is still processed, and the process exits with code 2.
func TestJSONLSubprocessSkipOverlongRecovers(t *testing.T) {
	bin := buildJPBinary(t, t.TempDir())

	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, bin, "--jsonl", "--on-error=skip", "--max-record-bytes=2", "foo")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	stderr, err := cmd.StderrPipe()
	if err != nil {
		t.Fatalf("stderr pipe: %v", err)
	}

	if err := cmd.Start(); err != nil {
		t.Fatalf("start: %v", err)
	}
	reapOnCleanup(t, cmd, stdin)

	// normal record (line 1) -> overlong record (line 2) -> normal record
	// (line 3). The overlong line is written in a single Write; the child drains
	// and discards it as it streams, so this does not deadlock.
	if _, err := stdin.Write([]byte("12\n")); err != nil {
		t.Fatalf("write line 1: %v", err)
	}
	if _, err := stdin.Write([]byte(strings.Repeat("x", 1024*1024) + "\n")); err != nil {
		t.Fatalf("write overlong line: %v", err)
	}
	if _, err := stdin.Write([]byte("34\n")); err != nil {
		t.Fatalf("write line 3: %v", err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}

	var outBuf, errBuf bytes.Buffer
	if _, err := io.Copy(&outBuf, stdout); err != nil {
		t.Fatalf("read stdout: %v", err)
	}
	if _, err := io.Copy(&errBuf, stderr); err != nil {
		t.Fatalf("read stderr: %v", err)
	}
	err = cmd.Wait()
	if ee, ok := err.(*exec.ExitError); !ok || ee.ExitCode() != 2 {
		t.Fatalf("wait: exit = %v, want 2 (stderr=%s)", err, errBuf.String())
	}
	if got, want := outBuf.String(), "null\nnull\n"; got != want {
		t.Fatalf("output = %q, want %q (records 1 and 3)", got, want)
	}
	if !strings.Contains(errBuf.String(), "line 2") {
		t.Fatalf("stderr = %q, want physical line number 2", errBuf.String())
	}
}
