package main

import (
	"bufio"
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

// subprocessTimeout bounds individual stdin writes and stdout/stderr reads in
// the real-subprocess regression tests, so a hung child process fails the test
// instead of deadlocking it.
const subprocessTimeout = 10 * time.Second

func mustCompile(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("jmespath.Compile(%q) failed: %v", expression, err)
	}
	return compiled
}

// syncBuffer is a goroutine-safe bytes.Buffer used by the streaming test, where
// processJSONL writes from a separate goroutine while the test reads progress.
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

// errorReader always returns err without consuming any input.
type errorReader struct{ err error }

func (r errorReader) Read(p []byte) (int, error) {
	return 0, r.err
}

func TestProcessJSONLOrderAndNull(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\nnull\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	compiled := mustCompile(t, "a")
	// Blank and whitespace-only lines must be skipped without producing output.
	input := strings.NewReader("{\"a\":1}\n\n   \n\t\n{\"a\":2}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesCountTowardLineNumber(t *testing.T) {
	compiled := mustCompile(t, "a")
	// The bad JSON line is physical line 3: line 1 is valid, line 2 is blank.
	input := strings.NewReader("{\"a\":1}\n\nnot json\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected error for bad JSON, got nil")
	}
	if !strings.Contains(err.Error(), "line 3") {
		t.Fatalf("error %q does not reference physical line 3", err)
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q (later lines must not be processed)", got, want)
	}
}

func TestProcessJSONLLineEndings(t *testing.T) {
	compiled := mustCompile(t, "a")
	// CRLF, LF, and a final line without a trailing newline are all supported.
	input := strings.NewReader("{\"a\":1}\r\n{\"a\":2}\n{\"a\":3}")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	compiled := mustCompile(t, "a")
	for name, input := range map[string]string{
		"empty":       "",
		"blank lines": "\n\n\n",
		"whitespace":  "   \n\t\n",
	} {
		t.Run(name, func(t *testing.T) {
			var out bytes.Buffer
			code, err := processJSONL(compiled, strings.NewReader(input), &out)
			if err != nil {
				t.Fatalf("processJSONL returned error: %v", err)
			}
			if code != 0 {
				t.Fatalf("processJSONL exit code = %d, want 0", code)
			}
			if out.Len() != 0 {
				t.Fatalf("output = %q, want empty", out.String())
			}
		})
	}
}

func TestProcessJSONLBadJSONStopsWithLineNumber(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\nnot json\n{\"a\":3}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected error for bad JSON, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q (lines after bad JSON must not be processed)", got, want)
	}
}

func TestProcessJSONLStreaming(t *testing.T) {
	compiled := mustCompile(t, "a")
	pr, pw := io.Pipe()
	var out syncBuffer

	type result struct {
		code int
		err  error
	}
	done := make(chan result, 1)
	go func() {
		code, err := processJSONL(compiled, pr, &out)
		done <- result{code: code, err: err}
	}()

	if _, err := io.WriteString(pw, "{\"a\":1}\n"); err != nil {
		t.Fatalf("writing first line: %v", err)
	}

	// The first record must be observable while stdin is still open.
	deadline := time.Now().Add(2 * time.Second)
	for !strings.Contains(out.String(), "1\n") {
		if time.Now().After(deadline) {
			t.Fatalf("first record was not written before input EOF")
		}
		time.Sleep(time.Millisecond)
	}

	if err := pw.Close(); err != nil {
		t.Fatalf("closing pipe: %v", err)
	}
	res := <-done
	if res.err != nil {
		t.Fatalf("processJSONL returned error: %v", res.err)
	}
	if res.code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", res.code)
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestEvaluateJSONLCompileErrorBeforeReadingInput(t *testing.T) {
	// A syntax error must be reported before any input line is read.
	input := errorReader{err: errors.New("input must not be read")}
	var out bytes.Buffer
	code, err := evaluateJSONL("bax[expre]ssion", input, &out)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if err == nil {
		t.Fatal("expected compile error, got nil")
	}
	var syntaxError jmespath.SyntaxError
	if !errors.As(err, &syntaxError) {
		t.Fatalf("expected SyntaxError, got %T: %v", err, err)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
}

func TestEvaluateJSONLCompilesExpressionOnce(t *testing.T) {
	compileCalls := 0
	compile := func(expression string) (*jmespath.JMESPath, error) {
		compileCalls++
		return jmespath.Compile(expression)
	}

	input := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n")
	var out bytes.Buffer
	code, err := evaluateJSONLWithCompiler("a", input, &out, compile)
	if err != nil {
		t.Fatalf("evaluateJSONLWithCompiler returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if compileCalls != 1 {
		t.Fatalf("expression compiled %d times, want exactly 1", compileCalls)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

// failWriter always returns err without writing any bytes.
type failWriter struct{ err error }

func (w failWriter) Write(p []byte) (int, error) {
	return 0, w.err
}

func TestValidOnError(t *testing.T) {
	for mode, want := range map[string]bool{
		"stop":  true,
		"skip":  true,
		"bogus": false,
		"":      false,
		"STOP":  false,
		"stops": false,
	} {
		t.Run(mode, func(t *testing.T) {
			if got := validOnError(mode); got != want {
				t.Fatalf("validOnError(%q) = %v, want %v", mode, got, want)
			}
		})
	}
}

func TestProcessJSONLRecordErrorsStopMode(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, tc := range []struct {
		name    string
		badLine string
	}{
		{"bad JSON", "not json"},
		{"multiple JSON values", `{"a":2} {"a":3}`},
		{"trailing garbage", `{"a":2} x`},
	} {
		t.Run(tc.name, func(t *testing.T) {
			// The failing record is physical line 2; line 3 must not be processed.
			input := strings.NewReader("{\"a\":1}\n" + tc.badLine + "\n{\"a\":9}\n")
			var out bytes.Buffer
			code, err := processJSONL(compiled, input, &out)
			if code != 2 {
				t.Fatalf("exit code = %d, want 2", code)
			}
			if err == nil {
				t.Fatal("expected record error, got nil")
			}
			if !strings.Contains(err.Error(), "line 2") {
				t.Fatalf("error %q does not reference physical line 2", err)
			}
			if got, want := out.String(), "1\n"; got != want {
				t.Fatalf("output = %q, want %q", got, want)
			}
		})
	}
}

func TestProcessJSONLEvalErrorStopMode(t *testing.T) {
	compiled := mustCompile(t, "length(a)")
	// Line 1 is valid (length of an array), line 2 fails (length of a number).
	input := strings.NewReader("{\"a\":[1,2]}\n{\"a\":1}\n{\"a\":[3]}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected evaluation error, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLSkipModeContinuesAndExits2(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\nnot json\n{\"a\":3}\n{\"a\":4}\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOnError(compiled, input, &out, &errOut, "skip")
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "1\n3\n4\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}

func TestProcessJSONLSkipModeEvalErrorContinues(t *testing.T) {
	compiled := mustCompile(t, "length(a)")
	// Line 2 fails (length of a number) and is skipped; line 3 still runs.
	input := strings.NewReader("{\"a\":[1,2]}\n{\"a\":1}\n{\"a\":[3]}\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOnError(compiled, input, &out, &errOut, "skip")
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "2\n1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}

func TestProcessJSONLSkipModeNoErrorsExits0(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\n{\"a\":2}\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOnError(compiled, input, &out, &errOut, "skip")
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if errOut.Len() != 0 {
		t.Fatalf("stderr = %q, want empty", errOut.String())
	}
}

func TestProcessJSONLReadErrorExits3(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, mode := range []string{"stop", "skip"} {
		t.Run(mode, func(t *testing.T) {
			input := errorReader{err: errors.New("read failed")}
			var out, errOut bytes.Buffer
			code, err := processJSONLWithOnError(compiled, input, &out, &errOut, mode)
			if code != 3 {
				t.Fatalf("exit code = %d, want 3", code)
			}
			if err == nil || !strings.Contains(err.Error(), "read failed") {
				t.Fatalf("expected read error, got %v", err)
			}
		})
	}
}

func TestProcessJSONLWriteErrorExits3(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, mode := range []string{"stop", "skip"} {
		t.Run(mode, func(t *testing.T) {
			input := strings.NewReader("{\"a\":1}\n")
			var errOut bytes.Buffer
			code, err := processJSONLWithOnError(compiled, input, failWriter{err: errors.New("write failed")}, &errOut, mode)
			if code != 3 {
				t.Fatalf("exit code = %d, want 3", code)
			}
			if err == nil || !strings.Contains(err.Error(), "write failed") {
				t.Fatalf("expected write error, got %v", err)
			}
		})
	}
}

func TestValidMaxRecordBytes(t *testing.T) {
	for n, want := range map[int]bool{
		1:        true,
		1048576:  true,
		67108864: true,
		0:        false,
		-1:       false,
		67108865: false,
	} {
		t.Run(fmt.Sprintf("%d", n), func(t *testing.T) {
			if got := validMaxRecordBytes(n); got != want {
				t.Fatalf("validMaxRecordBytes(%d) = %v, want %v", n, got, want)
			}
		})
	}
}

func TestProcessJSONLMaxRecordBytesExactBoundary(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "0" is exactly one byte (N) and must be accepted.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("0\n"), &out, io.Discard, "stop", 1)
	if err != nil {
		t.Fatalf("processJSONLWithOptions returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesOneOver(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "10" is two bytes (N+1) and must be rejected as a record error.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("10\n"), &out, io.Discard, "stop", 1)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized line, got nil")
	}
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not reference physical line 1", err)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
}

func TestProcessJSONLMaxRecordBytesCRLFNotCounted(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "0\r\n" has one content byte plus a CRLF terminator; CRLF is not counted.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("0\r\n"), &out, io.Discard, "stop", 1)
	if err != nil {
		t.Fatalf("processJSONLWithOptions returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesCRLFOneOver(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "10\r\n" has two content bytes (N+1) and must be rejected.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("10\r\n"), &out, io.Discard, "stop", 1)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized line, got nil")
	}
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not reference physical line 1", err)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
}

func TestProcessJSONLMaxRecordBytesBlankLineCheckedFirst(t *testing.T) {
	compiled := mustCompile(t, "@")
	// Line 2 is four spaces (4 bytes). With max 3 it must be reported as
	// oversized before being skipped as blank.
	input := strings.NewReader("0\n    \n")
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, io.Discard, "stop", 3)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized blank line, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesStopKeepsOutput(t *testing.T) {
	compiled := mustCompile(t, "@")
	input := strings.NewReader("0\n10\n1\n")
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, io.Discard, "stop", 1)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized line, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q (records after the oversized line must not be processed)", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesSkipContinues(t *testing.T) {
	compiled := mustCompile(t, "@")
	input := strings.NewReader("0\n10\n1\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, &errOut, "skip", 1)
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "0\n1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}

func TestProcessJSONLMaxRecordBytesSkipDiscardsLongLine(t *testing.T) {
	compiled := mustCompile(t, "@")
	// The oversized line is much larger than the internal read chunk so that the
	// bounded discard path is exercised; the following record must still be read.
	oversized := strings.Repeat("x", 256*1024)
	input := strings.NewReader("0\n" + oversized + "\n5\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, &errOut, "skip", 16)
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "0\n5\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}

// buildJPBinary compiles the real jp main package into a fresh temporary
// directory and returns the path to the produced binary. Running the tests
// against a real subprocess exercises the actual CLI wiring rather than the
// in-process helpers used by the tests above.
func buildJPBinary(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("building jp binary: %v\n%s", err, out)
	}
	return bin
}

// jpProcess is a running jp subprocess with its stdin, stdout, and stderr
// pipes. The caller owns the lifecycle: it must Close stdin and call Wait (or
// let the cleanup registered below reap the process on test failure).
type jpProcess struct {
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	stdout *bufio.Reader
	stderr *bufio.Reader
}

// startJPProcess builds a real jp binary, starts it with args, and registers a
// cleanup that kills the process if the test has not already reaped it.
func startJPProcess(t *testing.T, args ...string) *jpProcess {
	t.Helper()
	bin := buildJPBinary(t)
	cmd := exec.Command(bin, args...)
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("StdinPipe: %v", err)
	}
	stdoutPipe, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("StdoutPipe: %v", err)
	}
	stderrPipe, err := cmd.StderrPipe()
	if err != nil {
		t.Fatalf("StderrPipe: %v", err)
	}
	if err := cmd.Start(); err != nil {
		t.Fatalf("starting jp subprocess: %v", err)
	}
	p := &jpProcess{
		cmd:    cmd,
		stdin:  stdin,
		stdout: bufio.NewReader(stdoutPipe),
		stderr: bufio.NewReader(stderrPipe),
	}
	t.Cleanup(func() {
		if p.cmd.ProcessState == nil {
			_ = p.cmd.Process.Kill()
			_ = p.cmd.Wait()
		}
	})
	return p
}

// writeWithTimeout writes data to w and fails the test if the write does not
// complete within subprocessTimeout.
func writeWithTimeout(t *testing.T, w io.Writer, data []byte) {
	t.Helper()
	type result struct {
		n   int
		err error
	}
	done := make(chan result, 1)
	go func() {
		n, err := w.Write(data)
		done <- result{n: n, err: err}
	}()
	select {
	case res := <-done:
		if res.err != nil {
			t.Fatalf("writing to subprocess stdin: %v", res.err)
		}
		if res.n != len(data) {
			t.Fatalf("short write to subprocess stdin: %d of %d bytes", res.n, len(data))
		}
	case <-time.After(subprocessTimeout):
		t.Fatalf("timed out writing to subprocess stdin after %s", subprocessTimeout)
	}
}

// readLineWithTimeout reads a single line from r and fails the test if it does
// not arrive within subprocessTimeout.
func readLineWithTimeout(t *testing.T, r *bufio.Reader) string {
	t.Helper()
	type result struct {
		line string
		err  error
	}
	done := make(chan result, 1)
	go func() {
		line, err := r.ReadString('\n')
		done <- result{line: line, err: err}
	}()
	select {
	case res := <-done:
		if res.err != nil && res.err != io.EOF {
			t.Fatalf("reading from subprocess stdout: %v", res.err)
		}
		return res.line
	case <-time.After(subprocessTimeout):
		t.Fatalf("timed out reading from subprocess after %s", subprocessTimeout)
		return ""
	}
}

// readAllWithTimeout reads r until EOF and fails the test if it does not
// complete within subprocessTimeout.
func readAllWithTimeout(t *testing.T, r *bufio.Reader) string {
	t.Helper()
	type result struct {
		data []byte
		err  error
	}
	done := make(chan result, 1)
	go func() {
		data, err := io.ReadAll(r)
		done <- result{data: data, err: err}
	}()
	select {
	case res := <-done:
		if res.err != nil {
			t.Fatalf("reading from subprocess: %v", res.err)
		}
		return string(res.data)
	case <-time.After(subprocessTimeout):
		t.Fatalf("timed out reading from subprocess after %s", subprocessTimeout)
		return ""
	}
}

func TestJPSubprocessStreamingFirstOutput(t *testing.T) {
	p := startJPProcess(t, "--jsonl", "a")

	// Write the first complete record while keeping stdin open (no EOF yet).
	writeWithTimeout(t, p.stdin, []byte("{\"a\":1}\n"))

	// The first result must be observable on stdout before stdin is closed.
	first := readLineWithTimeout(t, p.stdout)
	if got, want := first, "1\n"; got != want {
		t.Fatalf("first stdout line = %q, want %q", got, want)
	}

	// Closing stdin ends the input; the process must then exit cleanly with no
	// further output or errors.
	if err := p.stdin.Close(); err != nil {
		t.Fatalf("closing subprocess stdin: %v", err)
	}
	if rest := readAllWithTimeout(t, p.stdout); rest != "" {
		t.Fatalf("unexpected extra stdout output = %q, want empty", rest)
	}
	if errOut := readAllWithTimeout(t, p.stderr); errOut != "" {
		t.Fatalf("unexpected stderr output = %q, want empty", errOut)
	}
	if err := p.cmd.Wait(); err != nil {
		t.Fatalf("jp exited with error: %v", err)
	}
	if code := p.cmd.ProcessState.ExitCode(); code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
}

func TestJPSubprocessSkipOversizedRecovers(t *testing.T) {
	const maxBytes = 16
	p := startJPProcess(t, "--jsonl", "--on-error=skip", fmt.Sprintf("--max-record-bytes=%d", maxBytes), "a")

	// The first record exceeds --max-record-bytes and must be reported and
	// skipped without producing any output.
	oversized := strings.Repeat("x", maxBytes+1) + "\n"
	writeWithTimeout(t, p.stdin, []byte(oversized))
	// The following normal record must still be processed after the oversized one.
	writeWithTimeout(t, p.stdin, []byte("{\"a\":3}\n"))

	if err := p.stdin.Close(); err != nil {
		t.Fatalf("closing subprocess stdin: %v", err)
	}

	if got, want := readAllWithTimeout(t, p.stdout), "3\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	stderr := readAllWithTimeout(t, p.stderr)
	if !strings.Contains(stderr, "line 1") {
		t.Fatalf("stderr %q does not reference physical line 1", stderr)
	}
	if !strings.Contains(stderr, fmt.Sprintf("maximum size of %d bytes", maxBytes)) {
		t.Fatalf("stderr %q does not reference the --max-record-bytes limit", stderr)
	}

	err := p.cmd.Wait()
	if err == nil {
		t.Fatal("jp exited 0, want exit code 2")
	}
	if code := p.cmd.ProcessState.ExitCode(); code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
}

// runJP builds a real jp binary, runs it with args and the given input on
// stdin, and returns the process exit code plus captured stdout and stderr. It
// exercises the full CLI flag wiring for the usage-error and compatibility
// regressions below.
func runJP(t *testing.T, input string, args ...string) (int, string, string) {
	return runJPWithEnv(t, nil, input, args...)
}

// runJPWithEnv is runJP with an explicit environment. A nil env inherits the
// test process environment.
func runJPWithEnv(t *testing.T, env []string, input string, args ...string) (int, string, string) {
	t.Helper()
	bin := buildJPBinary(t)
	cmd := exec.Command(bin, args...)
	cmd.Stdin = strings.NewReader(input)
	cmd.Env = env
	var out, errOut bytes.Buffer
	cmd.Stdout = &out
	cmd.Stderr = &errOut
	if err := cmd.Run(); err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			return ee.ExitCode(), out.String(), errOut.String()
		}
		t.Fatalf("running jp: %v", err)
	}
	return 0, out.String(), errOut.String()
}

func TestJSONLExpressionEntryPositional(t *testing.T) {
	code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "a")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "1\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if stderr != "" {
		t.Fatalf("stderr = %q, want empty", stderr)
	}
}

func TestJSONLExpressionEntryExprFile(t *testing.T) {
	for _, flag := range []string{"-e", "--expr-file"} {
		t.Run(flag, func(t *testing.T) {
			expr := filepath.Join(t.TempDir(), "expr")
			if err := os.WriteFile(expr, []byte("a"), 0600); err != nil {
				t.Fatalf("writing expr file: %v", err)
			}
			code, stdout, stderr := runJP(t, "{\"a\":2}\n", "--jsonl", flag, expr)
			if code != 0 {
				t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
			}
			if got, want := stdout, "2\n"; got != want {
				t.Fatalf("stdout = %q, want %q", got, want)
			}
			if stderr != "" {
				t.Fatalf("stderr = %q, want empty", stderr)
			}
		})
	}
}

func TestJSONLExpressionEntryBothSourcesExits1(t *testing.T) {
	expr := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(expr, []byte("a"), 0600); err != nil {
		t.Fatalf("writing expr file: %v", err)
	}
	code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "-e", expr, "a")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if !strings.Contains(stderr, "expr-file") {
		t.Fatalf("stderr %q does not mention --expr-file", stderr)
	}
}

func TestJSONLSyntaxErrorPositionalExits1(t *testing.T) {
	code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
}

func TestJSONLSyntaxErrorExprFileExits1(t *testing.T) {
	expr := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(expr, []byte("bax[expre]ssion"), 0600); err != nil {
		t.Fatalf("writing expr file: %v", err)
	}
	code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "-e", expr)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
}

func TestJSONLSyntaxErrorCheckedBeforeOpeningInput(t *testing.T) {
	// A missing input file must not mask an expression syntax error: the
	// expression is compiled before the input is opened.
	code, stdout, stderr := runJP(t, "", "--jsonl", "-f", "/nonexistent/input.jsonl", "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if strings.Contains(stderr, "input file") {
		t.Fatalf("stderr %q reported an input file error before the expression error", stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
}

func TestJSONLAstIncompatibleExits1(t *testing.T) {
	code, stdout, stderr := runJP(t, "", "--jsonl", "--ast", "a")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if !strings.Contains(stderr, "ast") {
		t.Fatalf("stderr %q does not mention --ast", stderr)
	}
}

func TestJSONLUnquotedIncompatibleExits1(t *testing.T) {
	code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "--unquoted", "a")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if !strings.Contains(stderr, "unquoted") {
		t.Fatalf("stderr %q does not mention --unquoted", stderr)
	}
}

func TestJSONLUnquotedEnvVarIncompatibleExits1(t *testing.T) {
	// JP_UNQUOTED=true makes --unquoted actually enabled even when the flag is
	// not passed, so --jsonl must reject the combination.
	env := append(os.Environ(), "JP_UNQUOTED=true")
	code, stdout, stderr := runJPWithEnv(t, env, "{\"a\":1}\n", "--jsonl", "a")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if !strings.Contains(stderr, "unquoted") {
		t.Fatalf("stderr %q does not mention --unquoted", stderr)
	}
}

func TestJSONLUnquotedFalseAllowed(t *testing.T) {
	code, stdout, stderr := runJP(t, "{\"a\":\"x\"}\n", "--jsonl", "--unquoted=false", "a")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "\"x\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if stderr != "" {
		t.Fatalf("stderr = %q, want empty", stderr)
	}
}

func TestOldModeAstStillWorks(t *testing.T) {
	code, stdout, stderr := runJP(t, "", "--ast", "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if !strings.Contains(stdout, "ASTField") {
		t.Fatalf("stdout %q does not contain the AST output", stdout)
	}
}

func TestOldModeUnquotedStillWorks(t *testing.T) {
	code, stdout, stderr := runJP(t, "{\"a\":\"x\"}\n", "--unquoted", "a")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "x\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestOldModeExprFileStillWorks(t *testing.T) {
	expr := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(expr, []byte("a"), 0600); err != nil {
		t.Fatalf("writing expr file: %v", err)
	}
	code, stdout, stderr := runJP(t, "{\"a\":5}\n", "-e", expr)
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "5\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestOldModeExprFilePrecedenceStillWorks(t *testing.T) {
	// In the old (non-jsonl) mode, --expr-file still takes precedence over a
	// positional expression.
	expr := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(expr, []byte("a"), 0600); err != nil {
		t.Fatalf("writing expr file: %v", err)
	}
	code, stdout, stderr := runJP(t, "{\"a\":1,\"b\":2}\n", "-e", expr, "b")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "1\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

// TestQueryAliasesTable pins the supported --query-alias names and their
// JMESPath expressions byte-for-byte. No alias beyond these three may be
// recognized, and each mapped expression must compile.
func TestQueryAliasesTable(t *testing.T) {
	want := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	if len(queryAliases) != len(want) {
		t.Fatalf("queryAliases has %d entries, want exactly %d", len(queryAliases), len(want))
	}
	for name, expr := range want {
		got, ok := queryAliases[name]
		if !ok {
			t.Fatalf("queryAliases is missing %q", name)
		}
		if got != expr {
			t.Fatalf("queryAliases[%q] = %q, want %q", name, got, expr)
		}
	}
	for name, expr := range queryAliases {
		if _, err := jmespath.Compile(expr); err != nil {
			t.Fatalf("queryAliases[%q] = %q does not compile: %v", name, expr, err)
		}
	}
}

// TestJSONLQueryAliasCorrectMapping verifies that each supported alias resolves
// to its mapped JMESPath expression and produces byte-for-byte the same output
// as writing that expression out explicitly.
func TestJSONLQueryAliasCorrectMapping(t *testing.T) {
	cases := []struct {
		name  string
		expr  string
		field string
		value string
	}{
		{"alias_k037", "record.payload.f_7c63307562bc291e9770d2643d3e8dbc", "f_7c63307562bc291e9770d2643d3e8dbc", "v037"},
		{"alias_k081", "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0", "f_c8720bffcec25512f88bd5f401cb0ed0", "v081"},
		{"alias_k109", "record.payload.f_969998fa68ffb5e4c030958b7bf68743", "f_969998fa68ffb5e4c030958b7bf68743", "v109"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			input := fmt.Sprintf("{\"record\":{\"payload\":{\"%s\":%q}}}\n", tc.field, tc.value)
			code, stdout, stderr := runJP(t, input, "--jsonl", "--query-alias", tc.name)
			if code != 0 {
				t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
			}
			if want := "\"" + tc.value + "\"\n"; stdout != want {
				t.Fatalf("stdout = %q, want %q", stdout, want)
			}
			if stderr != "" {
				t.Fatalf("stderr = %q, want empty", stderr)
			}

			// The alias must behave exactly like its mapped expression.
			code2, stdout2, stderr2 := runJP(t, input, "--jsonl", tc.expr)
			if code2 != 0 {
				t.Fatalf("direct expression exit code = %d, want 0 (stderr=%q)", code2, stderr2)
			}
			if stdout2 != stdout {
				t.Fatalf("alias output %q != direct expression output %q", stdout, stdout2)
			}
		})
	}
}

// TestJSONLQueryAliasUnknownExits1 verifies that any name outside the three
// supported aliases is reported as a usage error and exits 1.
func TestJSONLQueryAliasUnknownExits1(t *testing.T) {
	for _, name := range []string{"foo", "alias_k999"} {
		t.Run(name, func(t *testing.T) {
			code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "--query-alias", name)
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if !strings.Contains(stderr, "query alias") {
				t.Fatalf("stderr %q does not mention an unknown query alias", stderr)
			}
		})
	}
}

// TestJSONLQueryAliasWithPositionalExits1 verifies that --query-alias is
// mutually exclusive with a positional expression argument.
func TestJSONLQueryAliasWithPositionalExits1(t *testing.T) {
	code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "--query-alias", "alias_k037", "a")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if !strings.Contains(stderr, "query-alias") {
		t.Fatalf("stderr %q does not mention --query-alias", stderr)
	}
}

// TestJSONLQueryAliasWithExprFileExits1 verifies that --query-alias is mutually
// exclusive with both -e and --expr-file.
func TestJSONLQueryAliasWithExprFileExits1(t *testing.T) {
	for _, flag := range []string{"-e", "--expr-file"} {
		t.Run(flag, func(t *testing.T) {
			expr := filepath.Join(t.TempDir(), "expr")
			if err := os.WriteFile(expr, []byte("a"), 0600); err != nil {
				t.Fatalf("writing expr file: %v", err)
			}
			code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--jsonl", "--query-alias", "alias_k037", flag, expr)
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if !strings.Contains(stderr, "expr-file") {
				t.Fatalf("stderr %q does not mention --expr-file", stderr)
			}
			if !strings.Contains(stderr, "query-alias") {
				t.Fatalf("stderr %q does not mention --query-alias", stderr)
			}
		})
	}
}

// TestOldModeQueryAliasExits1 verifies that --query-alias is rejected outside
// --jsonl mode.
func TestOldModeQueryAliasExits1(t *testing.T) {
	code, stdout, stderr := runJP(t, "{\"a\":1}\n", "--query-alias", "alias_k037")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if !strings.Contains(stderr, "query-alias") {
		t.Fatalf("stderr %q does not mention --query-alias", stderr)
	}
	if !strings.Contains(stderr, "jsonl") {
		t.Fatalf("stderr %q does not mention --jsonl", stderr)
	}
}
