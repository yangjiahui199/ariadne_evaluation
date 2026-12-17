package main

import (
	"bufio"
	"bytes"
	"errors"
	"io"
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
		name     string
		in       string
		want     string
		wantEOF  bool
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
