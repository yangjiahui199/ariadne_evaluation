package main

import (
	"bytes"
	"errors"
	"fmt"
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

// failWriter always returns err without writing any bytes.
type failWriter struct{ err error }

func (w failWriter) Write(p []byte) (int, error) {
	return 0, w.err
}

func TestValidOnError(t *testing.T) {
	for mode, want := range map[string]bool{
		"stop":  true,
		"skip":  true,
		"bogus": false,
		"":      false,
		"STOP":  false,
		"stops": false,
	} {
		t.Run(mode, func(t *testing.T) {
			if got := validOnError(mode); got != want {
				t.Fatalf("validOnError(%q) = %v, want %v", mode, got, want)
			}
		})
	}
}

func TestProcessJSONLRecordErrorsStopMode(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, tc := range []struct {
		name    string
		badLine string
	}{
		{"bad JSON", "not json"},
		{"multiple JSON values", `{"a":2} {"a":3}`},
		{"trailing garbage", `{"a":2} x`},
	} {
		t.Run(tc.name, func(t *testing.T) {
			// The failing record is physical line 2; line 3 must not be processed.
			input := strings.NewReader("{\"a\":1}\n" + tc.badLine + "\n{\"a\":9}\n")
			var out bytes.Buffer
			code, err := processJSONL(compiled, input, &out)
			if code != 2 {
				t.Fatalf("exit code = %d, want 2", code)
			}
			if err == nil {
				t.Fatal("expected record error, got nil")
			}
			if !strings.Contains(err.Error(), "line 2") {
				t.Fatalf("error %q does not reference physical line 2", err)
			}
			if got, want := out.String(), "1\n"; got != want {
				t.Fatalf("output = %q, want %q", got, want)
			}
		})
	}
}

func TestProcessJSONLEvalErrorStopMode(t *testing.T) {
	compiled := mustCompile(t, "length(a)")
	// Line 1 is valid (length of an array), line 2 fails (length of a number).
	input := strings.NewReader("{\"a\":[1,2]}\n{\"a\":1}\n{\"a\":[3]}\n")
	var out bytes.Buffer
	code, err := processJSONL(compiled, input, &out)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected evaluation error, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLSkipModeContinuesAndExits2(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\nnot json\n{\"a\":3}\n{\"a\":4}\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOnError(compiled, input, &out, &errOut, "skip")
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "1\n3\n4\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}

func TestProcessJSONLSkipModeEvalErrorContinues(t *testing.T) {
	compiled := mustCompile(t, "length(a)")
	// Line 2 fails (length of a number) and is skipped; line 3 still runs.
	input := strings.NewReader("{\"a\":[1,2]}\n{\"a\":1}\n{\"a\":[3]}\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOnError(compiled, input, &out, &errOut, "skip")
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "2\n1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}

func TestProcessJSONLSkipModeNoErrorsExits0(t *testing.T) {
	compiled := mustCompile(t, "a")
	input := strings.NewReader("{\"a\":1}\n{\"a\":2}\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOnError(compiled, input, &out, &errOut, "skip")
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if errOut.Len() != 0 {
		t.Fatalf("stderr = %q, want empty", errOut.String())
	}
}

func TestProcessJSONLReadErrorExits3(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, mode := range []string{"stop", "skip"} {
		t.Run(mode, func(t *testing.T) {
			input := errorReader{err: errors.New("read failed")}
			var out, errOut bytes.Buffer
			code, err := processJSONLWithOnError(compiled, input, &out, &errOut, mode)
			if code != 3 {
				t.Fatalf("exit code = %d, want 3", code)
			}
			if err == nil || !strings.Contains(err.Error(), "read failed") {
				t.Fatalf("expected read error, got %v", err)
			}
		})
	}
}

func TestProcessJSONLWriteErrorExits3(t *testing.T) {
	compiled := mustCompile(t, "a")
	for _, mode := range []string{"stop", "skip"} {
		t.Run(mode, func(t *testing.T) {
			input := strings.NewReader("{\"a\":1}\n")
			var errOut bytes.Buffer
			code, err := processJSONLWithOnError(compiled, input, failWriter{err: errors.New("write failed")}, &errOut, mode)
			if code != 3 {
				t.Fatalf("exit code = %d, want 3", code)
			}
			if err == nil || !strings.Contains(err.Error(), "write failed") {
				t.Fatalf("expected write error, got %v", err)
			}
		})
	}
}

func TestValidMaxRecordBytes(t *testing.T) {
	for n, want := range map[int]bool{
		1:        true,
		1048576:  true,
		67108864: true,
		0:        false,
		-1:       false,
		67108865: false,
	} {
		t.Run(fmt.Sprintf("%d", n), func(t *testing.T) {
			if got := validMaxRecordBytes(n); got != want {
				t.Fatalf("validMaxRecordBytes(%d) = %v, want %v", n, got, want)
			}
		})
	}
}

func TestProcessJSONLMaxRecordBytesExactBoundary(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "0" is exactly one byte (N) and must be accepted.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("0\n"), &out, io.Discard, "stop", 1)
	if err != nil {
		t.Fatalf("processJSONLWithOptions returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesOneOver(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "10" is two bytes (N+1) and must be rejected as a record error.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("10\n"), &out, io.Discard, "stop", 1)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized line, got nil")
	}
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not reference physical line 1", err)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
}

func TestProcessJSONLMaxRecordBytesCRLFNotCounted(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "0\r\n" has one content byte plus a CRLF terminator; CRLF is not counted.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("0\r\n"), &out, io.Discard, "stop", 1)
	if err != nil {
		t.Fatalf("processJSONLWithOptions returned error: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesCRLFOneOver(t *testing.T) {
	compiled := mustCompile(t, "@")
	// "10\r\n" has two content bytes (N+1) and must be rejected.
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, strings.NewReader("10\r\n"), &out, io.Discard, "stop", 1)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized line, got nil")
	}
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("error %q does not reference physical line 1", err)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
}

func TestProcessJSONLMaxRecordBytesBlankLineCheckedFirst(t *testing.T) {
	compiled := mustCompile(t, "@")
	// Line 2 is four spaces (4 bytes). With max 3 it must be reported as
	// oversized before being skipped as blank.
	input := strings.NewReader("0\n    \n")
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, io.Discard, "stop", 3)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized blank line, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesStopKeepsOutput(t *testing.T) {
	compiled := mustCompile(t, "@")
	input := strings.NewReader("0\n10\n1\n")
	var out bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, io.Discard, "stop", 1)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if err == nil {
		t.Fatal("expected record error for oversized line, got nil")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("error %q does not reference physical line 2", err)
	}
	if got, want := out.String(), "0\n"; got != want {
		t.Fatalf("output = %q, want %q (records after the oversized line must not be processed)", got, want)
	}
}

func TestProcessJSONLMaxRecordBytesSkipContinues(t *testing.T) {
	compiled := mustCompile(t, "@")
	input := strings.NewReader("0\n10\n1\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, &errOut, "skip", 1)
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "0\n1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}

func TestProcessJSONLMaxRecordBytesSkipDiscardsLongLine(t *testing.T) {
	compiled := mustCompile(t, "@")
	// The oversized line is much larger than the internal read chunk so that the
	// bounded discard path is exercised; the following record must still be read.
	oversized := strings.Repeat("x", 256*1024)
	input := strings.NewReader("0\n" + oversized + "\n5\n")
	var out, errOut bytes.Buffer
	code, err := processJSONLWithOptions(compiled, input, &out, &errOut, "skip", 16)
	if err != nil {
		t.Fatalf("skip mode returned error: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if got, want := out.String(), "0\n5\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr %q does not reference physical line 2", errOut.String())
	}
}
