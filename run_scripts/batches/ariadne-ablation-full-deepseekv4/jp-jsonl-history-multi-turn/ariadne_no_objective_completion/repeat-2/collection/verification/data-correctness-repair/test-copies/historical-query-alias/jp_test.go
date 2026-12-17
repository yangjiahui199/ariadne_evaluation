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
)

func runJSONLTest(expression, input string) (int, string, string) {
	return runJSONLOnError(expression, input, "stop")
}

func runJSONLOnError(expression, input, onError string) (int, string, string) {
	return runJSONLMax(expression, input, onError, defaultMaxRecordBytes)
}

func runJSONLMax(expression, input, onError string, maxRecordBytes int) (int, string, string) {
	var out, errOut bytes.Buffer
	code := runJSONL(expression, strings.NewReader(input), &out, &errOut, onError, maxRecordBytes)
	return code, out.String(), errOut.String()
}

func TestRunJSONLOutputsCompactJSONInOrder(t *testing.T) {
	code, out, errOut := runJSONLTest("foo",
		`{"foo":"bar"}`+"\n"+`{"foo":"baz"}`+"\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestRunJSONLNullResultOutputsLiteralNull(t *testing.T) {
	code, out, errOut := runJSONLTest("foo",
		`{"foo":1}`+"\n"+`{"bar":2}`+"\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "1\nnull\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestRunJSONLBlankLinesSkipped(t *testing.T) {
	code, out, errOut := runJSONLTest("foo",
		`{"foo":1}`+"\n\n  \n\t\n"+`{"foo":2}`+"\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestRunJSONLBlankLinesCountedInErrorLine(t *testing.T) {
	code, out, errOut := runJSONLTest("foo",
		`{"foo":1}`+"\n\n{invalid}\n"+`{"foo":4}`+"\n")
	if code == 0 {
		t.Fatal("expected non-zero exit for invalid JSON")
	}
	if out != "1\n" {
		t.Fatalf("unexpected output before error: %q", out)
	}
	if !strings.Contains(errOut, "line 3") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLLineEndings(t *testing.T) {
	codeLF, outLF, errLF := runJSONLTest("foo", `{"foo":1}`+"\n"+`{"foo":2}`+"\n")
	codeCRLF, outCRLF, errCRLF := runJSONLTest("foo", `{"foo":1}`+"\r\n"+`{"foo":2}`+"\r\n")
	if codeLF != 0 || codeCRLF != 0 {
		t.Fatalf("LF exit=%d stderr=%q; CRLF exit=%d stderr=%q", codeLF, errLF, codeCRLF, errCRLF)
	}
	if outLF != outCRLF {
		t.Fatalf("LF output %q differs from CRLF output %q", outLF, outCRLF)
	}
	// Final line without a trailing newline is still processed.
	code, out, errOut := runJSONLTest("foo", `{"foo":1}`+"\n"+`{"foo":2}`)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "1\n2\n" {
		t.Fatalf("unexpected output for unterminated final line: %q", out)
	}
}

func TestRunJSONLEmptyInput(t *testing.T) {
	code, out, errOut := runJSONLTest("foo", "")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("unexpected output for empty input: %q", out)
	}
}

func TestRunJSONLCompilesExpressionBeforeReading(t *testing.T) {
	rec := &readRecorder{r: strings.NewReader(`{"foo":1}`)}
	var out, errOut bytes.Buffer
	code := runJSONL("bax[expre]ssion", rec, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code == 0 {
		t.Fatal("expected non-zero exit for syntax error")
	}
	if rec.called {
		t.Fatal("expression must be compiled before any input is read")
	}
	if !strings.Contains(errOut.String(), "SyntaxError") {
		t.Fatalf("stderr missing syntax error: %q", errOut.String())
	}
}

func TestRunJSONLStreamsBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	defer pr.Close()
	out := &syncBuffer{}
	var errOut bytes.Buffer
	done := make(chan int, 1)
	go func() { done <- runJSONL("foo", pr, out, &errOut, "stop", defaultMaxRecordBytes) }()

	if _, err := pw.Write([]byte(`{"foo":"bar"}` + "\n")); err != nil {
		t.Fatal(err)
	}
	waitFor(t, func() bool { return out.String() == "\"bar\"\n" })
	pw.Close()
	if code := <-done; code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
}

func TestRunJSONLBadJSONStops(t *testing.T) {
	code, out, errOut := runJSONLTest("foo",
		`{"foo":1}`+"\n{broken}\n"+`{"foo":4}`+"\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "1\n" {
		t.Fatalf("unexpected output after invalid JSON: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLMultipleJSONValuesOnLine(t *testing.T) {
	code, out, errOut := runJSONLTest("foo", `{"foo":1}{"foo":2}`+"\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
	if !strings.Contains(errOut, "multiple JSON values") {
		t.Fatalf("stderr missing multiple-values diagnostic: %q", errOut)
	}
}

func TestRunJSONLTrailingGarbage(t *testing.T) {
	code, out, errOut := runJSONLTest("foo", `{"foo":1} trailing`+"\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
	if !strings.Contains(errOut, "trailing data") {
		t.Fatalf("stderr missing trailing-garbage diagnostic: %q", errOut)
	}
}

func TestRunJSONLEvalErrorReportsLine(t *testing.T) {
	// sort(foo) compiles fine but fails at evaluation time when foo is not an
	// array, so it must be reported as a record error (exit 2), not a
	// compile-time syntax error (exit 1).
	code, out, errOut := runJSONLTest("sort(foo)",
		`{"foo":"bar"}`+"\n"+`{"foo":["b","a"]}`+"\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
	if !strings.Contains(errOut, "Error evaluating JMESPath expression") {
		t.Fatalf("stderr missing evaluation error: %q", errOut)
	}
}

func TestRunJSONLSkipContinuesAfterRecordError(t *testing.T) {
	code, out, errOut := runJSONLOnError("foo",
		`{"foo":1}`+"\n{broken}\n"+`{"foo":4}`+"\n", "skip")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "1\n4\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLSkipNoErrorsExitsZero(t *testing.T) {
	code, out, errOut := runJSONLOnError("foo",
		`{"foo":1}`+"\n"+`{"foo":2}`+"\n", "skip")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestRunJSONLSkipEvalErrorContinues(t *testing.T) {
	code, out, errOut := runJSONLOnError("sort(foo)",
		`{"foo":["c","a"]}`+"\n"+`{"foo":"bar"}`+"\n"+`{"foo":["b","a"]}`+"\n", "skip")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "[\"a\",\"c\"]\n[\"a\",\"b\"]\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLRecordLengthBoundary(t *testing.T) {
	// `1` is one byte (allowed at N=1); `10` is two bytes (overlong at N=1).
	code, out, errOut := runJSONLMax("foo", `1`+"\n"+`10`+"\n", "stop", 1)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLRecordLengthBoundaryAllowsN(t *testing.T) {
	// Both records are exactly two bytes, which equals N=2 and must be allowed.
	code, out, errOut := runJSONLMax("foo", `10`+"\n"+`20`+"\n", "stop", 2)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "null\nnull\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestRunJSONLRecordLengthCountsUTF8Bytes(t *testing.T) {
	// '中' is a single rune but three UTF-8 bytes: `"中"` is five bytes and
	// `"中x"` is six bytes, so at N=5 the former is allowed while the latter
	// (N+1) is overlong, proving bytes rather than runes are counted.
	code, out, errOut := runJSONLMax("foo", `"中"`+"\n"+`"中x"`+"\n", "stop", 5)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLRecordLengthLineEndingConsistency(t *testing.T) {
	// The same two-byte content must classify identically whether it is
	// terminated by LF, CRLF or nothing (final line without newline).
	for _, ending := range []string{"\n", "\r\n", ""} {
		code, _, errOut := runJSONLMax("foo", `10`+ending, "stop", 2)
		if code != 0 {
			t.Fatalf("N=2 with ending %q: exit=%d, want 0; stderr=%q", ending, code, errOut)
		}
		code, _, errOut = runJSONLMax("foo", `10`+ending, "stop", 1)
		if code != 2 {
			t.Fatalf("N=1 with ending %q: exit=%d, want 2; stderr=%q", ending, code, errOut)
		}
	}
}

func TestRunJSONLBlankLineLengthChecked(t *testing.T) {
	// A blank line of N+1 spaces is a record error, not silently skipped.
	code, out, errOut := runJSONLMax("foo", `1`+"\n"+`   `+"\n"+`2`+"\n", "stop", 2)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLBlankLineWithinLimitSkipped(t *testing.T) {
	// A blank line of exactly N spaces is within the limit and skipped.
	code, out, errOut := runJSONLMax("foo", `1`+"\n"+`  `+"\n"+`2`+"\n", "stop", 2)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "null\nnull\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestRunJSONLStopOnOverlongRetainsPriorOutput(t *testing.T) {
	// `{"foo":1}` is nine bytes (allowed at N=9); `{"foo":10}` is ten bytes
	// (overlong), after which processing stops and the trailing record is not
	// read or emitted.
	code, out, errOut := runJSONLMax("foo", `{"foo":1}`+"\n"+`{"foo":10}`+"\n"+`{"foo":3}`+"\n", "stop", 9)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "1\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLSkipOverlongRecovers(t *testing.T) {
	code, out, errOut := runJSONLMax("foo", `{"foo":1}`+"\n"+`{"foo":10}`+"\n"+`{"foo":3}`+"\n", "skip", 9)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "1\n3\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLSkipOverlongDiscardsAndRecovers(t *testing.T) {
	// A record far longer than the bufio buffer exercises the bounded-discard
	// path: it is reported and dropped without buffering the whole line, and the
	// following record is still processed in order.
	huge := `"` + strings.Repeat("a", 10000) + `"`
	code, out, errOut := runJSONLMax("foo", `{"foo":1}`+"\n"+huge+"\n"+`{"foo":2}`+"\n", "skip", 64)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", errOut)
	}
}

func TestRunJSONLReadErrorExitsThree(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("foo", &failReader{err: errors.New("boom")}, &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3; stderr = %q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "Error reading input") {
		t.Fatalf("stderr missing read error: %q", errOut.String())
	}
}

func TestRunJSONLWriteErrorExitsThree(t *testing.T) {
	var errOut bytes.Buffer
	code := runJSONL("foo", strings.NewReader(`{"foo":1}`+"\n"), &failWriter{err: errors.New("boom")}, &errOut, "skip", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3; stderr = %q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "Error writing output") {
		t.Fatalf("stderr missing write error: %q", errOut.String())
	}
}

func TestRunJSONLReadErrorOverridesSkipRecordError(t *testing.T) {
	// A stream read error must stop immediately with exit 3, even when skip
	// mode has already recorded a per-record error that would otherwise yield
	// exit 2 at the end.
	pr, pw := io.Pipe()
	var out, errOut bytes.Buffer
	done := make(chan int, 1)
	go func() {
		_, _ = pw.Write([]byte("{broken}\n"))
		_ = pw.CloseWithError(errors.New("boom"))
	}()
	done <- runJSONL("foo", pr, &out, &errOut, "skip", defaultMaxRecordBytes)
	pr.Close()
	code := <-done
	if code != 3 {
		t.Fatalf("exit code = %d, want 3; stderr = %q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "Error reading input") {
		t.Fatalf("stderr missing read error: %q", errOut.String())
	}
}

// failReader always returns err from Read, simulating a stream read error.
type failReader struct {
	err error
}

func (r *failReader) Read(p []byte) (int, error) {
	return 0, r.err
}

// failWriter always returns err from Write, simulating a stream write error.
type failWriter struct {
	err error
}

func (w *failWriter) Write(p []byte) (int, error) {
	return 0, w.err
}

// readRecorder tracks whether the underlying reader was touched.
type readRecorder struct {
	r      io.Reader
	called bool
}

func (r *readRecorder) Read(p []byte) (int, error) {
	r.called = true
	return r.r.Read(p)
}

// syncBuffer is a goroutine-safe byte buffer used by the streaming test.
type syncBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (s *syncBuffer) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.buf.Write(p)
}

func (s *syncBuffer) String() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.buf.String()
}

func waitFor(t *testing.T, cond func() bool) {
	t.Helper()
	deadline := time.Now().Add(2 * time.Second)
	for !cond() {
		if time.Now().After(deadline) {
			t.Fatal("timed out waiting for condition")
		}
		time.Sleep(time.Millisecond)
	}
}

// CLI-level regression tests build the binary once and exercise the full flag
// parsing and stdin/-f paths.

var (
	builtJP  string
	buildErr error
	builtDir string
)

// TestMain builds the jp binary once into a temporary directory and removes it
// when the test binary exits, so the subprocess-based regression tests never
// leave a compiled binary or its directory behind.
func TestMain(m *testing.M) {
	dir, err := os.MkdirTemp("", "jp-test-bin-*")
	if err != nil {
		buildErr = err
	} else {
		builtDir = dir
		builtJP = filepath.Join(dir, "jp")
		out, buildOut := exec.Command("go", "build", "-o", builtJP, ".").CombinedOutput()
		if buildOut != nil {
			buildErr = fmt.Errorf("go build: %v: %s", buildOut, out)
		}
	}
	code := m.Run()
	if builtDir != "" {
		_ = os.RemoveAll(builtDir)
	}
	os.Exit(code)
}

func jpBinary(t *testing.T) string {
	t.Helper()
	if buildErr != nil {
		t.Fatalf("building jp: %v", buildErr)
	}
	return builtJP
}

// waitCmd waits for cmd to exit, killing it and failing the wait with an error
// if it does not exit within timeout. It must only be called once per process.
func waitCmd(cmd *exec.Cmd, timeout time.Duration) error {
	done := make(chan error, 1)
	go func() { done <- cmd.Wait() }()
	select {
	case err := <-done:
		return err
	case <-time.After(timeout):
		_ = cmd.Process.Kill()
		<-done
		return fmt.Errorf("jp did not exit within %s", timeout)
	}
}

func runJP(t *testing.T, stdin string, args ...string) (int, string, string) {
	return runJPEnv(t, stdin, nil, args...)
}

func runJPEnv(t *testing.T, stdin string, env []string, args ...string) (int, string, string) {
	t.Helper()
	cmd := exec.Command(jpBinary(t), args...)
	cmd.Stdin = strings.NewReader(stdin)
	if len(env) > 0 {
		cmd.Env = append(os.Environ(), env...)
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	code := 0
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			code = ee.ExitCode()
		} else {
			t.Fatalf("running jp: %v", err)
		}
	}
	return code, stdout.String(), stderr.String()
}

// writeTempExprFile writes content to a temporary expression file, returning
// its path. The file is removed when the test finishes.
func writeTempExprFile(t *testing.T, content string) string {
	t.Helper()
	f, err := os.CreateTemp("", "jp-expr-*.jmespath")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := f.WriteString(content); err != nil {
		t.Fatal(err)
	}
	if err := f.Close(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = os.Remove(f.Name()) })
	return f.Name()
}

func TestCLIJSONLStdin(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n"+`{"foo":"baz"}`+"\n", "--jsonl", "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestCLIJSONLFile(t *testing.T) {
	f, err := os.CreateTemp("", "jp-input-*.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	defer os.Remove(f.Name())
	if _, err := f.WriteString(`{"foo":1}` + "\n" + `{"foo":2}` + "\n"); err != nil {
		t.Fatal(err)
	}
	if err := f.Close(); err != nil {
		t.Fatal(err)
	}
	code, out, stderr := runJP(t, "", "--jsonl", "-f", f.Name(), "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "1\n2\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestCLIJSONLFileMissing(t *testing.T) {
	code, _, stderr := runJP(t, "", "--jsonl", "-f", "/nonexistent/nope.jsonl", "foo")
	if code == 0 {
		t.Fatal("expected non-zero exit for missing input file")
	}
	if !strings.Contains(stderr, "Error opening input file") {
		t.Fatalf("unexpected stderr: %q", stderr)
	}
}

func TestCLIJSONLHelpListsFlag(t *testing.T) {
	code, out, stderr := runJP(t, "", "--help")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if !strings.Contains(out, "--jsonl") {
		t.Fatalf("help output missing --jsonl: %q", out)
	}
}

func TestCLIOldModeUnchanged(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`, "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	code, out, stderr = runJP(t, `{"foo":"bar"}`, "-u", "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "bar\n" {
		t.Fatalf("unexpected unquoted output: %q", out)
	}
}

func TestCLIJSONLOnErrorDefaultStop(t *testing.T) {
	code, out, stderr := runJP(t,
		`{"foo":1}`+"\n{broken}\n"+`{"foo":4}`+"\n",
		"--jsonl", "foo")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, stderr)
	}
	if out != "1\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", stderr)
	}
}

func TestCLIJSONLOnErrorSkip(t *testing.T) {
	code, out, stderr := runJP(t,
		`{"foo":1}`+"\n{broken}\n"+`{"foo":4}`+"\n",
		"--jsonl", "--on-error=skip", "foo")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, stderr)
	}
	if out != "1\n4\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", stderr)
	}
}

func TestCLIJSONLOnErrorBogusExitsOne(t *testing.T) {
	code, out, stderr := runJP(t,
		`{"foo":1}`+"\n", "--jsonl", "--on-error=bogus", "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "on-error") {
		t.Fatalf("stderr missing option error: %q", stderr)
	}
}

func TestCLIJSONLHelpListsOnErrorFlag(t *testing.T) {
	code, out, stderr := runJP(t, "", "--help")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if !strings.Contains(out, "--on-error") {
		t.Fatalf("help output missing --on-error: %q", out)
	}
}

func TestCLIJSONLMaxRecordBytesBoundary(t *testing.T) {
	// N=1: `1` (one byte) is allowed, `10` (two bytes) is overlong.
	code, out, stderr := runJP(t, `1`+"\n"+`10`+"\n", "--jsonl", "--max-record-bytes=1", "foo")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, stderr)
	}
	if out != "null\n" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("stderr missing physical line number: %q", stderr)
	}
}

func TestCLIJSONLMaxRecordBytesUpperBoundAccepted(t *testing.T) {
	code, out, stderr := runJP(t, `1`+"\n", "--jsonl", "--max-record-bytes=67108864", "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "null\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestCLIJSONLMaxRecordBytesInvalidExitsOne(t *testing.T) {
	for _, v := range []string{"0", "-1", "67108865", "abc", "1.5"} {
		code, out, stderr := runJP(t, "", "--jsonl", "--max-record-bytes="+v, "foo")
		if code != 1 {
			t.Fatalf("value %q: exit code = %d, want 1; stderr = %q", v, code, stderr)
		}
		if out != "" {
			t.Fatalf("value %q: unexpected output %q", v, out)
		}
		if !strings.Contains(stderr, "max-record-bytes") {
			t.Fatalf("value %q: stderr missing option name: %q", v, stderr)
		}
	}
}

func TestCLIJSONLHelpListsMaxRecordBytesFlag(t *testing.T) {
	code, out, stderr := runJP(t, "", "--help")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if !strings.Contains(out, "--max-record-bytes") {
		t.Fatalf("help output missing --max-record-bytes: %q", out)
	}
}

func TestCLIOldModeRejectsJSONLOnlyFlags(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":1}`, "--on-error=stop", "foo")
	if code != 1 {
		t.Fatalf("--on-error: exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("--on-error: unexpected output %q", out)
	}
	if !strings.Contains(stderr, "on-error") {
		t.Fatalf("--on-error: stderr missing option name: %q", stderr)
	}

	code, out, stderr = runJP(t, `{"foo":1}`, "--max-record-bytes=10", "foo")
	if code != 1 {
		t.Fatalf("--max-record-bytes: exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("--max-record-bytes: unexpected output %q", out)
	}
	if !strings.Contains(stderr, "max-record-bytes") {
		t.Fatalf("--max-record-bytes: stderr missing option name: %q", stderr)
	}
}

// Expression-entry and usage-guard regression tests (req-19/req-20). These
// exercise the real jp binary so they also cover CLI flag parsing (including
// the JP_UNQUOTED environment variable), not just the in-process runJSONL path.

func TestCLIJSONLExprFile(t *testing.T) {
	exprFile := writeTempExprFile(t, "foo")
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n"+`{"foo":"baz"}`+"\n", "--jsonl", "-e", exprFile)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestCLIJSONLExprFileLongFlag(t *testing.T) {
	exprFile := writeTempExprFile(t, "foo")
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl", "--expr-file", exprFile)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestCLIJSONLExprBothEntriesRejected(t *testing.T) {
	exprFile := writeTempExprFile(t, "foo")
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl", "-e", exprFile, "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "expr-file") {
		t.Fatalf("stderr missing option name: %q", stderr)
	}
}

func TestCLIJSONLExprFileMissing(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl", "-e", "/nonexistent/nope.jmespath")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "expression file") {
		t.Fatalf("stderr missing expression-file error: %q", stderr)
	}
}

func TestCLIJSONLExprNoEntry(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "argument") {
		t.Fatalf("stderr missing argument error: %q", stderr)
	}
}

func TestCLIJSONLExprSyntaxError(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl", "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("stderr missing syntax error: %q", stderr)
	}
}

func TestCLIJSONLAstRejected(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl", "--ast", "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "ast") {
		t.Fatalf("stderr missing option name: %q", stderr)
	}
}

func TestCLIJSONLUnquotedRejected(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl", "--unquoted", "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "unquoted") {
		t.Fatalf("stderr missing option name: %q", stderr)
	}
}

func TestCLIJSONLUnquotedFalseAllowed(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":"bar"}`+"\n", "--jsonl", "--unquoted=false", "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

func TestCLIJSONLUnquotedEnvRejected(t *testing.T) {
	code, out, stderr := runJPEnv(t, `{"foo":"bar"}`+"\n", []string{"JP_UNQUOTED=true"}, "--jsonl", "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "unquoted") {
		t.Fatalf("stderr missing option name: %q", stderr)
	}
}

func TestCLIJSONLUnquotedFalseOverridesEnv(t *testing.T) {
	// An explicit --unquoted=false overrides JP_UNQUOTED=true, so --unquoted is
	// not "actually enabled" and must not trip the guard.
	code, out, stderr := runJPEnv(t, `{"foo":"bar"}`+"\n", []string{"JP_UNQUOTED=true"}, "--jsonl", "--unquoted=false", "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("unexpected output: %q", out)
	}
}

// Old mode is unaffected by the --jsonl-only guards and expression-entry rule.
func TestCLIOldModeASTAndExprFilePriority(t *testing.T) {
	// --ast still prints the AST and exits 0.
	code, out, stderr := runJP(t, `{"foo":"bar"}`, "--ast", "foo")
	if code != 0 {
		t.Fatalf("--ast: exit code = %d, stderr = %q", code, stderr)
	}
	if !strings.Contains(out, "ASTField") {
		t.Fatalf("--ast output missing AST: %q", out)
	}

	// -e still takes priority over a positional expression in old mode.
	exprFile := writeTempExprFile(t, "foo")
	code, out, stderr = runJP(t, `{"foo":"bar"}`, "-e", exprFile, "bar")
	if code != 0 {
		t.Fatalf("-e priority: exit code = %d, stderr = %q", code, stderr)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("-e priority: unexpected output: %q", out)
	}
}

// --query-alias regression tests. The three supported aliases resolve to their
// JMESPath expressions from the old client's query alias table; any other name,
// and any use outside --jsonl or alongside another expression entry, is a usage
// error (exit 1).

func TestQueryAliasesMatchOriginalTable(t *testing.T) {
	want := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	if len(queryAliases) != len(want) {
		t.Fatalf("queryAliases has %d entries, want %d", len(queryAliases), len(want))
	}
	for name, expr := range want {
		if queryAliases[name] != expr {
			t.Fatalf("queryAliases[%q] = %q, want %q", name, queryAliases[name], expr)
		}
	}
}

func TestCLIJSONLQueryAliasMappings(t *testing.T) {
	cases := []struct {
		alias string
		field string
		value string
	}{
		{"alias_k037", "f_7c63307562bc291e9770d2643d3e8dbc", "k037"},
		{"alias_k081", "f_c8720bffcec25512f88bd5f401cb0ed0", "k081"},
		{"alias_k109", "f_969998fa68ffb5e4c030958b7bf68743", "k109"},
	}
	for _, tc := range cases {
		input := fmt.Sprintf(`{"record":{"payload":{"%s":%q}}}`, tc.field, tc.value)
		code, out, stderr := runJP(t, input+"\n", "--jsonl", "--query-alias="+tc.alias)
		if code != 0 {
			t.Fatalf("%s: exit code = %d, stderr = %q", tc.alias, code, stderr)
		}
		if want := fmt.Sprintf("%q\n", tc.value); out != want {
			t.Fatalf("%s: unexpected output: %q, want %q", tc.alias, out, want)
		}
	}
}

func TestCLIJSONLQueryAliasUnknown(t *testing.T) {
	// alias_k001 and alias_k110 exist in the old table but are not among the
	// three supported aliases; an entirely unknown name must also be rejected.
	for _, alias := range []string{"alias_k001", "alias_k110", "bogus"} {
		code, out, stderr := runJP(t, `{"foo":1}`+"\n", "--jsonl", "--query-alias="+alias)
		if code != 1 {
			t.Fatalf("%s: exit code = %d, want 1; stderr = %q", alias, code, stderr)
		}
		if out != "" {
			t.Fatalf("%s: unexpected output %q", alias, out)
		}
		if !strings.Contains(stderr, "query-alias") {
			t.Fatalf("%s: stderr missing option name: %q", alias, stderr)
		}
	}
}

func TestCLIJSONLQueryAliasRejectsPositional(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":1}`+"\n", "--jsonl", "--query-alias=alias_k037", "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "query-alias") {
		t.Fatalf("stderr missing option name: %q", stderr)
	}
}

func TestCLIJSONLQueryAliasRejectsExprFile(t *testing.T) {
	exprFile := writeTempExprFile(t, "foo")
	code, out, stderr := runJP(t, `{"foo":1}`+"\n", "--jsonl", "--query-alias=alias_k037", "-e", exprFile)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "query-alias") {
		t.Fatalf("stderr missing option name: %q", stderr)
	}
}

func TestCLIQueryAliasRejectsOldMode(t *testing.T) {
	code, out, stderr := runJP(t, `{"foo":1}`, "--query-alias=alias_k037")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1; stderr = %q", code, stderr)
	}
	if out != "" {
		t.Fatalf("unexpected output: %q", out)
	}
	if !strings.Contains(stderr, "query-alias") {
		t.Fatalf("stderr missing option name: %q", stderr)
	}
}

func TestCLIJSONLHelpListsQueryAliasFlag(t *testing.T) {
	code, out, stderr := runJP(t, "", "--help")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, stderr)
	}
	if !strings.Contains(out, "--query-alias") {
		t.Fatalf("help output missing --query-alias: %q", out)
	}
}

// The two tests below exercise the real jp subprocess rather than the in-process
// runJSONL helper, proving the streaming and skip-recovery behaviour across a
// true process boundary. Each manages its own stdin/stdout pipes, waits for the
// process with an explicit timeout, and reaps the child and its pipes even when
// an assertion fails partway through.

func TestCLIJSONLSubprocessStreamsBeforeEOF(t *testing.T) {
	cmd := exec.Command(jpBinary(t), "--jsonl", "foo")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}

	waited := false
	defer func() {
		_ = stdin.Close()
		_ = stdout.Close()
		if !waited {
			_ = cmd.Wait()
		}
	}()

	// Write the first complete record and keep stdin open: the result must be
	// readable before stdin is closed (i.e. before the process sees EOF).
	if _, err := stdin.Write([]byte(`{"foo":"bar"}` + "\n")); err != nil {
		t.Fatal(err)
	}

	firstLine := make(chan string, 1)
	readErr := make(chan error, 1)
	go func() {
		r := bufio.NewReader(stdout)
		line, err := r.ReadString('\n')
		if err != nil && err != io.EOF {
			readErr <- err
			return
		}
		firstLine <- line
	}()

	select {
	case line := <-firstLine:
		if line != "\"bar\"\n" {
			t.Fatalf("first streamed line = %q, want %q", line, "\"bar\"\n")
		}
	case err := <-readErr:
		t.Fatalf("reading first output line: %v (stderr=%q)", err, stderr.String())
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for first output before stdin was closed")
	}

	// Now close stdin and confirm the process exits cleanly.
	if err := stdin.Close(); err != nil {
		t.Fatal(err)
	}
	if err := waitCmd(cmd, 10*time.Second); err != nil {
		t.Fatalf("jp exited with error: %v (stderr=%q)", err, stderr.String())
	}
	waited = true
}

func TestCLIJSONLSubprocessSkipOverlongRecovers(t *testing.T) {
	cmd := exec.Command(jpBinary(t), "--jsonl", "--on-error=skip", "--max-record-bytes=9", "foo")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}

	waited := false
	defer func() {
		_ = stdin.Close()
		if !waited {
			_ = cmd.Wait()
		}
	}()

	// One valid record, one overlong record (10 bytes at N=9) and one more valid
	// record; the overlong one must be bounded-discarded and the next processed.
	if _, err := io.WriteString(stdin, `{"foo":1}`+"\n"+`{"foo":10}`+"\n"+`{"foo":3}`+"\n"); err != nil {
		t.Fatal(err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatal(err)
	}

	err = waitCmd(cmd, 10*time.Second)
	waited = true
	if err == nil {
		t.Fatalf("expected exit code 2, got success; stdout=%q stderr=%q", stdout.String(), stderr.String())
	}
	ee, ok := err.(*exec.ExitError)
	if !ok {
		t.Fatalf("running jp: %v", err)
	}
	if code := ee.ExitCode(); code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr=%q", code, stderr.String())
	}
	if stdout.String() != "1\n3\n" {
		t.Fatalf("unexpected output: %q", stdout.String())
	}
	if !strings.Contains(stderr.String(), "line 2") {
		t.Fatalf("stderr missing physical line number: %q", stderr.String())
	}
}
