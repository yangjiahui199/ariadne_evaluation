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
