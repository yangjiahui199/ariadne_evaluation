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
		t.Fatalf("unexpected compile error for %q: %v", expression, err)
	}
	return compiled
}

func evalJSONL(t *testing.T, expression, input string) (string, error) {
	t.Helper()
	var buf bytes.Buffer
	err := runJSONLStream(mustCompile(t, expression), strings.NewReader(input), &buf)
	return buf.String(), err
}

func TestJSONLLF(t *testing.T) {
	output, err := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", output)
	}
}

func TestJSONLCRLF(t *testing.T) {
	output, err := evalJSONL(t, "a", "{\"a\":1}\r\n{\"a\":2}\r\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", output)
	}
}

func TestJSONLNoFinalNewline(t *testing.T) {
	output, err := evalJSONL(t, "a", "{\"a\":1}\n{\"a\":2}")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", output)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	output, err := evalJSONL(t, "a", "")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "" {
		t.Fatalf("expected empty output, got %q", output)
	}
}

func TestJSONLNullInput(t *testing.T) {
	output, err := evalJSONL(t, "@", "null\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "null\n" {
		t.Fatalf("expected %q, got %q", "null\n", output)
	}
}

func TestJSONLNullResult(t *testing.T) {
	output, err := evalJSONL(t, "a", "{\"a\":null}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "null\n" {
		t.Fatalf("expected %q, got %q", "null\n", output)
	}
}

func TestJSONLCompactOutput(t *testing.T) {
	output, err := evalJSONL(t, "@", "{\"b\": [1, 2], \"a\": {\"c\": 3}}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "{\"a\":{\"c\":3},\"b\":[1,2]}\n" {
		t.Fatalf("expected compact JSON, got %q", output)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	output, err := evalJSONL(t, "a", "{\"a\":1}\n\n   \n{\"a\":2}\n")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if output != "1\n2\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n", output)
	}
}

func TestJSONLInvalidJSON(t *testing.T) {
	_, err := evalJSONL(t, "a", "not json\n")
	if err == nil {
		t.Fatal("expected error for invalid JSON")
	}
	if !strings.Contains(err.Error(), "line 1") {
		t.Fatalf("expected error to reference line 1, got: %v", err)
	}
}

func TestJSONLBlankLinesCountTowardLineNumber(t *testing.T) {
	_, err := evalJSONL(t, "a", "{\"a\":1}\n\nnot json\n")
	if err == nil {
		t.Fatal("expected error for invalid JSON")
	}
	if !strings.Contains(err.Error(), "line 3") {
		t.Fatalf("expected error to reference line 3, got: %v", err)
	}
}

func TestJSONLStopsOnFirstInvalidJSON(t *testing.T) {
	output, err := evalJSONL(t, "a", "{\"a\":1}\nnot json\n{\"a\":2}\n")
	if err == nil {
		t.Fatal("expected error for invalid JSON")
	}
	// Only the first record should be emitted before the error stops processing.
	if output != "1\n" {
		t.Fatalf("expected only the first record in output, got %q", output)
	}
	if !strings.Contains(err.Error(), "line 2") {
		t.Fatalf("expected error to reference line 2, got: %v", err)
	}
}

func TestJSONLReusesCompiledExpression(t *testing.T) {
	// A single compiled expression is shared across every record.
	compiled := mustCompile(t, "foo.bar")
	input := "{\"foo\":{\"bar\":1}}\n{\"foo\":{\"bar\":2}}\n{\"foo\":{\"bar\":3}}\n"
	var buf bytes.Buffer
	if err := runJSONLStream(compiled, strings.NewReader(input), &buf); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if buf.String() != "1\n2\n3\n" {
		t.Fatalf("expected %q, got %q", "1\n2\n3\n", buf.String())
	}
}
