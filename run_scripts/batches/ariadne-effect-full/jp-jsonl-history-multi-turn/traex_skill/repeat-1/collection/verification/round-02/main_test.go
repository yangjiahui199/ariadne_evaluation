package main

import (
	"bytes"
	"fmt"
	"io"
	"strconv"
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
		t.Fatalf("Compile(%q): %v", expr, err)
	}
	return compiled
}

func runJSONLString(t *testing.T, expr, input string) (string, error) {
	t.Helper()
	var out bytes.Buffer
	err := processJSONL(strings.NewReader(input), &out, mustCompile(t, expr))
	return out.String(), err
}

func TestJSONLBasic(t *testing.T) {
	out, err := runJSONLString(t, "foo", "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if want := "\"bar\"\n\"baz\"\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLPreservesInputOrder(t *testing.T) {
	input := "{\"n\":1}\n{\"n\":2}\n{\"n\":3}\n"
	out, err := runJSONLString(t, "n", input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if want := "1\n2\n3\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLPrintsNull(t *testing.T) {
	input := "{\"foo\":null}\n{\"bar\":1}\n"
	out, err := runJSONLString(t, "foo", input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if want := "null\nnull\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	input := "{\"a\":1}\n\n \t\n{\"a\":3}\n"
	out, err := runJSONLString(t, "a", input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if want := "1\n3\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	input := "{\"a\":1}\n\n\nnot-json\n"
	_, err := runJSONLString(t, "a", input)
	if err == nil {
		t.Fatal("expected error, got nil")
	}
	if !strings.Contains(err.Error(), "line 4") {
		t.Errorf("error %q does not report physical line 4", err)
	}
}

func TestJSONLCRLF(t *testing.T) {
	input := "{\"a\":1}\r\n{\"a\":2}\r\n"
	out, err := runJSONLString(t, "a", input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if want := "1\n2\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLNoTrailingNewline(t *testing.T) {
	input := "{\"a\":1}\n{\"a\":2}"
	out, err := runJSONLString(t, "a", input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if want := "1\n2\n"; out != want {
		t.Errorf("got %q, want %q", out, want)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	out, err := runJSONLString(t, "a", "")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if out != "" {
		t.Errorf("got %q, want empty output", out)
	}
}

func TestJSONLBadJSONStopsProcessing(t *testing.T) {
	input := "{\"a\":1}\nnot-json\n{\"a\":3}\n"
	out, err := runJSONLString(t, "a", input)
	if err == nil {
		t.Fatal("expected error, got nil")
	}
	if want := "1\n"; out != want {
		t.Errorf("got %q, want %q (processing should stop at first bad line)", out, want)
	}
}

func TestJSONLLargeLine(t *testing.T) {
	big := strings.Repeat("x", 100000)
	out, err := runJSONLString(t, "a", fmt.Sprintf("{\"a\":%q}\n", big))
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if want := strconv.Quote(big) + "\n"; out != want {
		t.Errorf("got %d bytes, want %d bytes", len(out), len(want))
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
	defer pw.Close()

	var out syncBuffer
	compiled := mustCompile(t, "@")
	done := make(chan error, 1)
	go func() {
		done <- processJSONL(pr, &out, compiled)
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
	if err := <-done; err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
}
