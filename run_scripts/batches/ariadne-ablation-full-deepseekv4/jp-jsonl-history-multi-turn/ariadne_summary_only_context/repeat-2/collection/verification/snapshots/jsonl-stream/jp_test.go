package main

import (
	"bytes"
	"io"
	"strings"
	"testing"

	"github.com/jmespath/go-jmespath"
)

func mustCompile(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("Compile(%q) failed: %v", expression, err)
	}
	return compiled
}

func TestEvaluateJSONLBasicInOrder(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLReusesCompiledExpression(t *testing.T) {
	// One compiled expression drives every line; results differ per document
	// and follow input order, proving the compiled value is reused.
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":\"x\"}\n{\"b\":2}\n{\"a\":{\"c\":1}}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "\"x\"\nnull\n{\"c\":1}\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLOutputsNullLiteral(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"b\":2}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "null\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLCompactOutput(t *testing.T) {
	compiled := mustCompile(t, "foo")
	in := strings.NewReader("{\"foo\":[\"a\",\"b\"],\"bar\": 1}\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "[\"a\",\"b\"]\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLSkipsBlankLines(t *testing.T) {
	compiled := mustCompile(t, "a")
	// Leading, middle and trailing blank lines (including whitespace-only
	// lines) produce no output.
	in := strings.NewReader("\n{\"a\":1}\n   \n\t\n{\"a\":2}\n\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLHandlesCRLF(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\r\n\r\n{\"a\":2}\r\n")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLHandlesMissingFinalNewline(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("{\"a\":1}\n{\"a\":2}")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}

func TestEvaluateJSONLEmptyInput(t *testing.T) {
	compiled := mustCompile(t, "a")
	in := strings.NewReader("")
	var out bytes.Buffer
	if err := evaluateJSONL(in, &out, compiled); err != nil {
		t.Fatalf("evaluateJSONL returned error: %v", err)
	}
	if got := out.String(); got != "" {
		t.Fatalf("got %q, want empty output", got)
	}
}

func TestEvaluateJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	compiled := mustCompile(t, "a")
	// Line 1 is blank, line 2 is valid, line 3 is malformed. The error must
	// reference line 3 (blank lines still count toward the physical line
	// number) and stop before line 4.
	in := strings.NewReader("\n{\"a\":1}\n{invalid\n{\"a\":2}\n")
	var out bytes.Buffer
	err := evaluateJSONL(in, &out, compiled)
	if err == nil {
		t.Fatal("expected an error for malformed JSON, got nil")
	}
	if !strings.Contains(err.Error(), "line 3") {
		t.Fatalf("error %q does not mention line 3", err.Error())
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output before bad line: got %q, want %q", got, want)
	}
}

type trackingReader struct {
	read bool
}

func (r *trackingReader) Read(p []byte) (int, error) {
	r.read = true
	return 0, io.EOF
}

func TestProcessJSONLSyntaxErrorBeforeReading(t *testing.T) {
	// A syntax error must be detected by the single compile step before any
	// input is read.
	r := &trackingReader{}
	var out bytes.Buffer
	err := processJSONL(r, &out, "foo[")
	if err == nil {
		t.Fatal("expected a syntax error, got nil")
	}
	if _, ok := err.(jmespath.SyntaxError); !ok {
		t.Fatalf("expected jmespath.SyntaxError, got %T: %v", err, err)
	}
	if r.read {
		t.Fatal("input must not be read when the expression fails to compile")
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

func TestProcessJSONLCompilesOnceAndStreams(t *testing.T) {
	in := strings.NewReader("{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n")
	var out bytes.Buffer
	if err := processJSONL(in, &out, "a"); err != nil {
		t.Fatalf("processJSONL returned error: %v", err)
	}
	if got, want := out.String(), "1\n2\n3\n"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}
