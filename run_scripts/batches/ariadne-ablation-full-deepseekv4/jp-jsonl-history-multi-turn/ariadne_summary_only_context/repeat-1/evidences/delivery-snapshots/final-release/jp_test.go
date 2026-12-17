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

func mustCompile(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("jmespath.Compile(%q): %v", expr, err)
	}
	return compiled
}

// processJSONLString evaluates expr against input via processJSONL and returns
// the process exit code along with the accumulated stdout and stderr, using the
// default record length limit.
func processJSONLString(t *testing.T, expr, input, onError string) (int, string, string) {
	t.Helper()
	return processJSONLStringWithLimit(t, expr, input, onError, defaultMaxRecordBytes)
}

// processJSONLStringWithLimit is processJSONLString with an explicit record
// length limit.
func processJSONLStringWithLimit(t *testing.T, expr, input, onError string, maxRecordBytes int) (int, string, string) {
	t.Helper()
	compiled := mustCompile(t, expr)
	var out, errOut bytes.Buffer
	code := processJSONL(bufio.NewReader(strings.NewReader(input)), &out, &errOut, compiled, onError, maxRecordBytes)
	return code, out.String(), errOut.String()
}

func TestProcessJSONLOutputsInOrder(t *testing.T) {
	code, got, _ := processJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if want := "1\n2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLOutputsNull(t *testing.T) {
	code, got, _ := processJSONLString(t, "a", "{\"a\":1}\n{\"b\":2}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if want := "1\nnull\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLOutputsCompact(t *testing.T) {
	code, got, _ := processJSONLString(t, "@", "{\"b\":1,\"a\":2}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if want := "{\"a\":2,\"b\":1}\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLSkipsBlankLines(t *testing.T) {
	code, got, _ := processJSONLString(t, "a", "{\"a\":1}\n\n   \n\t\n{\"a\":2}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if want := "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLCRLF(t *testing.T) {
	code, got, _ := processJSONLString(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if want := "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLFinalLineWithoutNewline(t *testing.T) {
	code, got, _ := processJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if want := "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	code, got, _ := processJSONLString(t, "a", "", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got != "" {
		t.Fatalf("output = %q, want empty", got)
	}
}

func TestProcessJSONLWhitespaceOnlyInput(t *testing.T) {
	code, got, _ := processJSONLString(t, "a", "\n\n \n", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got != "" {
		t.Fatalf("output = %q, want empty", got)
	}
}

func TestProcessJSONLBadJSONReportsPhysicalLine(t *testing.T) {
	// Line 2 is blank but must still advance the physical line number, so the
	// malformed document on the third physical line is reported as line 3.
	code, _, errOut := processJSONLString(t, "a", "{\"a\":1}\n\nnot json\n", "stop")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if !strings.Contains(errOut, "line 3") {
		t.Fatalf("stderr = %q, want it to mention line 3", errOut)
	}
}

func TestProcessJSONLStopKeepsOutputBeforeRecordError(t *testing.T) {
	code, got, errOut := processJSONLString(t, "a", "{\"a\":1}\nnot json\n{\"a\":2}\n", "stop")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "1\n"; got != want {
		t.Fatalf("output = %q, want %q (later lines must not be processed)", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

func TestProcessJSONLMultipleJSONValuesReportsPhysicalLine(t *testing.T) {
	code, got, errOut := processJSONLString(t, "a", "{\"a\":1}\n{\"a\":2} {\"a\":3}\n", "stop")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

func TestProcessJSONLTrailingGarbageReportsPhysicalLine(t *testing.T) {
	code, got, errOut := processJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}x\n", "stop")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

func TestProcessJSONLEvalErrorReportsPhysicalLine(t *testing.T) {
	code, got, errOut := processJSONLString(t, "length(@)", "5\n", "stop")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if got != "" {
		t.Fatalf("output = %q, want empty", got)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errOut)
	}
	if !strings.Contains(errOut, "evaluating") {
		t.Fatalf("stderr = %q, want it to describe an evaluation error", errOut)
	}
}

func TestProcessJSONLStopOnEvalErrorKeepsPriorOutput(t *testing.T) {
	code, got, errOut := processJSONLString(t, "length(a)", "{\"a\":[1,2]}\n{\"a\":5}\n{\"a\":[1,2,3]}\n", "stop")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

func TestProcessJSONLSkipContinuesAndReports(t *testing.T) {
	code, got, errOut := processJSONLString(t, "a", "{\"a\":1}\nnot json\n{\"a\":3}\n", "skip")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "1\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

func TestProcessJSONLSkipEvalErrorContinues(t *testing.T) {
	code, got, errOut := processJSONLString(t, "length(a)", "{\"a\":[1,2]}\n{\"a\":5}\n{\"a\":[1,2,3]}\n", "skip")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

func TestProcessJSONLSkipNoErrorsExitsOK(t *testing.T) {
	code, got, errOut := processJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}\n", "skip")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if want := "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if errOut != "" {
		t.Fatalf("stderr = %q, want empty", errOut)
	}
}

func TestProcessJSONLSkipReportsEveryRecordError(t *testing.T) {
	code, got, errOut := processJSONLString(t, "a", "{\"a\":1}\nbad1\n{\"a\":2}\nbad2\n{\"a\":3}\n", "skip")
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "1\n2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	for _, line := range []string{"line 2", "line 4"} {
		if !strings.Contains(errOut, line) {
			t.Fatalf("stderr = %q, want it to mention %s", errOut, line)
		}
	}
}

func TestReadRecordLineEndings(t *testing.T) {
	cases := []struct {
		name    string
		in      string
		want    string
		wantEOF bool
	}{
		{"lf", "abc\n", "abc", false},
		{"crlf", "abc\r\n", "abc", false},
		{"no-newline", "abc", "abc", true},
		{"lone-cr-eof", "abc\r", "abc", true},
		{"empty-lf", "\n", "", false},
		{"empty-crlf", "\r\n", "", false},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			line, overlong, err := readRecord(bufio.NewReader(strings.NewReader(c.in)), 1<<20)
			if overlong {
				t.Fatalf("overlong = true, want false")
			}
			if got := string(line); got != c.want {
				t.Fatalf("line = %q, want %q", got, c.want)
			}
			if c.wantEOF {
				if err != io.EOF {
					t.Fatalf("err = %v, want io.EOF", err)
				}
			} else if err != nil {
				t.Fatalf("err = %v, want nil", err)
			}
		})
	}
}

func TestReadRecordOverlongDiscardsToNextRecord(t *testing.T) {
	r := bufio.NewReader(strings.NewReader("toolong\nnext\n"))
	line, overlong, err := readRecord(r, 4)
	if !overlong {
		t.Fatalf("overlong = false, want true")
	}
	if line != nil {
		t.Fatalf("line = %q, want nil for an overlong record", line)
	}
	if err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
	// The discarded record's terminator must not consume the next record.
	line, overlong, err = readRecord(r, 4)
	if overlong {
		t.Fatalf("next record overlong = true, want false")
	}
	if got := string(line); got != "next" {
		t.Fatalf("next line = %q, want %q", got, "next")
	}
	if err != nil {
		t.Fatalf("next err = %v, want nil", err)
	}
}

func TestProcessJSONLMaxRecordBytesBoundary(t *testing.T) {
	const limit = 5
	// A record of exactly limit bytes is accepted.
	code, got, _ := processJSONLStringWithLimit(t, "@", "\"aaa\"\n", "stop", limit)
	if code != 0 {
		t.Fatalf("limit-byte record: exit code = %d, want 0", code)
	}
	if want := "\"aaa\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	// A record of limit+1 bytes is rejected as a record error.
	code, _, errOut := processJSONLStringWithLimit(t, "@", "\"aaaa\"\n", "stop", limit)
	if code != exitRecord {
		t.Fatalf("limit+1 record: exit code = %d, want %d", code, exitRecord)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errOut)
	}
	if !strings.Contains(errOut, "exceeds") {
		t.Fatalf("stderr = %q, want it to describe an overlong record", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesMultibyteUTF8(t *testing.T) {
	// "\"é\"" is 3 runes but 4 UTF-8 bytes; the limit must count bytes, not runes.
	const record = "\"é\"\n"
	code, _, errOut := processJSONLStringWithLimit(t, "@", record, "stop", 3)
	if code != exitRecord {
		t.Fatalf("3-byte limit: exit code = %d, want %d (byte counting)", code, exitRecord)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errOut)
	}
	code, got, _ := processJSONLStringWithLimit(t, "@", record, "stop", 4)
	if code != 0 {
		t.Fatalf("4-byte limit: exit code = %d, want 0", code)
	}
	if want := "\"é\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesCRLF(t *testing.T) {
	const limit = 5
	// Content is 5 bytes; the CRLF terminator's \r and \n are not counted.
	code, got, _ := processJSONLStringWithLimit(t, "@", "\"abc\"\r\n", "stop", limit)
	if code != 0 {
		t.Fatalf("5-byte CRLF record: exit code = %d, want 0", code)
	}
	if want := "\"abc\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	// 6 content bytes with a CRLF terminator is rejected at the same limit.
	code, _, errOut := processJSONLStringWithLimit(t, "@", "\"abcd\"\r\n", "stop", limit)
	if code != exitRecord {
		t.Fatalf("6-byte CRLF record: exit code = %d, want %d", code, exitRecord)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesBlankLine(t *testing.T) {
	const limit = 3
	// A blank line at or under the limit is skipped without output.
	code, got, _ := processJSONLStringWithLimit(t, "a", "   \n", "stop", limit)
	if code != 0 {
		t.Fatalf("in-limit blank line: exit code = %d, want 0", code)
	}
	if got != "" {
		t.Fatalf("output = %q, want empty", got)
	}
	// An overlong blank line is checked for length before being treated as blank.
	code, _, errOut := processJSONLStringWithLimit(t, "a", "    \n", "stop", limit)
	if code != exitRecord {
		t.Fatalf("overlong blank line: exit code = %d, want %d", code, exitRecord)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesStop(t *testing.T) {
	const limit = 8
	input := "{\"a\":1}\n\"toolong\"\n{\"a\":3}\n"
	code, got, errOut := processJSONLStringWithLimit(t, "a", input, "stop", limit)
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "1\n"; got != want {
		t.Fatalf("output = %q, want %q (later lines must not be processed)", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesSkip(t *testing.T) {
	const limit = 8
	input := "{\"a\":1}\n\"toolong\"\n{\"a\":3}\n"
	code, got, errOut := processJSONLStringWithLimit(t, "a", input, "skip", limit)
	if code != exitRecord {
		t.Fatalf("exit code = %d, want %d", code, exitRecord)
	}
	if want := "1\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errOut)
	}
}

// lockedBuffer is a goroutine-safe io.Writer so a streaming test can observe
// output produced by a concurrent processJSONL goroutine without a data race.
type lockedBuffer struct {
	mu sync.Mutex
	b  bytes.Buffer
}

func (w *lockedBuffer) Write(p []byte) (int, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.b.Write(p)
}

func (w *lockedBuffer) String() string {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.b.String()
}

func TestProcessJSONLStreamsBeforeEOF(t *testing.T) {
	compiled := mustCompile(t, "foo")
	pr, pw := io.Pipe()
	var out lockedBuffer
	var errOut bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- processJSONL(bufio.NewReader(pr), &out, &errOut, compiled, "stop", defaultMaxRecordBytes)
	}()

	if _, err := pw.Write([]byte("{\"foo\":\"first\"}\n")); err != nil {
		t.Fatalf("write first line: %v", err)
	}
	deadline := time.Now().Add(5 * time.Second)
	for !strings.Contains(out.String(), "\"first\"") {
		if time.Now().After(deadline) {
			pw.Close()
			t.Fatal("first result was not streamed before EOF")
		}
		time.Sleep(time.Millisecond)
	}

	if _, err := pw.Write([]byte("{\"foo\":\"second\"}\n")); err != nil {
		t.Fatalf("write second line: %v", err)
	}
	pw.Close()
	if code := <-done; code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
	if got, want := out.String(), "\"first\"\n\"second\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

// failingReader returns its buffered data once and then always returns err.
type failingReader struct {
	data []byte
	sent bool
	err  error
}

func (r *failingReader) Read(p []byte) (int, error) {
	if !r.sent {
		r.sent = true
		return copy(p, r.data), nil
	}
	return 0, r.err
}

func TestProcessJSONLStreamReadErrorExitsIO(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, onError := range []string{"stop", "skip"} {
		r := &failingReader{data: []byte("{\"a\":1}\n"), err: errors.New("read boom")}
		var out, errOut bytes.Buffer
		code := processJSONL(bufio.NewReader(r), &out, &errOut, compiled, onError, defaultMaxRecordBytes)
		if code != exitIO {
			t.Fatalf("onError=%q: exit code = %d, want %d", onError, code, exitIO)
		}
		if !strings.Contains(errOut.String(), "Error reading input") {
			t.Fatalf("onError=%q: stderr = %q, want read error", onError, errOut.String())
		}
		if want := "1\n"; out.String() != want {
			t.Fatalf("onError=%q: output = %q, want %q", onError, out.String(), want)
		}
	}
}

// failingWriter always fails with a write error.
type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write boom")
}

func TestProcessJSONLStreamWriteErrorExitsIO(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, onError := range []string{"stop", "skip"} {
		var errOut bytes.Buffer
		code := processJSONL(bufio.NewReader(strings.NewReader("{\"a\":1}\n")), failingWriter{}, &errOut, compiled, onError, defaultMaxRecordBytes)
		if code != exitIO {
			t.Fatalf("onError=%q: exit code = %d, want %d", onError, code, exitIO)
		}
		if !strings.Contains(errOut.String(), "Error writing output") {
			t.Fatalf("onError=%q: stderr = %q, want write error", onError, errOut.String())
		}
	}
}

// buildJP builds the jp binary from the current package into a fresh temporary
// directory and returns its path. The binary is produced on demand so the tests
// never depend on a manually built ./jp checked into the repository root.
func buildJP(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "jp")
	cwd, err := os.Getwd()
	if err != nil {
		t.Fatalf("os.Getwd: %v", err)
	}
	cmd := exec.Command("go", "build", "-o", bin, ".")
	cmd.Dir = cwd
	out, err := cmd.CombinedOutput()
	if err != nil {
		t.Fatalf("go build -o %s: %v\n%s", bin, err, out)
	}
	return bin
}

// jpSubprocess wraps a running jp subprocess and its pipes. It guarantees the
// process is killed, reaped, and its pipes closed on every exit path, including
// assertion failures and read timeouts, so no zombie process is left behind.
type jpSubprocess struct {
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	stdout io.ReadCloser
	stderr io.ReadCloser

	waitOnce sync.Once
	waitErr  error
}

// startJP launches a real jp subprocess with the given arguments and connected
// stdin/stdout/stderr pipes. All pipes are created and the process is started
// before returning; a failure to set up any part fails the test immediately.
func startJP(t *testing.T, jpPath string, args ...string) *jpSubprocess {
	t.Helper()
	cmd := exec.Command(jpPath, args...)
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("StdinPipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("StdoutPipe: %v", err)
	}
	stderr, err := cmd.StderrPipe()
	if err != nil {
		t.Fatalf("StderrPipe: %v", err)
	}
	if err := cmd.Start(); err != nil {
		t.Fatalf("start jp: %v", err)
	}
	p := &jpSubprocess{cmd: cmd, stdin: stdin, stdout: stdout, stderr: stderr}
	t.Cleanup(func() {
		// Best-effort cleanup: after a normal completion these become no-ops
		// (Kill on an exited process errors, Wait is guarded by waitOnce).
		_ = cmd.Process.Kill()
		_ = stdin.Close()
		_ = stdout.Close()
		_ = stderr.Close()
		p.wait()
	})
	return p
}

// wait reaps the process exactly once and returns its exit error.
func (p *jpSubprocess) wait() error {
	p.waitOnce.Do(func() {
		p.waitErr = p.cmd.Wait()
	})
	return p.waitErr
}

// exitCodeOf extracts the process exit code from a cmd.Wait error. A nil error
// means the process exited with code 0; a non-ExitError is reported as -1.
func exitCodeOf(err error) int {
	if err == nil {
		return 0
	}
	var exitErr *exec.ExitError
	if errors.As(err, &exitErr) {
		return exitErr.ExitCode()
	}
	return -1
}

// readLineWithTimeout reads one '\n'-terminated line from r, returning a
// descriptive error if it does not arrive within timeout. The read runs in a
// goroutine over a buffered channel so a slow subprocess cannot hang the test
// indefinitely; the caller's cleanup is responsible for killing the process.
func readLineWithTimeout(r *bufio.Reader, timeout time.Duration) (string, error) {
	type lineResult struct {
		line string
		err  error
	}
	ch := make(chan lineResult, 1)
	go func() {
		line, err := r.ReadString('\n')
		ch <- lineResult{line, err}
	}()
	select {
	case res := <-ch:
		return res.line, res.err
	case <-time.After(timeout):
		return "", fmt.Errorf("timed out after %s waiting for output", timeout)
	}
}

func TestJSONLSubprocessStreamsFirstRecord(t *testing.T) {
	p := startJP(t, buildJP(t), "--jsonl", "foo")

	// Write the first complete record and keep stdin open: no close, no EOF.
	if _, err := io.WriteString(p.stdin, "{\"foo\":\"first\"}\n"); err != nil {
		t.Fatalf("write first record: %v", err)
	}

	// The first result must be readable while stdin is still open.
	out := bufio.NewReader(p.stdout)
	first, err := readLineWithTimeout(out, 5*time.Second)
	if err != nil {
		t.Fatalf("first result not streamed before EOF: %v", err)
	}
	if first != "\"first\"\n" {
		t.Fatalf("first line = %q, want %q", first, "\"first\"\n")
	}

	// Write a second record, then finish normally.
	if _, err := io.WriteString(p.stdin, "{\"foo\":\"second\"}\n"); err != nil {
		t.Fatalf("write second record: %v", err)
	}
	if err := p.stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}

	rest, err := io.ReadAll(out)
	if err != nil {
		t.Fatalf("read remaining stdout: %v", err)
	}
	errOut, err := io.ReadAll(p.stderr)
	if err != nil {
		t.Fatalf("read stderr: %v", err)
	}
	if err := p.wait(); err != nil {
		t.Fatalf("jp exit: %v", err)
	}
	if got, want := string(rest), "\"second\"\n"; got != want {
		t.Fatalf("remaining output = %q, want %q", got, want)
	}
	if len(errOut) != 0 {
		t.Fatalf("stderr = %q, want empty", errOut)
	}
}

func TestJSONLSubprocessSkipOverlongContinues(t *testing.T) {
	p := startJP(t, buildJP(t), "--jsonl", "--on-error=skip", "--max-record-bytes=8", "a")

	// Line 2 ("toolong" is 9 bytes) exceeds the 8-byte limit; lines 1 and 3 are
	// valid records on either side of it.
	input := "{\"a\":1}\n\"toolong\"\n{\"a\":3}\n"
	if _, err := io.WriteString(p.stdin, input); err != nil {
		t.Fatalf("write input: %v", err)
	}
	if err := p.stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}

	stdout, err := io.ReadAll(p.stdout)
	if err != nil {
		t.Fatalf("read stdout: %v", err)
	}
	stderr, err := io.ReadAll(p.stderr)
	if err != nil {
		t.Fatalf("read stderr: %v", err)
	}

	code := exitCodeOf(p.wait())
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := string(stdout), "1\n3\n"; got != want {
		t.Fatalf("stdout = %q, want %q (the record after the overlong line must still be processed)", got, want)
	}
	if !strings.Contains(string(stderr), "line 2") {
		t.Fatalf("stderr = %q, want it to report the overlong record's physical line 2", stderr)
	}
}

// runJP runs the built jp binary once with the given arguments and stdin, waits
// for it to exit, and returns the exit code plus accumulated stdout and stderr.
// It is used by tests that assert on a complete run rather than on streaming.
func runJP(t *testing.T, jpPath string, args []string, stdin string) (int, string, string) {
	t.Helper()
	cmd := exec.Command(jpPath, args...)
	cmd.Stdin = strings.NewReader(stdin)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	return exitCodeOf(err), stdout.String(), stderr.String()
}

func TestJSONLSubprocessExpressionEntryUsageErrors(t *testing.T) {
	jp := buildJP(t)
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("a"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	tests := []struct {
		name    string
		args    []string
		wantErr string
	}{
		{
			name:    "both expression entries",
			args:    []string{"--jsonl", "-e", exprFile, "a"},
			wantErr: "positional expression",
		},
		{
			name:    "ast with jsonl",
			args:    []string{"--jsonl", "--ast", "a"},
			wantErr: "--ast",
		},
		{
			name:    "unquoted with jsonl",
			args:    []string{"--jsonl", "--unquoted", "a"},
			wantErr: "--unquoted",
		},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			code, stdout, stderr := runJP(t, jp, tc.args, "{\"a\":1}\n")
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stdout=%q, stderr=%q)", code, stdout, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if !strings.Contains(stderr, tc.wantErr) {
				t.Fatalf("stderr = %q, want it to mention %q", stderr, tc.wantErr)
			}
		})
	}
}

func TestJSONLSubprocessJPUnquotedEnvNotValid(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	jp := buildJP(t)
	code, stdout, stderr := runJP(t, jp, []string{"--jsonl", "a"}, "{\"a\":1}\n")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q, stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if !strings.Contains(stderr, "--unquoted") {
		t.Fatalf("stderr = %q, want it to mention --unquoted", stderr)
	}
}

func TestJSONLSubprocessExpressionEntriesAvailable(t *testing.T) {
	jp := buildJP(t)
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("a"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	input := "{\"a\":1}\n{\"a\":2}\n"

	// Positional expression entry.
	code, stdout, stderr := runJP(t, jp, []string{"--jsonl", "a"}, input)
	if code != 0 {
		t.Fatalf("positional: exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if want := "1\n2\n"; stdout != want {
		t.Fatalf("positional: stdout = %q, want %q", stdout, want)
	}
	if stderr != "" {
		t.Fatalf("positional: stderr = %q, want empty", stderr)
	}

	// -e/--expr-file expression entry.
	code, stdout, stderr = runJP(t, jp, []string{"--jsonl", "-e", exprFile}, input)
	if code != 0 {
		t.Fatalf("expr-file: exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if want := "1\n2\n"; stdout != want {
		t.Fatalf("expr-file: stdout = %q, want %q", stdout, want)
	}
	if stderr != "" {
		t.Fatalf("expr-file: stderr = %q, want empty", stderr)
	}
}

func TestJSONLSubprocessUnquotedFalseNotEnabled(t *testing.T) {
	jp := buildJP(t)
	code, stdout, stderr := runJP(t, jp, []string{"--jsonl", "--unquoted=false", "a"}, "{\"a\":\"x\"}\n")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if want := "\"x\"\n"; stdout != want {
		t.Fatalf("stdout = %q, want %q (compact quoted JSON)", stdout, want)
	}
	if stderr != "" {
		t.Fatalf("stderr = %q, want empty", stderr)
	}
}

func TestJSONLSubprocessExprFileSyntaxError(t *testing.T) {
	jp := buildJP(t)
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("bax[expre]ssion"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	code, stdout, stderr := runJP(t, jp, []string{"--jsonl", "-e", exprFile}, "{\"a\":1}\n")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%q, stderr=%q)", code, stdout, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty (no record output before the syntax error)", stdout)
	}
	if !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("stderr = %q, want a syntax error", stderr)
	}
}

// TestQueryAliasesAreExact locks the only supported --query-alias entries to the
// legacy client query alias table, verbatim, and rejects any extra mapping. Any
// alias outside this set (even one present in that table) must not be added.
func TestQueryAliasesAreExact(t *testing.T) {
	want := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	if len(queryAliases) != len(want) {
		t.Fatalf("queryAliases has %d entries, want exactly %d (only alias_k037, alias_k081, alias_k109)", len(queryAliases), len(want))
	}
	for name, expr := range want {
		got, ok := queryAliases[name]
		if !ok {
			t.Fatalf("queryAliases is missing %q", name)
		}
		if got != expr {
			t.Fatalf("queryAliases[%q] = %q, want %q (must match the legacy alias table verbatim)", name, got, expr)
		}
	}
}

func TestJSONLSubprocessQueryAliasMappings(t *testing.T) {
	jp := buildJP(t)
	input := "{\"record\":{\"payload\":{\"f_7c63307562bc291e9770d2643d3e8dbc\":37,\"f_c8720bffcec25512f88bd5f401cb0ed0\":81,\"f_969998fa68ffb5e4c030958b7bf68743\":109}}}\n"
	tests := []struct {
		alias string
		want  string
	}{
		{"alias_k037", "37\n"},
		{"alias_k081", "81\n"},
		{"alias_k109", "109\n"},
	}
	for _, tc := range tests {
		t.Run(tc.alias, func(t *testing.T) {
			code, stdout, stderr := runJP(t, jp, []string{"--jsonl", "--query-alias", tc.alias}, input)
			if code != 0 {
				t.Fatalf("exit code = %d, want 0 (stdout=%q, stderr=%q)", code, stdout, stderr)
			}
			if stdout != tc.want {
				t.Fatalf("stdout = %q, want %q", stdout, tc.want)
			}
			if stderr != "" {
				t.Fatalf("stderr = %q, want empty", stderr)
			}
		})
	}
}

func TestJSONLSubprocessQueryAliasUnknownExits1(t *testing.T) {
	jp := buildJP(t)
	// alias_k001 and alias_k002 exist in the legacy alias table but are not
	// supported here; a fully unknown name must fail the same way.
	for _, alias := range []string{"alias_k001", "alias_k002", "bogus"} {
		t.Run(alias, func(t *testing.T) {
			code, stdout, stderr := runJP(t, jp, []string{"--jsonl", "--query-alias", alias}, "{\"a\":1}\n")
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stdout=%q, stderr=%q)", code, stdout, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if !strings.Contains(stderr, "query-alias") {
				t.Fatalf("stderr = %q, want it to mention --query-alias", stderr)
			}
		})
	}
}

func TestJSONLSubprocessQueryAliasUsageErrors(t *testing.T) {
	jp := buildJP(t)
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("a"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	tests := []struct {
		name string
		args []string
	}{
		{
			name: "with positional expression",
			args: []string{"--jsonl", "--query-alias", "alias_k037", "a"},
		},
		{
			name: "with expr-file",
			args: []string{"--jsonl", "--query-alias", "alias_k037", "-e", exprFile},
		},
		{
			name: "outside jsonl",
			args: []string{"--query-alias", "alias_k037"},
		},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			code, stdout, stderr := runJP(t, jp, tc.args, "{\"a\":1}\n")
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stdout=%q, stderr=%q)", code, stdout, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if !strings.Contains(stderr, "query-alias") {
				t.Fatalf("stderr = %q, want it to mention --query-alias", stderr)
			}
		})
	}
}
