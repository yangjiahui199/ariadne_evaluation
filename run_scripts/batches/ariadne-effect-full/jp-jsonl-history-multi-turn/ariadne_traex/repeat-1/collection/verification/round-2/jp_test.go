package main

import (
	"bytes"
	"errors"
	"io"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

func mustCompile(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("jmespath.Compile(%q) failed: %v", expression, err)
	}
	return compiled
}

// syncBuffer is a goroutine-safe bytes.Buffer used by the streaming test, where
// processJSONL writes from a separate goroutine while the test reads progress.
type syncBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *syncBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *syncBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

// errorReader always returns err without consuming any input.
type errorReader struct{ err error }

func (r errorReader) Read(p []byte) (int, error) {
	return 0, r.err
}

func TestProcessJSONLOrderAndNull(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\nnull\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	compiled := mustCompile(t, "a")
	// Blank and whitespace-only lines must be skipped without producing output.
	input := strings.NewReader("{\"a\":1}\n\n   \n\t\n{\"a\":2}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesCountTowardLineNumber(t *testing.T) {
	compiled := mustCompile(t, "a")
	// The bad JSON line is physical line 3: line 1 is valid, line 2 is blank.
	input := strings.NewReader("{\"a\":1}\n\nnot json\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected error for bad JSON, got nil")
	}
	if !strings.Contains(err.Error(), "line 3") {
		t.Fatalf("error %q does not reference physical line 3", err)
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q (later lines must not be processed)", got, want)
	}
}

func TestProcessJSONLLineEndings(t *testing.T) {
	compiled := mustCompile(t, "a")
	// CRLF, LF, and a final line without a trailing newline are all supported.
	input := strings.NewReader("{\"a\":1}\r\n{\"a\":2}\n{\"a\":3}")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	compiled := mustCompile(t, "a")
	for name, input := range map[string]string{
		"empty":       "",
		"blank lines": "\n\n\n",
		"whitespace":  "   \n\t\n",
	} {
		t.Run(name, func(t *testing.T) {
			var out bytes.Buffer
			code, err := processJSONL(compiled, strings.NewReader(input), &out)
			if err != nil {
				t.Fatalf("processJSONL returned error: %v", err)
			}
			if code != 0 {
				t.Fatalf("processJSONL exit code = %d, want 0", code)
			}
			if out.Len() != 0 {
				t.Fatalf("output = %q, want empty", out.String())
			}
		})
	}
}

func TestProcessJSONLBadJSONStopsWithLineNumber(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\nnot json\n{\"a\":3}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected error for bad JSON, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q (lines after bad JSON must not be processed)", got, want)
	}
}

func TestProcessJSONLStreaming(t *testing.T) {
	compiled := mustCompile(t, "a")
	pr, pw := io.Pipe()
	var out syncBuffer

	type result struct {
		code int
		err  error
	}
	done := make(chan result, 1)
	go func() {
		code, err := processJSONL(compiled, pr, &out)
		done <- result{code: code, err: err}
	}()

	if _, err := io.WriteString(pw, "{\"a\":1}\n"); err != nil {
		t.Fatalf("writing first line: %v", err)
	}

	// The first record must be observable while stdin is still open.
	deadline := time.Now().Add(2 * time.Second)
	for !strings.Contains(out.String(), "1\n") {
		if time.Now().After(deadline) {
			t.Fatalf("first record was not written before input EOF")
		}
		time.Sleep(time.Millisecond)
	}

	if err := pw.Close(); err != nil {
		t.Fatalf("closing pipe: %v", err)
	}
	res := <-done
	if res.err != nil {
		t.Fatalf("processJSONL returned error: %v", res.err)
	}
	if res.code != 0 {
		t.Fatalf("processJSONL exit code = %d, want 0", res.code)
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestEvaluateJSONLCompileErrorBeforeReadingInput(t *testing.T) {
	// A syntax error must be reported before any input line is read.
	input := errorReader{err: errors.New("input must not be read")}
	var out bytes.Buffer
	code, err := evaluateJSONL("bax[expre]ssion", input, &out)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if err == nil {
		t.Fatal("expected compile error, got nil")
	}
	var syntaxError jmespath.SyntaxError
	if !errors.As(err, &syntaxError) {
		t.Fatalf("expected SyntaxError, got %T: %v", err, err)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
}

func TestEvaluateJSONLCompilesExpressionOnce(t *testing.T) {
	compileCalls := 0
	compile := func(expression string) (*jmespath.JMESPath, error) {
		compileCalls++
		return jmespath.Compile(expression)
	}

	input := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n")
	var out bytes.Buffer
	code, err := evaluateJSONLWithCompiler("a", input, &out, compile)
	if err != nil {
		t.Fatalf("evaluateJSONLWithCompiler returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if compileCalls != 1 {
		t.Fatalf("expression compiled %d times, want exactly 1", compileCalls)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}
