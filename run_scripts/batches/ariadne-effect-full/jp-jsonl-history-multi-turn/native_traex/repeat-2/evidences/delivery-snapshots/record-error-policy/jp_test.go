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
		t.Fatalf("compile %q: %v", expression, err)
	}
	return compiled
}

func runJSONLString(t *testing.T, expression, input string, onError onErrorMode) (output, stderr string, result jsonlResult) {
	t.Helper()
	var out, errOut bytes.Buffer
	result = processJSONL(mustCompile(t, expression), strings.NewReader(input), &out, &errOut, onError)
	return out.String(), errOut.String(), result
}

func TestJSONLBasic(t *testing.T) {
	output, stderr, result := runJSONLString(t, "foo", "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n", onErrorStop)
	if result.streamErr != nil || result.recordErrors != 0 {
		t.Fatalf("unexpected result: %+v", result)
	}
	if stderr != "" {
		t.Fatalf("unexpected stderr: %q", stderr)
	}
	if output != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLCompactOutput(t *testing.T) {
	output, _, _ := runJSONLString(t, "a", "{\"a\":{\"b\":1}}\n", onErrorStop)
	if output != "{\"b\":1}\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLNullResult(t *testing.T) {
	output, _, _ := runJSONLString(t, "foo", "null\n{\"foo\":1}\n", onErrorStop)
	if output != "null\n1\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	output, _, result := runJSONLString(t, "a", "{\"a\":1}\n\n{\"a\":2}\n", onErrorStop)
	if result.recordErrors != 0 || result.streamErr != nil {
		t.Fatalf("unexpected result: %+v", result)
	}
	if output != "1\n2\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLWhitespaceOnlyLineSkipped(t *testing.T) {
	output, _, _ := runJSONLString(t, "a", "{\"a\":1}\n   \t\n{\"a\":2}\n", onErrorStop)
	if output != "1\n2\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLCRLF(t *testing.T) {
	output, _, _ := runJSONLString(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n", onErrorStop)
	if output != "1\n2\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLNoTrailingNewline(t *testing.T) {
	output, _, _ := runJSONLString(t, "a", "{\"a\":1}", onErrorStop)
	if output != "1\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	output, stderr, result := runJSONLString(t, "a", "", onErrorStop)
	if result.recordErrors != 0 || result.streamErr != nil {
		t.Fatalf("unexpected result: %+v", result)
	}
	if stderr != "" || output != "" {
		t.Fatalf("unexpected output/stderr: %q / %q", output, stderr)
	}
}

func TestJSONLOnlyBlankLines(t *testing.T) {
	output, _, result := runJSONLString(t, "a", "\n\n\n", onErrorStop)
	if result.recordErrors != 0 || result.streamErr != nil {
		t.Fatalf("unexpected result: %+v", result)
	}
	if output != "" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	output, stderr, result := runJSONLString(t, "a", "{\"a\":1}\n\n{bad}\n", onErrorStop)
	if result.recordErrors != 1 {
		t.Fatalf("expected 1 record error, got %d", result.recordErrors)
	}
	if !strings.Contains(stderr, "line 3") {
		t.Fatalf("expected stderr to reference physical line 3, got: %q", stderr)
	}
	// The first record is emitted before the bad line is encountered.
	if output != "1\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLBadJSONStopsProcessing(t *testing.T) {
	output, _, result := runJSONLString(t, "a", "{\"a\":1}\n{bad}\n{\"a\":2}\n", onErrorStop)
	if result.recordErrors != 1 {
		t.Fatalf("expected 1 record error, got %d", result.recordErrors)
	}
	if output != "1\n" {
		t.Fatalf("expected only the first record to be emitted, got: %q", output)
	}
}

func TestJSONLMultipleValuesOnOneLine(t *testing.T) {
	output, stderr, result := runJSONLString(t, "a", "1 2\n", onErrorStop)
	if result.recordErrors != 1 {
		t.Fatalf("expected 1 record error, got %d", result.recordErrors)
	}
	if !strings.Contains(stderr, "line 1") {
		t.Fatalf("expected stderr to reference line 1, got: %q", stderr)
	}
	if output != "" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLTrailingGarbage(t *testing.T) {
	output, stderr, result := runJSONLString(t, "a", "{\"a\":1}x\n", onErrorStop)
	if result.recordErrors != 1 {
		t.Fatalf("expected 1 record error, got %d", result.recordErrors)
	}
	if !strings.Contains(stderr, "line 1") {
		t.Fatalf("expected stderr to reference line 1, got: %q", stderr)
	}
	if output != "" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLEvaluationErrorIncludesLineNumber(t *testing.T) {
	// length(@) on a number is a runtime error (not a syntax error), so the
	// expression compiles but evaluating it fails against the numeric line.
	compiled := mustCompile(t, "length(@)")
	var out, errOut bytes.Buffer
	result := processJSONL(compiled, strings.NewReader("{\"a\":1}\n1\n"), &out, &errOut, onErrorStop)
	if result.recordErrors != 1 {
		t.Fatalf("expected 1 record error, got %d", result.recordErrors)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("expected stderr to reference line 2, got: %q", errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

func TestJSONLOnErrorSkipContinues(t *testing.T) {
	output, stderr, result := runJSONLString(t, "a", "{\"a\":1}\n{bad}\n{\"a\":2}\n", onErrorSkip)
	if result.recordErrors != 1 {
		t.Fatalf("expected 1 record error, got %d", result.recordErrors)
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("expected stderr to reference line 2, got: %q", stderr)
	}
	if output != "1\n2\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLOnErrorSkipMultipleErrors(t *testing.T) {
	output, stderr, result := runJSONLString(t, "a", "{\"a\":1}\n{bad}\n{\"a\":2}\n{also bad}\n{\"a\":3}\n", onErrorSkip)
	if result.recordErrors != 2 {
		t.Fatalf("expected 2 record errors, got %d", result.recordErrors)
	}
	if !strings.Contains(stderr, "line 2") || !strings.Contains(stderr, "line 4") {
		t.Fatalf("expected stderr to reference lines 2 and 4, got: %q", stderr)
	}
	if output != "1\n2\n3\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLOnErrorSkipEvaluationError(t *testing.T) {
	compiled := mustCompile(t, "length(@)")
	var out, errOut bytes.Buffer
	result := processJSONL(compiled, strings.NewReader("{\"a\":1}\n1\n{\"a\":2}\n"), &out, &errOut, onErrorSkip)
	if result.recordErrors != 1 {
		t.Fatalf("expected 1 record error, got %d", result.recordErrors)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("expected stderr to reference line 2, got: %q", errOut.String())
	}
	// length of each single-key object is 1; the numeric record errors.
	if out.String() != "1\n1\n" {
		t.Fatalf("unexpected output: %q", out.String())
	}
}

type failingReader struct{}

func (failingReader) Read(p []byte) (int, error) {
	return 0, errors.New("read boom")
}

type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write boom")
}

func TestJSONLStreamReadError(t *testing.T) {
	var out, errOut bytes.Buffer
	result := processJSONL(mustCompile(t, "a"), failingReader{}, &out, &errOut, onErrorSkip)
	if result.streamErr == nil {
		t.Fatal("expected a stream error")
	}
	if jsonlExitCode(result) != 3 {
		t.Fatalf("expected exit code 3, got %d", jsonlExitCode(result))
	}
	if result.recordErrors != 0 {
		t.Fatalf("unexpected record errors: %d", result.recordErrors)
	}
}

func TestJSONLStreamWriteError(t *testing.T) {
	var errOut bytes.Buffer
	result := processJSONL(mustCompile(t, "a"), strings.NewReader("{\"a\":1}\n"), failingWriter{}, &errOut, onErrorSkip)
	if result.streamErr == nil {
		t.Fatal("expected a stream error")
	}
	if jsonlExitCode(result) != 3 {
		t.Fatalf("expected exit code 3, got %d", jsonlExitCode(result))
	}
}

func TestJSONLExitCode(t *testing.T) {
	cases := []struct {
		result jsonlResult
		want   int
	}{
		{jsonlResult{}, 0},
		{jsonlResult{recordErrors: 1}, 2},
		{jsonlResult{streamErr: errors.New("boom")}, 3},
		{jsonlResult{recordErrors: 2, streamErr: errors.New("boom")}, 3},
	}
	for _, tc := range cases {
		if got := jsonlExitCode(tc.result); got != tc.want {
			t.Errorf("jsonlExitCode(%+v) = %d, want %d", tc.result, got, tc.want)
		}
	}
}

func TestParseOnError(t *testing.T) {
	cases := []struct {
		value   string
		want    onErrorMode
		wantErr bool
	}{
		{"stop", onErrorStop, false},
		{"skip", onErrorSkip, false},
		{"", onErrorStop, false},
		{"bogus", onErrorStop, true},
	}
	for _, tc := range cases {
		got, err := parseOnError(tc.value)
		if (err != nil) != tc.wantErr {
			t.Errorf("parseOnError(%q) err = %v, wantErr %v", tc.value, err, tc.wantErr)
			continue
		}
		if !tc.wantErr && got != tc.want {
			t.Errorf("parseOnError(%q) = %v, want %v", tc.value, got, tc.want)
		}
	}
}
