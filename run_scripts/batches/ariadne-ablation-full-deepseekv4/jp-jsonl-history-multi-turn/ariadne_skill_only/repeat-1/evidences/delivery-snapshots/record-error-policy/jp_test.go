package main

import (
	"bytes"
	"errors"
	"strings"
	"testing"

	"github.com/jmespath/go-jmespath"
)

func mustCompile(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("unexpected compile error for %q: %v", expression, err)
	}
	return compiled
}

// evalJSONL runs the JSONL stream with the given expression, input and
// skip-errors mode, returning stdout, stderr, and the process exit code.
func evalJSONL(t *testing.T, expression, input string, skipErrors bool) (string, string, int) {
	t.Helper()
	compiled := mustCompile(t, expression)
	var out, errBuf bytes.Buffer
	code := runJSONLStream(compiled, strings.NewReader(input), &out, &errBuf, skipErrors)
	return out.String(), errBuf.String(), code
}

// errReader returns an error on every read, simulating a stream read failure.
type errReader struct{}

func (errReader) Read(p []byte) (int, error) {
	return 0, errors.New("read boom")
}

// errWriter returns an error on every write, simulating a stream write failure.
type errWriter struct{}

func (errWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write boom")
}

func TestJSONLLF(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}\n", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", out)
	}
	if errText != "" {
		t.Fatalf("expected empty stderr, got %q", errText)
	}
}

func TestJSONLCRLF(t *testing.T) {
	out, _, code := evalJSONL(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", out)
	}
}

func TestJSONLNoFinalNewline(t *testing.T) {
	out, _, code := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", out)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "" {
		t.Fatalf("expected empty output, got %q", out)
	}
	if errText != "" {
		t.Fatalf("expected empty stderr, got %q", errText)
	}
}

func TestJSONLNullInput(t *testing.T) {
	out, _, code := evalJSONL(t, "@", "null\n", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "null\n" {
		t.Fatalf("expected %q, got %q", "null\n", out)
	}
}

func TestJSONLNullResult(t *testing.T) {
	out, _, code := evalJSONL(t, "a", "{\"a\":null}\n", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "null\n" {
		t.Fatalf("expected %q, got %q", "null\n", out)
	}
}

func TestJSONLCompactOutput(t *testing.T) {
	out, _, code := evalJSONL(t, "@", "{\"b\": [1, 2], \"a\": {\"c\": 3}}\n", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "{\"a\":{\"c\":3},\"b\":[1,2]}\n" {
		t.Fatalf("expected compact JSON, got %q", out)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\n\n   \n{\"a\":2}\n", false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", out)
	}
	if errText != "" {
		t.Fatalf("expected empty stderr, got %q", errText)
	}
}

func TestJSONLReusesCompiledExpression(t *testing.T) {
	// A single compiled expression is shared across every record.
	compiled := mustCompile(t, "foo.bar")
	input := "{\"foo\":{\"bar\":1}}\n{\"foo\":{\"bar\":2}}\n{\"foo\":{\"bar\":3}}\n"
	var out, errBuf bytes.Buffer
	code := runJSONLStream(compiled, strings.NewReader(input), &out, &errBuf, false)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out.String() != "1\n2\n3\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n3\n", out.String())
	}
}

func TestJSONLBadJSON(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "not json\n", false)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("expected error to reference line 1, got: %q", errText)
	}
}

func TestJSONLMultipleJSONValues(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "{\"a\":1} {\"b\":2}\n", false)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("expected error to reference line 1, got: %q", errText)
	}
	if !strings.Contains(errText, "multiple JSON values") {
		t.Fatalf("expected multiple JSON values error, got: %q", errText)
	}
}

func TestJSONLTrailingGarbage(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "{\"a\":1} garbage\n", false)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("expected error to reference line 1, got: %q", errText)
	}
	if !strings.Contains(errText, "trailing characters") {
		t.Fatalf("expected trailing characters error, got: %q", errText)
	}
}

func TestJSONLEvalError(t *testing.T) {
	_, errText, code := evalJSONL(t, "length(a)", "{\"a\":5}\n", false)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("expected error to reference line 1, got: %q", errText)
	}
	if !strings.Contains(errText, "evaluating JMESPath expression") {
		t.Fatalf("expected evaluation error, got: %q", errText)
	}
}

func TestJSONLStopStopsAtFirstErrorAndPreservesOutput(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\nnot json\n{\"a\":2}\n", false)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if out != "1\n" {
		t.Fatalf("expected only first record in output, got %q", out)
	}
	if !strings.Contains(errText, "line 2") {
		t.Fatalf("expected error to reference line 2, got: %q", errText)
	}
}

func TestJSONLSkipContinues(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\nnot json\n{\"a\":2}\n", true)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected all valid records in output, got %q", out)
	}
	if !strings.Contains(errText, "line 2") {
		t.Fatalf("expected error to reference line 2, got: %q", errText)
	}
}

func TestJSONLSkipReportsAllErrors(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "bad\n{\"a\":1}\nworse\n{\"a\":2}\n", true)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected all valid records in output, got %q", out)
	}
	if !strings.Contains(errText, "line 1") || !strings.Contains(errText, "line 3") {
		t.Fatalf("expected errors to reference lines 1 and 3, got: %q", errText)
	}
}

func TestJSONLSkipReturnsZeroWhenNoErrors(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}\n", true)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if errText != "" {
		t.Fatalf("expected empty stderr, got %q", errText)
	}
}

func TestJSONLBlankLinesCountTowardLineNumber(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "{\"a\":1}\n\nnot json\n", false)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if !strings.Contains(errText, "line 3") {
		t.Fatalf("expected error to reference line 3, got: %q", errText)
	}
}

func TestJSONLReadError(t *testing.T) {
	compiled := mustCompile(t, "a")
	var out, errBuf bytes.Buffer
	code := runJSONLStream(compiled, errReader{}, &out, &errBuf, false)
	if code != 3 {
		t.Fatalf("expected exit code 3, got %d", code)
	}
	if !strings.Contains(errBuf.String(), "read boom") {
		t.Fatalf("expected read error in stderr, got: %q", errBuf.String())
	}
}

func TestJSONLWriteError(t *testing.T) {
	compiled := mustCompile(t, "a")
	var errBuf bytes.Buffer
	code := runJSONLStream(compiled, strings.NewReader("{\"a\":1}\n"), errWriter{}, &errBuf, false)
	if code != 3 {
		t.Fatalf("expected exit code 3, got %d", code)
	}
	if !strings.Contains(errBuf.String(), "write boom") {
		t.Fatalf("expected write error in stderr, got: %q", errBuf.String())
	}
}

func TestJSONLWriteErrorIsFatalEvenInSkipMode(t *testing.T) {
	compiled := mustCompile(t, "a")
	var errBuf bytes.Buffer
	code := runJSONLStream(compiled, strings.NewReader("{\"a\":1}\n"), errWriter{}, &errBuf, true)
	if code != 3 {
		t.Fatalf("expected exit code 3, got %d", code)
	}
}

func TestOnErrorSkipMode(t *testing.T) {
	cases := []struct {
		value    string
		wantSkip bool
		wantErr  bool
	}{
		{"stop", false, false},
		{"skip", true, false},
		{"", false, false}, // default
		{"bogus", false, true},
		{"STOP", false, true},
	}
	for _, c := range cases {
		gotSkip, err := onErrorSkipMode(c.value)
		if c.wantErr {
			if err == nil {
				t.Errorf("onErrorSkipMode(%q): expected error, got none", c.value)
			}
			continue
		}
		if err != nil {
			t.Errorf("onErrorSkipMode(%q): unexpected error: %v", c.value, err)
			continue
		}
		if gotSkip != c.wantSkip {
			t.Errorf("onErrorSkipMode(%q): expected skip=%v, got %v", c.value, c.wantSkip, gotSkip)
		}
	}
}
