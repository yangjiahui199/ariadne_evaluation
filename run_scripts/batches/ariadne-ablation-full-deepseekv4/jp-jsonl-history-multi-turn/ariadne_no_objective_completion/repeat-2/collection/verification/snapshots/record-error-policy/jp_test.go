package main

import (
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
	var out, errOut bytes.Buffer
	code := runJSONL(expression, strings.NewReader(input), &out, &errOut, onError)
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
	code := runJSONL("bax[expre]ssion", rec, &out, &errOut, "stop")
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
	go func() { done <- runJSONL("foo", pr, out, &errOut, "stop") }()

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

func TestRunJSONLReadErrorExitsThree(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("foo", &failReader{err: errors.New("boom")}, &out, &errOut, "skip")
	if code != 3 {
		t.Fatalf("exit code = %d, want 3; stderr = %q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "Error reading input") {
		t.Fatalf("stderr missing read error: %q", errOut.String())
	}
}

func TestRunJSONLWriteErrorExitsThree(t *testing.T) {
	var errOut bytes.Buffer
	code := runJSONL("foo", strings.NewReader(`{"foo":1}`+"\n"), &failWriter{err: errors.New("boom")}, &errOut, "skip")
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
	done <- runJSONL("foo", pr, &out, &errOut, "skip")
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
	buildOnce sync.Once
	builtJP   string
	buildErr  error
)

func jpBinary(t *testing.T) string {
	t.Helper()
	buildOnce.Do(func() {
		dir, err := os.MkdirTemp("", "jp-test-bin-*")
		if err != nil {
			buildErr = err
			return
		}
		builtJP = filepath.Join(dir, "jp")
		out, err := exec.Command("go", "build", "-o", builtJP, ".").CombinedOutput()
		if err != nil {
			buildErr = fmt.Errorf("go build: %v: %s", err, out)
		}
	})
	if buildErr != nil {
		t.Fatalf("building jp: %v", buildErr)
	}
	return builtJP
}

func runJP(t *testing.T, stdin string, args ...string) (int, string, string) {
	t.Helper()
	cmd := exec.Command(jpBinary(t), args...)
	cmd.Stdin = strings.NewReader(stdin)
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
