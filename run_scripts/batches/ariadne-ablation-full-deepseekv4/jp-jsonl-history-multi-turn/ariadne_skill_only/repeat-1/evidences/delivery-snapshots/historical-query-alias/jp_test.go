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

// evalJSONL runs the JSONL stream with the given expression, input, skip-errors
// mode and record byte limit, returning stdout, stderr, and the process exit
// code.
func evalJSONL(t *testing.T, expression, input string, skipErrors bool, maxBytes int) (string, string, int) {
	t.Helper()
	compiled := mustCompile(t, expression)
	var out, errBuf bytes.Buffer
	code := runJSONLStream(compiled, strings.NewReader(input), &out, &errBuf, skipErrors, maxBytes)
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
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}\n", false, defaultMaxRecordBytes)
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
	out, _, code := evalJSONL(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n", false, defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", out)
	}
}

func TestJSONLNoFinalNewline(t *testing.T) {
	out, _, code := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}", false, defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", out)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "", false, defaultMaxRecordBytes)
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
	out, _, code := evalJSONL(t, "@", "null\n", false, defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "null\n" {
		t.Fatalf("expected %q, got %q", "null\n", out)
	}
}

func TestJSONLNullResult(t *testing.T) {
	out, _, code := evalJSONL(t, "a", "{\"a\":null}\n", false, defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "null\n" {
		t.Fatalf("expected %q, got %q", "null\n", out)
	}
}

func TestJSONLCompactOutput(t *testing.T) {
	out, _, code := evalJSONL(t, "@", "{\"b\": [1, 2], \"a\": {\"c\": 3}}\n", false, defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "{\"a\":{\"c\":3},\"b\":[1,2]}\n" {
		t.Fatalf("expected compact JSON, got %q", out)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\n\n   \n{\"a\":2}\n", false, defaultMaxRecordBytes)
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
	code := runJSONLStream(compiled, strings.NewReader(input), &out, &errBuf, false, defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out.String() != "1\n2\n3\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n3\n", out.String())
	}
}

func TestJSONLBadJSON(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "not json\n", false, defaultMaxRecordBytes)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("expected error to reference line 1, got: %q", errText)
	}
}

func TestJSONLMultipleJSONValues(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "{\"a\":1} {\"b\":2}\n", false, defaultMaxRecordBytes)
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
	_, errText, code := evalJSONL(t, "a", "{\"a\":1} garbage\n", false, defaultMaxRecordBytes)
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
	_, errText, code := evalJSONL(t, "length(a)", "{\"a\":5}\n", false, defaultMaxRecordBytes)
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
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\nnot json\n{\"a\":2}\n", false, defaultMaxRecordBytes)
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
	out, errText, code := evalJSONL(t, "a", "{\"a\":1}\nnot json\n{\"a\":2}\n", true, defaultMaxRecordBytes)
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
	out, errText, code := evalJSONL(t, "a", "bad\n{\"a\":1}\nworse\n{\"a\":2}\n", true, defaultMaxRecordBytes)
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
	_, errText, code := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}\n", true, defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if errText != "" {
		t.Fatalf("expected empty stderr, got %q", errText)
	}
}

func TestJSONLBlankLinesCountTowardLineNumber(t *testing.T) {
	_, errText, code := evalJSONL(t, "a", "{\"a\":1}\n\nnot json\n", false, defaultMaxRecordBytes)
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
	code := runJSONLStream(compiled, errReader{}, &out, &errBuf, false, defaultMaxRecordBytes)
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
	code := runJSONLStream(compiled, strings.NewReader("{\"a\":1}\n"), errWriter{}, &errBuf, false, defaultMaxRecordBytes)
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
	code := runJSONLStream(compiled, strings.NewReader("{\"a\":1}\n"), errWriter{}, &errBuf, true, defaultMaxRecordBytes)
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

func TestParseMaxRecordBytes(t *testing.T) {
	cases := []struct {
		value   string
		want    int
		wantErr bool
	}{
		{"1048576", 1048576, false},
		{"", 1048576, false}, // default
		{"1", 1, false},
		{"67108864", 67108864, false},
		{"0", 0, true},
		{"67108865", 0, true},
		{"abc", 0, true},
		{"1.5", 0, true},
		{"-1", 0, true},
	}
	for _, c := range cases {
		got, err := parseMaxRecordBytes(c.value)
		if c.wantErr {
			if err == nil {
				t.Errorf("parseMaxRecordBytes(%q): expected error, got none", c.value)
			}
			continue
		}
		if err != nil {
			t.Errorf("parseMaxRecordBytes(%q): unexpected error: %v", c.value, err)
			continue
		}
		if got != c.want {
			t.Errorf("parseMaxRecordBytes(%q): expected %d, got %d", c.value, c.want, got)
		}
	}
}

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	cases := []struct {
		name     string
		maxBytes int
		input    string
		wantCode int
		wantOut  string
	}{
		{"exactly N (LF)", 3, "111\n", 0, "111\n"},
		{"N+1 (LF)", 3, "1111\n", 2, ""},
		{"exactly N (CRLF)", 3, "111\r\n", 0, "111\n"},
		{"N+1 (CRLF)", 3, "1111\r\n", 2, ""},
		{"exactly N (no final newline)", 3, "111", 0, "111\n"},
		{"N+1 (no final newline)", 3, "1111", 2, ""},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			out, errText, code := evalJSONL(t, "@", c.input, false, c.maxBytes)
			if code != c.wantCode {
				t.Fatalf("expected exit code %d, got %d (stderr: %q)", c.wantCode, code, errText)
			}
			if out != c.wantOut {
				t.Fatalf("expected output %q, got %q", c.wantOut, out)
			}
		})
	}
}

func TestJSONLBlankLineLengthCheck(t *testing.T) {
	// A blank line within the limit is skipped.
	out, errText, code := evalJSONL(t, "@", "    \n", false, 5)
	if code != 0 {
		t.Fatalf("expected exit code 0, got %d", code)
	}
	if out != "" {
		t.Fatalf("expected empty output, got %q", out)
	}
	if errText != "" {
		t.Fatalf("expected empty stderr, got %q", errText)
	}

	// A blank line longer than the limit is a record error, checked before the
	// blank-line skip.
	_, errText, code = evalJSONL(t, "@", "      \n", false, 5)
	if code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("expected error to reference line 1, got: %q", errText)
	}
	if !strings.Contains(errText, "exceeds") {
		t.Fatalf("expected record-exceeds error, got: %q", errText)
	}
}

func TestJSONLMaxRecordBytesStopPreservesOutput(t *testing.T) {
	out, errText, code := evalJSONL(t, "@", "1\n1111\n2\n", false, 3)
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

func TestJSONLMaxRecordBytesSkipRecovers(t *testing.T) {
	out, errText, code := evalJSONL(t, "@", "1\n1111\n2\n", true, 3)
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

func TestJSONLMaxRecordBytesBoundedDiscard(t *testing.T) {
	// A record far larger than the limit and larger than the reader's internal
	// buffer must be discarded in bounded chunks and recovered from in skip mode.
	big := strings.Repeat("1", 20000)
	input := "1\n" + big + "\n2\n"
	out, errText, code := evalJSONL(t, "@", input, true, 10)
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

func TestQueryAliasExpression(t *testing.T) {
	cases := []struct {
		name   string
		want   string
		wantOK bool
	}{
		{"alias_k037", "record.payload.f_7c63307562bc291e9770d2643d3e8dbc", true},
		{"alias_k081", "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0", true},
		{"alias_k109", "record.payload.f_969998fa68ffb5e4c030958b7bf68743", true},
		{"alias_k001", "", false},
		{"alias_k128", "", false},
		{"", "", false},
		{"bogus", "", false},
	}
	for _, c := range cases {
		got, ok := queryAliasExpression(c.name)
		if ok != c.wantOK {
			t.Errorf("queryAliasExpression(%q): expected ok=%v, got %v", c.name, c.wantOK, ok)
			continue
		}
		if got != c.want {
			t.Errorf("queryAliasExpression(%q): expected %q, got %q", c.name, c.want, got)
		}
	}
}
