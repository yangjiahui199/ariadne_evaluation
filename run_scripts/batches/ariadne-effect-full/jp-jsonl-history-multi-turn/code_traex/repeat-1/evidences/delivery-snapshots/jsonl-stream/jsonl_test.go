package main

import (
	"bytes"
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

// runJSONLForTest compiles expr once and runs processJSONL over input,
// returning the stdout text, stderr text and exit code.
func runJSONLForTest(t *testing.T, expr, input string) (string, string, int) {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	var out, errOut bytes.Buffer
	code := processJSONL(compiled, strings.NewReader(input), &out, &errOut)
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

// newJSONLCLIContext builds a minimal cli.Context. runJSONL only reads the
// "filename" string flag, which defaults to "" when absent from the set.
func newJSONLCLIContext() *cli.Context {
	set := flag.NewFlagSet("test", flag.ContinueOnError)
	return cli.NewContext(cli.NewApp(), set, nil)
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
		done <- processJSONL(compiled, pr, out, errOut)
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
