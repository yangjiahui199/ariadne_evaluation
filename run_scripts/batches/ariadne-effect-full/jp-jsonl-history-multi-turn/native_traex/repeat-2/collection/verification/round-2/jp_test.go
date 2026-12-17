package main

import (
	"bytes"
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

func runJSONLString(t *testing.T, expression, input string) (string, error) {
	t.Helper()
	var output bytes.Buffer
	err := processJSONL(mustCompile(t, expression), strings.NewReader(input), &output)
	return output.String(), err
}

func TestJSONLBasic(t *testing.T) {
	output, err := runJSONLString(t, "foo", "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "\"bar\"\n\"baz\"\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLCompactOutput(t *testing.T) {
	output, err := runJSONLString(t, "a", "{\"a\":{\"b\":1}}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "{\"b\":1}\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLNullResult(t *testing.T) {
	output, err := runJSONLString(t, "foo", "null\n{\"foo\":1}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "null\n1\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	output, err := runJSONLString(t, "a", "{\"a\":1}\n\n{\"a\":2}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n2\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLWhitespaceOnlyLineSkipped(t *testing.T) {
	output, err := runJSONLString(t, "a", "{\"a\":1}\n   \t\n{\"a\":2}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n2\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLCRLF(t *testing.T) {
	output, err := runJSONLString(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n2\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLNoTrailingNewline(t *testing.T) {
	output, err := runJSONLString(t, "a", "{\"a\":1}")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	output, err := runJSONLString(t, "a", "")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLOnlyBlankLines(t *testing.T) {
	output, err := runJSONLString(t, "a", "\n\n\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	output, err := runJSONLString(t, "a", "{\"a\":1}\n\n{bad}\n")
	if err == nil {
		t.Fatal("expected an error for bad JSON")
	}
	if !strings.Contains(err.Error(), "line 3") {
		t.Fatalf("expected error to reference physical line 3, got: %v", err)
	}
	// The first record is emitted before the bad line is encountered.
	if output != "1\n" {
		t.Fatalf("unexpected output: %q", output)
	}
}

func TestJSONLBadJSONStopsProcessing(t *testing.T) {
	output, err := runJSONLString(t, "a", "{\"a\":1}\n{bad}\n{\"a\":2}\n")
	if err == nil {
		t.Fatal("expected an error for bad JSON")
	}
	if output != "1\n" {
		t.Fatalf("expected only the first record to be emitted, got: %q", output)
	}
}

func TestJSONLEvaluationErrorIncludesLineNumber(t *testing.T) {
	// length(@) on a number is a runtime error (not a syntax error), so the
	// expression compiles but evaluating it fails against the numeric line.
	compiled := mustCompile(t, "length(@)")
	var output bytes.Buffer
	err := processJSONL(compiled, strings.NewReader("{\"a\":1}\n1\n"), &output)
	if err == nil {
		t.Fatal("expected an evaluation error")
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("expected error to reference line 2, got: %v", err)
	}
	// The first record is emitted before the evaluation error on the second.
	if output.String() != "1\n" {
		t.Fatalf("unexpected output: %q", output.String())
	}
}
