package main

import (
	"bufio"
	"bytes"
	"context"
	"errors"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

type line struct {
	no   int
	text string
}

// largeMaxBytes is an effectively unbounded limit used by tests that only
// exercise line-splitting behavior, not the record-length limit.
const largeMaxBytes = 1 << 20

func readAllLines(t *testing.T, r *jsonlLineReader) []line {
	t.Helper()
	var out []line
	for {
		l, err := r.Next()
		if err == io.EOF {
			return out
		}
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if l.tooLong {
			t.Fatalf("unexpected too-long line %d", l.lineNo)
		}
		out = append(out, line{no: l.lineNo, text: string(l.data)})
	}
}

func assertLines(t *testing.T, got, want []line) {
	t.Helper()
	if len(got) != len(want) {
		t.Fatalf("got %d lines %#v, want %d lines %#v", len(got), got, len(want), want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Errorf("line %d: got %#v, want %#v", i, got[i], want[i])
		}
	}
}

func TestJSONLLineReaderLF(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\nb\nc\n"), largeMaxBytes)
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, "b"}, {3, "c"},
	})
}

func TestJSONLLineReaderCRLF(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\r\nb\r\nc\r\n"), largeMaxBytes)
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, "b"}, {3, "c"},
	})
}

func TestJSONLLineReaderNoTrailingNewline(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\nb\nc"), largeMaxBytes)
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, "b"}, {3, "c"},
	})
}

func TestJSONLLineReaderEmptyInput(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader(""), largeMaxBytes)
	assertLines(t, readAllLines(t, r), nil)
}

func TestJSONLLineReaderBlankLinesCountTowardLineNumbers(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\n\n \nb\n"), largeMaxBytes)
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, ""}, {3, " "}, {4, "b"},
	})
}

func TestJSONLLineReaderCRLFBlankLine(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\r\n\r\nb\r\n"), largeMaxBytes)
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, ""}, {3, "b"},
	})
}

func TestJSONLLineReaderOverLongShortLine(t *testing.T) {
	// A line that exceeds maxBytes but still fits in a single buffer read has
	// its terminator consumed, so no remainder needs to be discarded.
	r := newJSONLLineReader(strings.NewReader("12345\nabc\n"), 4)
	l, err := r.Next()
	if err != nil {
		t.Fatalf("Next error: %v", err)
	}
	if !l.tooLong {
		t.Fatalf("expected too-long line, got %#v", l)
	}
	if l.lineNo != 1 {
		t.Errorf("lineNo = %d, want 1", l.lineNo)
	}
	if l.hasRemainder {
		t.Errorf("short over-long line should not have a remainder")
	}
	l, err = r.Next()
	if err != nil {
		t.Fatalf("Next error after over-long line: %v", err)
	}
	if l.tooLong || l.lineNo != 2 || string(l.data) != "abc" {
		t.Fatalf("got %#v, want line 2 \"abc\"", l)
	}
}

func TestJSONLLineReaderOverLongHasRemainder(t *testing.T) {
	// A line larger than the read buffer is reported as too long while its
	// terminator is still unread; the caller must discard the remainder.
	big := strings.Repeat("a", 10000)
	r := newJSONLLineReader(strings.NewReader(big+"\nabc\n"), 4)
	l, err := r.Next()
	if err != nil {
		t.Fatalf("Next error: %v", err)
	}
	if !l.tooLong {
		t.Fatalf("expected too-long line, got %#v", l)
	}
	if l.lineNo != 1 {
		t.Errorf("lineNo = %d, want 1", l.lineNo)
	}
	if !l.hasRemainder {
		t.Errorf("buffer-sized over-long line should have a remainder")
	}
	if err := r.discardToEndOfLine(); err != nil {
		t.Fatalf("discardToEndOfLine error: %v", err)
	}
	l, err = r.Next()
	if err != nil {
		t.Fatalf("Next error after discard: %v", err)
	}
	if l.tooLong || l.lineNo != 2 || string(l.data) != "abc" {
		t.Fatalf("got %#v, want line 2 \"abc\"", l)
	}
}

func TestParseMaxRecordBytes(t *testing.T) {
	valid := map[string]int{
		"1":        1,
		"1048576":  1048576,
		"67108864": 67108864,
	}
	for s, want := range valid {
		got, err := parseMaxRecordBytes(s)
		if err != nil {
			t.Errorf("parseMaxRecordBytes(%q) error: %v", s, err)
			continue
		}
		if got != want {
			t.Errorf("parseMaxRecordBytes(%q) = %d, want %d", s, got, want)
		}
	}
	invalid := []string{"0", "-1", "67108865", "abc", "", "1.5"}
	for _, s := range invalid {
		if _, err := parseMaxRecordBytes(s); err == nil {
			t.Errorf("parseMaxRecordBytes(%q) expected an error", s)
		}
	}
}

// runProcess drives processJSONL over the given input and expression using the
// requested on-error policy, returning the exit code, stdout and stderr.
func runProcess(t *testing.T, input, expression, onError string) (int, string, string) {
	t.Helper()
	return runProcessMax(t, input, expression, onError, largeMaxBytes)
}

// runProcessMax is runProcess with an explicit --max-record-bytes value.
func runProcessMax(t *testing.T, input, expression, onError string, maxBytes int) (int, string, string) {
	t.Helper()
	compiled := jmespath.MustCompile(expression)
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader(input), &out, &errOut, compiled, onError, maxBytes)
	return code, out.String(), errOut.String()
}

func TestProcessJSONLBasic(t *testing.T) {
	code, out, errOut := runProcess(t, "{\"foo\":1}\n{\"foo\":2}\n", "foo", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if got, want := out, "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLNull(t *testing.T) {
	code, out, errOut := runProcess(t, "null\n", "@", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if got, want := out, "null\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLNullField(t *testing.T) {
	code, out, errOut := runProcess(t, "{\"foo\":null}\n", "foo", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if got, want := out, "null\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	code, out, errOut := runProcess(t, "{\"foo\":1}\n\n  \n{\"foo\":2}\n", "foo", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if got, want := out, "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	code, out, errOut := runProcess(t, "", "foo", "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "" {
		t.Errorf("expected no output, got %q", out)
	}
}

func TestProcessJSONLBadJSONStop(t *testing.T) {
	code, out, errOut := runProcess(t, "{\"foo\":1}\nnot json\n{\"foo\":2}\n", "foo", "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not contain 'line 2'", errOut)
	}
	// The first record must have been written; the bad record and anything
	// after it must not be.
	if got, want := out, "1\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLBadJSONSkip(t *testing.T) {
	code, out, errOut := runProcess(t, "{\"foo\":1}\nnot json\n{\"foo\":2}\n", "foo", "skip")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not contain 'line 2'", errOut)
	}
	// The bad record is skipped; both valid records are still emitted.
	if got, want := out, "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLSkipNoErrorExitsZero(t *testing.T) {
	code, out, errOut := runProcess(t, "{\"foo\":1}\n{\"foo\":2}\n", "foo", "skip")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0, stderr = %q", code, errOut)
	}
	if got, want := out, "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLMultipleJSONValues(t *testing.T) {
	code, _, errOut := runProcess(t, "1 2\n", "@", "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not contain 'line 1'", errOut)
	}
}

func TestProcessJSONLTrailingGarbage(t *testing.T) {
	code, _, errOut := runProcess(t, "1 xyz\n", "@", "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not contain 'line 1'", errOut)
	}
}

func TestProcessJSONLEvalError(t *testing.T) {
	// length(@) succeeds on the object but fails on the scalar record.
	code, out, errOut := runProcess(t, "{\"foo\":1}\n42\n", "length(@)", "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not contain 'line 2'", errOut)
	}
	if got, want := out, "1\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesCountTowardErrorLineNumber(t *testing.T) {
	code, _, errOut := runProcess(t, "\n\nnot json\n", "@", "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 3") {
		t.Errorf("stderr %q does not contain 'line 3'", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesBoundary(t *testing.T) {
	// A record whose content is exactly maxBytes is allowed.
	code, out, errOut := runProcessMax(t, "1234\n", "@", "stop", 4)
	if code != 0 {
		t.Fatalf("4-byte record: exit code = %d, stderr = %q", code, errOut)
	}
	if got, want := out, "1234\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
	// A record whose content is maxBytes+1 is a record error.
	code, _, errOut = runProcessMax(t, "12345\n", "@", "stop", 4)
	if code != 2 {
		t.Fatalf("5-byte record: exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not contain 'line 1'", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesCRLF(t *testing.T) {
	// The CRLF terminator is not counted toward the record length.
	code, out, errOut := runProcessMax(t, "1234\r\n", "@", "stop", 4)
	if code != 0 {
		t.Fatalf("CRLF 4-byte record: exit code = %d, stderr = %q", code, errOut)
	}
	if got, want := out, "1234\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
	code, _, errOut = runProcessMax(t, "12345\r\n", "@", "stop", 4)
	if code != 2 {
		t.Fatalf("CRLF 5-byte record: exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not contain 'line 1'", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesBlankLine(t *testing.T) {
	// An over-long blank line is checked before being skipped and reported
	// with its physical line number.
	code, out, errOut := runProcessMax(t, "1234\n     \n1234\n", "@", "stop", 4)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not contain 'line 2'", errOut)
	}
	if got, want := out, "1234\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesStop(t *testing.T) {
	code, out, errOut := runProcessMax(t, "1\n12345\n2\n", "@", "stop", 4)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not contain 'line 2'", errOut)
	}
	if got, want := out, "1\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesSkipRecovery(t *testing.T) {
	code, out, errOut := runProcessMax(t, "1\n12345\n2\n", "@", "skip", 4)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not contain 'line 2'", errOut)
	}
	if got, want := out, "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesSkipLargeDiscard(t *testing.T) {
	// A record larger than the read buffer is discarded in bounded chunks and
	// processing resumes with the next record.
	big := strings.Repeat("a", 100000)
	code, out, errOut := runProcessMax(t, big+"\n1\n", "@", "skip", 8)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, stderr = %q", code, errOut)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not contain 'line 1'", errOut)
	}
	if got, want := out, "1\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

// channelWriter sends each Write payload over a channel so tests can observe
// output as it is produced without sharing a buffer across goroutines.
type channelWriter struct {
	ch chan []byte
}

func (w channelWriter) Write(p []byte) (int, error) {
	b := make([]byte, len(p))
	copy(b, p)
	w.ch <- b
	return len(p), nil
}

func TestProcessJSONLStreamsBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	compiled := jmespath.MustCompile("foo")
	results := make(chan []byte, 2)
	done := make(chan int, 1)
	go func() {
		done <- processJSONL(pr, channelWriter{ch: results}, io.Discard, compiled, "stop", largeMaxBytes)
	}()

	// Write the first record but keep the pipe open.
	if _, err := pw.Write([]byte("{\"foo\":1}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}

	// The first complete record must be observable before EOF.
	select {
	case b := <-results:
		if got, want := string(b), "1\n"; got != want {
			t.Errorf("first result = %q, want %q", got, want)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("timed out waiting for the first result before EOF")
	}

	// Now send the second record and close the pipe.
	if _, err := pw.Write([]byte("{\"foo\":2}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	pw.Close()

	select {
	case b := <-results:
		if got, want := string(b), "2\n"; got != want {
			t.Errorf("second result = %q, want %q", got, want)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("timed out waiting for the second result")
	}

	if code := <-done; code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
}

// failIfRead reports whether r has been read from, for verifying that invalid
// expressions fail before any input is consumed.
type failIfRead struct {
	read bool
}

func (r *failIfRead) Read(p []byte) (int, error) {
	r.read = true
	return 0, io.EOF
}

func TestJSONLInvalidExpressionFailsBeforeReadingInput(t *testing.T) {
	in := &failIfRead{}
	var out, errOut bytes.Buffer
	code := runJSONLStreams("foo[", "stop", largeMaxBytes, in, &out, &errOut)
	if code == 0 {
		t.Errorf("expected non-zero exit code for invalid expression")
	}
	if in.read {
		t.Errorf("input was read before the expression was compiled")
	}
	if errOut.Len() == 0 {
		t.Errorf("expected a diagnostic on stderr")
	}
}

func TestJSONLStreamsCompileOnceAndEvaluate(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONLStreams("foo", "stop", largeMaxBytes, strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestJSONLStreamsInvalidOnError(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONLStreams("foo", "bogus", largeMaxBytes, strings.NewReader("{\"foo\":1}\n"), &out, &errOut)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if !strings.Contains(errOut.String(), "on-error") {
		t.Errorf("stderr %q does not mention on-error", errOut.String())
	}
}

func TestJSONLStreamsInvalidMaxRecordBytes(t *testing.T) {
	for _, maxBytes := range []int{0, -1, maxRecordBytesLimit + 1} {
		in := &failIfRead{}
		var out, errOut bytes.Buffer
		code := runJSONLStreams("foo", "stop", maxBytes, in, &out, &errOut)
		if code != 1 {
			t.Fatalf("maxBytes=%d: exit code = %d, want 1", maxBytes, code)
		}
		if in.read {
			t.Errorf("maxBytes=%d: input was read before the limit was validated", maxBytes)
		}
		if !strings.Contains(errOut.String(), "max-record-bytes") {
			t.Errorf("maxBytes=%d: stderr %q does not mention max-record-bytes", maxBytes, errOut.String())
		}
	}
}

// errorReader always fails, simulating a stream read error.
type errorReader struct{}

func (errorReader) Read(p []byte) (int, error) {
	return 0, errors.New("boom")
}

func TestProcessJSONLStreamReadError(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var out, errOut bytes.Buffer
	code := processJSONL(errorReader{}, &out, &errOut, compiled, "skip", largeMaxBytes)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3, stderr = %q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "Error reading input") {
		t.Errorf("stderr %q does not report a read error", errOut.String())
	}
}

// failingWriter always fails, simulating a stream write error.
type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write boom")
}

func TestProcessJSONLStreamWriteError(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var errOut bytes.Buffer
	code := processJSONL(strings.NewReader("1\n"), failingWriter{}, &errOut, compiled, "skip", largeMaxBytes)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3, stderr = %q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "Error writing output") {
		t.Errorf("stderr %q does not report a write error", errOut.String())
	}
}

// buildJPBinary compiles the jp binary into a fresh temporary directory and
// returns its path. The directory and binary are removed automatically by the
// testing package when the test finishes.
func buildJPBinary(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("go build -o %s . failed: %v\n%s", bin, err, out)
	}
	return bin
}

// subprocessTimeout bounds how long a child process is allowed to run before it
// is killed, so a regression cannot hang the test suite.
const subprocessTimeout = 30 * time.Second

// runJPSubprocess runs the compiled jp binary with the given arguments, feeding
// input on stdin, and returns the exit code, stdout and stderr. A context
// timeout guarantees the child is killed (and its pipes closed) if it misbehaves.
func runJPSubprocess(t *testing.T, bin, input string, args ...string) (int, string, string) {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), subprocessTimeout)
	defer cancel()

	cmd := exec.CommandContext(ctx, bin, args...)
	cmd.Stdin = strings.NewReader(input)
	var out, errOut bytes.Buffer
	cmd.Stdout = &out
	cmd.Stderr = &errOut

	err := cmd.Run()
	if err == nil {
		return 0, out.String(), errOut.String()
	}
	if ctx.Err() != nil {
		t.Fatalf("subprocess timed out after %s (stderr: %s)", subprocessTimeout, errOut.String())
	}
	if ee, ok := err.(*exec.ExitError); ok {
		return ee.ExitCode(), out.String(), errOut.String()
	}
	t.Fatalf("run %s %v: %v", bin, args, err)
	return 0, "", ""
}

func TestJSONLSubprocessStreamsFirstRecordBeforeEOF(t *testing.T) {
	bin := buildJPBinary(t)

	ctx, cancel := context.WithTimeout(context.Background(), subprocessTimeout)
	defer cancel()

	cmd := exec.CommandContext(ctx, bin, "--jsonl", "foo")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("StdinPipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("StdoutPipe: %v", err)
	}
	var errBuf bytes.Buffer
	cmd.Stderr = &errBuf

	if err := cmd.Start(); err != nil {
		t.Fatalf("start: %v", err)
	}

	// Always reap the child and close stdin on failure paths so no process or
	// pipe leaks. `waited` is set once the body has itself waited successfully.
	waited := false
	t.Cleanup(func() {
		if !waited {
			stdin.Close()
			cmd.Process.Kill()
			cmd.Wait()
		}
	})

	// Write the first complete record but keep stdin open: the first result must
	// be readable from stdout before EOF is ever signaled.
	if _, err := stdin.Write([]byte("{\"foo\":1}\n")); err != nil {
		t.Fatalf("write first record: %v", err)
	}

	type readResult struct {
		line string
		err  error
	}
	reader := bufio.NewReader(stdout)
	first := make(chan readResult, 1)
	go func() {
		line, err := reader.ReadString('\n')
		first <- readResult{line: line, err: err}
	}()

	select {
	case r := <-first:
		if r.err != nil {
			t.Fatalf("read first record: %v", r.err)
		}
		if got, want := strings.TrimSuffix(r.line, "\n"), "1"; got != want {
			t.Errorf("first output = %q, want %q", got, want)
		}
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for the first record while stdin is still open")
	}

	// Now write the second record and close stdin so the process can finish.
	if _, err := stdin.Write([]byte("{\"foo\":2}\n")); err != nil {
		t.Fatalf("write second record: %v", err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}

	second := make(chan readResult, 1)
	go func() {
		line, err := reader.ReadString('\n')
		second <- readResult{line: line, err: err}
	}()
	select {
	case r := <-second:
		if r.err != nil {
			t.Fatalf("read second record: %v", r.err)
		}
		if got, want := strings.TrimSuffix(r.line, "\n"), "2"; got != want {
			t.Errorf("second output = %q, want %q", got, want)
		}
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for the second record")
	}

	if err := cmd.Wait(); err != nil {
		t.Fatalf("process exited with error: %v (stderr: %s)", err, errBuf.String())
	}
	waited = true
}

func TestJSONLSubprocessSkipOverlongRecovery(t *testing.T) {
	bin := buildJPBinary(t)

	// A record well beyond the read buffer exercises bounded discard: the
	// process must drop it in fixed-size chunks and still read the next record.
	overlong := strings.Repeat("a", 100000)
	input := "1\n" + overlong + "\n2\n"

	code, out, errOut := runJPSubprocess(t, bin, input,
		"--jsonl", "--on-error=skip", "--max-record-bytes=4", "@")

	if code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr: %s)", code, errOut)
	}
	if got, want := out, "1\n2\n"; got != want {
		t.Errorf("stdout = %q, want %q", got, want)
	}
	// The over-long record is the second physical line.
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not contain 'line 2'", errOut)
	}
	if !strings.Contains(errOut, "max-record-bytes") {
		t.Errorf("stderr %q does not mention max-record-bytes", errOut)
	}
}

// writeExprFile writes an expression into a temporary file and returns its path.
func writeExprFile(t *testing.T, expr string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(path, []byte(expr), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	return path
}

func TestJSONLSubprocessExprFile(t *testing.T) {
	bin := buildJPBinary(t)
	for _, flag := range []string{"-e", "--expr-file"} {
		expr := writeExprFile(t, "foo")
		code, out, errOut := runJPSubprocess(t, bin, "{\"foo\":1}\n{\"foo\":2}\n", "--jsonl", flag, expr)
		if code != 0 {
			t.Fatalf("%s: exit code = %d, want 0 (stderr: %s)", flag, code, errOut)
		}
		if got, want := out, "1\n2\n"; got != want {
			t.Errorf("%s: stdout = %q, want %q", flag, got, want)
		}
	}
}

func TestJSONLSubprocessExprEntryConflict(t *testing.T) {
	bin := buildJPBinary(t)
	expr := writeExprFile(t, "foo")
	// Invalid JSON input: if the process read input and treated it as a record
	// it would exit 2, so exit 1 proves the conflict is caught before reading.
	code, out, errOut := runJPSubprocess(t, bin, "not json\n", "--jsonl", "-e", expr, "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout: %q stderr: %q)", code, out, errOut)
	}
	if len(errOut) == 0 {
		t.Errorf("expected a non-empty stderr diagnostic")
	}
}

func TestJSONLSubprocessExprSyntaxError(t *testing.T) {
	bin := buildJPBinary(t)
	code, _, errOut := runJPSubprocess(t, bin, "{\"foo\":1}\n", "--jsonl", "foo[")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stderr: %s)", code, errOut)
	}
	if len(errOut) == 0 {
		t.Errorf("expected a non-empty stderr diagnostic")
	}
}

func TestJSONLSubprocessAstIncompat(t *testing.T) {
	bin := buildJPBinary(t)
	code, out, errOut := runJPSubprocess(t, bin, "{\"foo\":1}\n", "--jsonl", "--ast", "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stderr: %s)", code, errOut)
	}
	if out != "" {
		t.Errorf("stdout = %q, want empty (no AST printed)", out)
	}
	if len(errOut) == 0 {
		t.Errorf("expected a non-empty stderr diagnostic")
	}
}

func TestJSONLSubprocessUnquotedIncompat(t *testing.T) {
	bin := buildJPBinary(t)
	for _, flag := range []string{"--unquoted", "--unquoted=true"} {
		code, _, errOut := runJPSubprocess(t, bin, "{\"foo\":\"bar\"}\n", "--jsonl", flag, "foo")
		if code != 1 {
			t.Fatalf("%s: exit code = %d, want 1 (stderr: %s)", flag, code, errOut)
		}
		if len(errOut) == 0 {
			t.Errorf("%s: expected a non-empty stderr diagnostic", flag)
		}
	}
}

func TestJSONLSubprocessUnquotedFalseAllowed(t *testing.T) {
	bin := buildJPBinary(t)
	code, out, errOut := runJPSubprocess(t, bin, "{\"foo\":\"bar\"}\n", "--jsonl", "--unquoted=false", "foo")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr: %s)", code, errOut)
	}
	if got, want := out, "\"bar\"\n"; got != want {
		t.Errorf("stdout = %q, want %q", got, want)
	}
}

// TestQueryAliasMap verifies the --query-alias table contains exactly the three
// supported aliases with their exact JMESPath expressions.
func TestQueryAliasMap(t *testing.T) {
	want := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	if len(queryAliases) != len(want) {
		t.Fatalf("queryAliases has %d entries, want %d", len(queryAliases), len(want))
	}
	for alias, expr := range want {
		if got := queryAliases[alias]; got != expr {
			t.Errorf("queryAliases[%q] = %q, want %q", alias, got, expr)
		}
	}
}

func TestJSONLSubprocessQueryAliasMatchesExpression(t *testing.T) {
	bin := buildJPBinary(t)
	input := `{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":"a","f_c8720bffcec25512f88bd5f401cb0ed0":"b","f_969998fa68ffb5e4c030958b7bf68743":"c"}}}` + "\n"
	aliases := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	for alias, expr := range aliases {
		code, out, errOut := runJPSubprocess(t, bin, input, "--jsonl", "--query-alias="+alias)
		if code != 0 {
			t.Fatalf("%s: exit code = %d, want 0 (stderr: %s)", alias, code, errOut)
		}
		codeDirect, outDirect, errOutDirect := runJPSubprocess(t, bin, input, "--jsonl", expr)
		if codeDirect != 0 {
			t.Fatalf("%s direct: exit code = %d, want 0 (stderr: %s)", expr, codeDirect, errOutDirect)
		}
		if out != outDirect {
			t.Errorf("%s: alias output %q != direct expression output %q", alias, out, outDirect)
		}
	}
}

func TestJSONLSubprocessQueryAliasUnknown(t *testing.T) {
	bin := buildJPBinary(t)
	for _, alias := range []string{"alias_k001", "bogus"} {
		// Invalid JSON input: if the process read input it would exit 2, so exit
		// 1 proves the unknown alias is rejected before any input is read.
		code, out, errOut := runJPSubprocess(t, bin, "not json\n", "--jsonl", "--query-alias="+alias)
		if code != 1 {
			t.Fatalf("--query-alias=%s: exit code = %d, want 1 (stdout: %q stderr: %q)", alias, code, out, errOut)
		}
		if len(errOut) == 0 {
			t.Errorf("--query-alias=%s: expected a non-empty stderr diagnostic", alias)
		}
	}
}

func TestJSONLSubprocessQueryAliasConflict(t *testing.T) {
	bin := buildJPBinary(t)
	expr := writeExprFile(t, "foo")
	// --query-alias plus a positional expression.
	code, out, errOut := runJPSubprocess(t, bin, "not json\n", "--jsonl", "--query-alias=alias_k037", "foo")
	if code != 1 {
		t.Fatalf("query-alias+positional: exit code = %d, want 1 (stdout: %q stderr: %q)", code, out, errOut)
	}
	if len(errOut) == 0 {
		t.Errorf("query-alias+positional: expected a non-empty stderr diagnostic")
	}
	// --query-alias plus -e/--expr-file.
	for _, flag := range []string{"-e", "--expr-file"} {
		code, out, errOut := runJPSubprocess(t, bin, "not json\n", "--jsonl", "--query-alias=alias_k037", flag, expr)
		if code != 1 {
			t.Fatalf("query-alias+%s: exit code = %d, want 1 (stdout: %q stderr: %q)", flag, code, out, errOut)
		}
		if len(errOut) == 0 {
			t.Errorf("query-alias+%s: expected a non-empty stderr diagnostic", flag)
		}
	}
	// All three expression entries at once.
	code, out, errOut = runJPSubprocess(t, bin, "not json\n", "--jsonl", "--query-alias=alias_k037", "foo", "-e", expr)
	if code != 1 {
		t.Fatalf("query-alias+positional+-e: exit code = %d, want 1 (stdout: %q stderr: %q)", code, out, errOut)
	}
	if len(errOut) == 0 {
		t.Errorf("query-alias+positional+-e: expected a non-empty stderr diagnostic")
	}
}

func TestLegacyQueryAliasRejected(t *testing.T) {
	bin := buildJPBinary(t)
	code, out, errOut := runJPSubprocess(t, bin, "{\"foo\":1}\n", "--query-alias=alias_k037", "foo")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout: %q stderr: %q)", code, out, errOut)
	}
	if len(errOut) == 0 {
		t.Errorf("expected a non-empty stderr diagnostic")
	}
}
