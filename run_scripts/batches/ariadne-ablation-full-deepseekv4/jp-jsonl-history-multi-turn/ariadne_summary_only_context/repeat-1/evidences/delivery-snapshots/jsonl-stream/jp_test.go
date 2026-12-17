package main

import (
	"bufio"
	"bytes"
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

// runJSONLString evaluates expr against input via processJSONL and returns the
// accumulated stdout along with any processing error.
func runJSONLString(t *testing.T, expr, input string) (string, error) {
	t.Helper()
	compiled := mustCompile(t, expr)
	var out bytes.Buffer
	err := processJSONL(bufio.NewReader(strings.NewReader(input)), &out, compiled)
	return out.String(), err
}

func TestProcessJSONLOutputsInOrder(t *testing.T) {
	got, err := runJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if want := "1\n2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLOutputsNull(t *testing.T) {
	got, err := runJSONLString(t, "a", "{\"a\":1}\n{\"b\":2}\n")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if want := "1\nnull\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLOutputsCompact(t *testing.T) {
	got, err := runJSONLString(t, "@", "{\"b\":1,\"a\":2}\n")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if want := "{\"a\":2,\"b\":1}\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLSkipsBlankLines(t *testing.T) {
	got, err := runJSONLString(t, "a", "{\"a\":1}\n\n   \n\t\n{\"a\":2}\n")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if want := "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLCRLF(t *testing.T) {
	got, err := runJSONLString(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if want := "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLFinalLineWithoutNewline(t *testing.T) {
	got, err := runJSONLString(t, "a", "{\"a\":1}\n{\"a\":2}")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if want := "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	got, err := runJSONLString(t, "a", "")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if got != "" {
		t.Fatalf("output = %q, want empty", got)
	}
}

func TestProcessJSONLWhitespaceOnlyInput(t *testing.T) {
	got, err := runJSONLString(t, "a", "\n\n \n")
	if err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if got != "" {
		t.Fatalf("output = %q, want empty", got)
	}
}

func TestProcessJSONLBadJSONReportsPhysicalLine(t *testing.T) {
	// Line 2 is blank but must still advance the physical line number, so the
	// malformed document on the third physical line is reported as line 3.
	_, err := runJSONLString(t, "a", "{\"a\":1}\n\nnot json\n")
	if err == nil {
		t.Fatal("expected an error for malformed JSON, got nil")
	}
	if !strings.Contains(err.Error(), "line 3") {
		t.Fatalf("error = %q, want it to mention line 3", err)
	}
}

func TestProcessJSONLBadJSONStopsProcessing(t *testing.T) {
	got, err := runJSONLString(t, "a", "{\"a\":1}\nnot json\n{\"a\":2}\n")
	if err == nil {
		t.Fatal("expected an error for malformed JSON, got nil")
	}
	if want := "1\n"; got != want {
		t.Fatalf("output = %q, want %q (later lines must not be processed)", got, want)
	}
}

func TestTrimLineEnding(t *testing.T) {
	cases := []struct {
		in   string
		want string
	}{
		{"abc\n", "abc"},
		{"abc\r\n", "abc"},
		{"abc", "abc"},
		{"abc\r", "abc"},
		{"\n", ""},
		{"\r\n", ""},
	}
	for _, c := range cases {
		if got := string(trimLineEnding([]byte(c.in))); got != c.want {
			t.Errorf("trimLineEnding(%q) = %q, want %q", c.in, got, c.want)
		}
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
	done := make(chan error, 1)
	go func() {
		done <- processJSONL(bufio.NewReader(pr), &out, compiled)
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
	if err := <-done; err != nil {
		t.Fatalf("processJSONL: %v", err)
	}
	if got, want := out.String(), "\"first\"\n\"second\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}
