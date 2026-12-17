package main

import (
	"bytes"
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

func TestProcessJSONLBasic(t *testing.T) {
	compiled := jmespath.MustCompile("foo")
	var buf bytes.Buffer
	err := processJSONL(strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n"), &buf, compiled)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if got, want := buf.String(), "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLNull(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var buf bytes.Buffer
	if err := processJSONL(strings.NewReader("null\n"), &buf, compiled); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if got, want := buf.String(), "null\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLNullField(t *testing.T) {
	compiled := jmespath.MustCompile("foo")
	var buf bytes.Buffer
	if err := processJSONL(strings.NewReader("{\"foo\":null}\n"), &buf, compiled); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if got, want := buf.String(), "null\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	compiled := jmespath.MustCompile("foo")
	var buf bytes.Buffer
	err := processJSONL(strings.NewReader("{\"foo\":1}\n\n  \n{\"foo\":2}\n"), &buf, compiled)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if got, want := buf.String(), "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	compiled := jmespath.MustCompile("foo")
	var buf bytes.Buffer
	if err := processJSONL(strings.NewReader(""), &buf, compiled); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if buf.Len() != 0 {
		t.Errorf("expected no output, got %q", buf.String())
	}
}

func TestProcessJSONLBadJSON(t *testing.T) {
	compiled := jmespath.MustCompile("foo")
	var buf bytes.Buffer
	err := processJSONL(strings.NewReader("{\"foo\":1}\nnot json\n{\"foo\":2}\n"), &buf, compiled)
	if err == nil {
		t.Fatal("expected error")
	}
	je, ok := err.(*jsonlError)
	if !ok {
		t.Fatalf("expected *jsonlError, got %T", err)
	}
	if je.code != 2 {
		t.Errorf("code = %d, want 2", je.code)
	}
	if !strings.Contains(je.msg, "line 2") {
		t.Errorf("msg %q does not contain 'line 2'", je.msg)
	}
	// The first record must have been written; the bad record and anything
	// after it must not be.
	if got, want := buf.String(), "1\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesCountTowardErrorLineNumber(t *testing.T) {
	compiled := jmespath.MustCompile("@")
	var buf bytes.Buffer
	err := processJSONL(strings.NewReader("\n\nnot json\n"), &buf, compiled)
	if err == nil {
		t.Fatal("expected error")
	}
	je, ok := err.(*jsonlError)
	if !ok {
		t.Fatalf("expected *jsonlError, got %T", err)
	}
	if je.code != 2 {
		t.Errorf("code = %d, want 2", je.code)
	}
	if !strings.Contains(je.msg, "line 3") {
		t.Errorf("msg %q does not contain 'line 3'", je.msg)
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
	done := make(chan error, 1)
	go func() {
		done <- processJSONL(pr, channelWriter{ch: results}, compiled)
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

	if err := <-done; err != nil {
		t.Fatalf("processJSONL error: %v", err)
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
	code := runJSONLStreams("foo[", in, &out, &errOut)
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
	code := runJSONLStreams("foo", strings.NewReader("{\"foo\":1}\n{\"foo\":2}\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}
