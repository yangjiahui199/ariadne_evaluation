package main

import (
	"bytes"
	"errors"
	"io"
	"strings"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

type line struct {
	no   int
	text string
}

func readAllLines(t *testing.T, r *jsonlLineReader) []line {
	t.Helper()
	var out []line
	for {
		text, no, err := r.Next()
		if err == io.EOF {
			return out
		}
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		out = append(out, line{no: no, text: string(text)})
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
	r := newJSONLLineReader(strings.NewReader("a\nb\nc\n"))
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, "b"}, {3, "c"},
	})
}

func TestJSONLLineReaderCRLF(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\r\nb\r\nc\r\n"))
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, "b"}, {3, "c"},
	})
}

func TestJSONLLineReaderNoTrailingNewline(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\nb\nc"))
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, "b"}, {3, "c"},
	})
}

func TestJSONLLineReaderEmptyInput(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader(""))
	assertLines(t, readAllLines(t, r), nil)
}

func TestJSONLLineReaderBlankLinesCountTowardLineNumbers(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\n\n \nb\n"))
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, ""}, {3, " "}, {4, "b"},
	})
}

func TestJSONLLineReaderCRLFBlankLine(t *testing.T) {
	r := newJSONLLineReader(strings.NewReader("a\r\n\r\nb\r\n"))
	assertLines(t, readAllLines(t, r), []line{
		{1, "a"}, {2, ""}, {3, "b"},
	})
}

// runProcess drives processJSONL over the given input and expression using the
// requested on-error policy, returning the exit code, stdout and stderr.
func runProcess(t *testing.T, input, expression, onError string) (int, string, string) {
	t.Helper()
	compiled := jmespath.MustCompile(expression)
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader(input), &out, &errOut, compiled, onError)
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
		done <- processJSONL(pr, channelWriter{ch: results}, io.Discard, compiled, "stop")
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
	code := runJSONLStreams("foo[", "stop", in, &out, &errOut)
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
	code := runJSONLStreams("foo", "stop", strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestJSONLStreamsInvalidOnError(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONLStreams("foo", "bogus", strings.NewReader("{\"foo\":1}\n"), &out, &errOut)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if !strings.Contains(errOut.String(), "on-error") {
		t.Errorf("stderr %q does not mention on-error", errOut.String())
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
	code := processJSONL(errorReader{}, &out, &errOut, compiled, "skip")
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
	code := processJSONL(strings.NewReader("1\n"), failingWriter{}, &errOut, compiled, "skip")
	if code != 3 {
		t.Fatalf("exit code = %d, want 3, stderr = %q", code, errOut.String())
	}
	if !strings.Contains(errOut.String(), "Error writing output") {
		t.Errorf("stderr %q does not report a write error", errOut.String())
	}
}
