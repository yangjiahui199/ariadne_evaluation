package main

import (
	"bufio"
	"bytes"
	"errors"
	"fmt"
	"io"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

var errBoom = errors.New("boom")

type errReader struct{ err error }

func (r errReader) Read([]byte) (int, error) { return 0, r.err }

type errWriter struct{ err error }

func (w errWriter) Write([]byte) (int, error) { return 0, w.err }

func mustCompile(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("Compile(%q): %v", expr, err)
	}
	return compiled
}

func runJSONLString(t *testing.T, expr, input, onError string) (out, errOut string, code int) {
	return runJSONLStringMax(t, expr, input, onError, defaultMaxRecordBytes)
}

func runJSONLStringMax(t *testing.T, expr, input, onError string, maxBytes int) (out, errOut string, code int) {
	t.Helper()
	var outBuf, errBuf bytes.Buffer
	code = processJSONL(strings.NewReader(input), &outBuf, &errBuf, mustCompile(t, expr), onError, maxBytes)
	return outBuf.String(), errBuf.String(), code
}

func TestJSONLBasic(t *testing.T) {
	out, errOut, code := runJSONLString(t, "foo", "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "\"bar\"\n\"baz\"\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
	if errOut != "" {
		t.Errorf("unexpected stderr: %q", errOut)
	}
}

func TestJSONLPreservesInputOrder(t *testing.T) {
	out, errOut, code := runJSONLString(t, "n", "{\"n\":1}\n{\"n\":2}\n{\"n\":3}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "1\n2\n3\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLPrintsNull(t *testing.T) {
	out, errOut, code := runJSONLString(t, "foo", "{\"foo\":null}\n{\"bar\":1}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "null\nnull\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	out, errOut, code := runJSONLString(t, "a", "{\"a\":1}\n\n \t\n{\"a\":3}\n", "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "1\n3\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	_, errOut, code := runJSONLString(t, "a", "{\"a\":1}\n\n\nnot-json\n", "stop")
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if !strings.Contains(errOut, "line 4") {
		t.Errorf("stderr %q does not report physical line 4", errOut)
	}
}

func TestJSONLCRLF(t *testing.T) {
	out, errOut, code := runJSONLString(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n", "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLNoTrailingNewline(t *testing.T) {
	out, errOut, code := runJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}", "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	out, errOut, code := runJSONLString(t, "a", "", "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if out != "" {
		t.Errorf("got %q, want empty output", out)
	}
}

func TestJSONLBadJSONStopsAndKeepsPriorOutput(t *testing.T) {
	out, errOut, code := runJSONLString(t, "a", "{\"a\":1}\nnot-json\n{\"a\":3}\n", "stop")
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if want := "1\n"; out != want {
		t.Errorf("got %q, want %q (prior output should be kept)", out, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not report physical line 2", errOut)
	}
}

func TestJSONLMultipleValuesOnLine(t *testing.T) {
	_, errOut, code := runJSONLString(t, "a", "{\"a\":1}{\"a\":2}\n", "stop")
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not report physical line 1", errOut)
	}
	if !strings.Contains(errOut, "multiple JSON values") {
		t.Errorf("stderr %q does not mention multiple JSON values", errOut)
	}
}

func TestJSONLTrailingGarbage(t *testing.T) {
	_, errOut, code := runJSONLString(t, "a", "{\"a\":1} garbage\n", "stop")
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not report physical line 1", errOut)
	}
	if !strings.Contains(errOut, "trailing data") {
		t.Errorf("stderr %q does not mention trailing data", errOut)
	}
}

func TestJSONLEvalErrorReportsLineNumber(t *testing.T) {
	out, errOut, code := runJSONLString(t, "sort(@)", "[3,1,2]\n{\"a\":1}\n", "stop")
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if want := "[1,2,3]\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not report physical line 2", errOut)
	}
	if !strings.Contains(errOut, "Error evaluating JMESPath expression") {
		t.Errorf("stderr %q does not mention evaluation error", errOut)
	}
}

func TestJSONLSkipContinuesAndExits2(t *testing.T) {
	out, errOut, code := runJSONLString(t, "a", "{\"a\":1}\nnot-json\n{\"a\":3}\n", "skip")
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if want := "1\n3\n"; out != want {
		t.Errorf("got %q, want %q (error record should be skipped)", out, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not report physical line 2", errOut)
	}
}

func TestJSONLSkipSkipsEvalErrors(t *testing.T) {
	out, errOut, code := runJSONLString(t, "sort(@)", "[3,1,2]\n{\"a\":1}\n[2,1]\n", "skip")
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if want := "[1,2,3]\n[1,2]\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not report physical line 2", errOut)
	}
}

func TestJSONLSkipNoErrorsExits0(t *testing.T) {
	out, errOut, code := runJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}\n", "skip")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLReadErrorExits3(t *testing.T) {
	var out, errBuf bytes.Buffer
	code := processJSONL(errReader{err: errBoom}, &out, &errBuf, mustCompile(t, "a"), "stop", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit code %d, want 3", code)
	}
	if out.String() != "" {
		t.Errorf("unexpected output %q", out.String())
	}
	if !strings.Contains(errBuf.String(), "Error reading input") {
		t.Errorf("stderr %q does not mention read error", errBuf.String())
	}
}

func TestJSONLWriteErrorExits3(t *testing.T) {
	var errBuf bytes.Buffer
	code := processJSONL(strings.NewReader("{\"a\":1}\n"), errWriter{err: errBoom}, &errBuf, mustCompile(t, "a"), "stop", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit code %d, want 3", code)
	}
	if !strings.Contains(errBuf.String(), "Error writing output") {
		t.Errorf("stderr %q does not mention write error", errBuf.String())
	}
}

func TestJSONLLargeLine(t *testing.T) {
	big := strings.Repeat("x", 100000)
	out, errOut, code := runJSONLString(t, "a", fmt.Sprintf("{\"a\":%q}\n", big), "stop")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := strconv.Quote(big) + "\n"; out != want {
		t.Errorf("got %d bytes, want %d bytes", len(out), len(want))
	}
}

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	// "\"abc\"" is 5 bytes (allowed); "\"abcd\"" is 6 bytes (N+1, too long).
	out, errOut, code := runJSONLStringMax(t, "@", "\"abc\"\n\"abcd\"\n", "stop", 5)
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if want := "\"abc\"\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not report physical line 2", errOut)
	}
}

func TestJSONLMaxRecordBytesCRLF(t *testing.T) {
	// Content "\"abc\"" is 5 bytes; the CRLF terminator must not be counted.
	out, errOut, code := runJSONLStringMax(t, "@", "\"abc\"\r\n", "stop", 5)
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "\"abc\"\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLMaxRecordBytesCRLFTooLong(t *testing.T) {
	// Content "\"abcd\"" is 6 bytes with CRLF; still too long.
	_, errOut, code := runJSONLStringMax(t, "@", "\"abcd\"\r\n", "stop", 5)
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not report physical line 1", errOut)
	}
}

func TestJSONLMaxRecordBytesBlankLine(t *testing.T) {
	// A whitespace-only line is length-checked before being skipped.
	_, errOut, code := runJSONLStringMax(t, "@", "1\n   \n", "stop", 2)
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not report physical line 2", errOut)
	}
}

func TestJSONLMaxRecordBytesBlankLineWithinLimit(t *testing.T) {
	// A short blank line within the limit is still skipped, not an error.
	out, errOut, code := runJSONLStringMax(t, "@", "1\n \n2\n", "stop", 2)
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLMaxRecordBytesSkipRecovery(t *testing.T) {
	// The too-long record is discarded and the next record is still read.
	out, errOut, code := runJSONLStringMax(t, "@", "\"abc\"\n\"abcd\"\n\"ef\"\n", "skip", 5)
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if want := "\"abc\"\n\"ef\"\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "line 2") {
		t.Errorf("stderr %q does not report physical line 2", errOut)
	}
}

func TestJSONLMaxRecordBytesBoundedDiscard(t *testing.T) {
	// A very large too-long record is discarded without buffering it whole,
	// and processing recovers on the next line.
	huge := "\"" + strings.Repeat("x", 10<<20) + "\"\n"
	out, errOut, code := runJSONLStringMax(t, "@", huge+"\"ok\"\n", "skip", 5)
	if code != 2 {
		t.Fatalf("exit code %d, want 2", code)
	}
	if want := "\"ok\"\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Errorf("stderr %q does not report physical line 1", errOut)
	}
}

func TestReadLineLimitedCRLFBoundary(t *testing.T) {
	// A small buffer forces the '\r' and '\n' into separate chunks; the '\r'
	// must still be treated as the CRLF terminator, not content.
	r := bufio.NewReaderSize(strings.NewReader("\"abc\"\r\n"), 6)
	line, tooLong, err := readLineLimited(r, 5)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if tooLong {
		t.Fatalf("line of exactly 5 bytes was reported too long")
	}
	if line != "\"abc\"" {
		t.Errorf("got %q, want %q", line, "\"abc\"")
	}
}

func TestValidMaxRecordBytes(t *testing.T) {
	for _, n := range []int{1, defaultMaxRecordBytes, maxRecordBytesLimit} {
		if !validMaxRecordBytes(n) {
			t.Errorf("validMaxRecordBytes(%d) = false, want true", n)
		}
	}
	for _, n := range []int{0, -1, maxRecordBytesLimit + 1} {
		if validMaxRecordBytes(n) {
			t.Errorf("validMaxRecordBytes(%d) = true, want false", n)
		}
	}
}

func TestValidOnError(t *testing.T) {
	for _, v := range []string{"stop", "skip"} {
		if !validOnError(v) {
			t.Errorf("validOnError(%q) = false, want true", v)
		}
	}
	for _, v := range []string{"", "bogus", "STOP", "Skip"} {
		if validOnError(v) {
			t.Errorf("validOnError(%q) = true, want false", v)
		}
	}
}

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

func TestJSONLStreamsOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()

	var out syncBuffer
	var errBuf bytes.Buffer
	compiled := mustCompile(t, "@")
	done := make(chan int, 1)
	go func() {
		done <- processJSONL(pr, &out, &errBuf, compiled, "stop", defaultMaxRecordBytes)
	}()

	// Write a single record without closing the pipe: the record should be
	// emitted while input is still open.
	if _, err := pw.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	deadline := time.Now().Add(5 * time.Second)
	for time.Now().Before(deadline) {
		if strings.Contains(out.String(), "{\"a\":1}") {
			break
		}
		time.Sleep(time.Millisecond)
	}
	if got := out.String(); !strings.Contains(got, "{\"a\":1}") {
		t.Fatalf("record not emitted before EOF, got %q", got)
	}

	pw.Close()
	if code := <-done; code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, errBuf.String())
	}
}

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
		got, ok := queryAliases[name]
		if !ok {
			t.Errorf("missing alias %q", name)
			continue
		}
		if got != expr {
			t.Errorf("alias %q = %q, want %q", name, got, expr)
		}
	}
}
