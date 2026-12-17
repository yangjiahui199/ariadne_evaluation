package main

import (
	"bufio"
	"bytes"
	"errors"
	"io"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

// compileForTest compiles expr and fails the test if compilation returns an
// error.
func compileForTest(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, code := compileExpression(expr, io.Discard)
	if code != 0 {
		t.Fatalf("compileExpression(%q) returned code %d", expr, code)
	}
	return compiled
}

func TestJSONLMultiLineScenarios(t *testing.T) {
	cases := []struct {
		name    string
		expr    string
		input   string
		wantOut string
	}{
		{
			name:    "LF preserves input order",
			expr:    "@",
			input:   "{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n",
			wantOut: "{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n",
		},
		{
			name:    "CRLF line endings",
			expr:    "@",
			input:   "{\"a\":1}\r\n{\"a\":2}\r\n",
			wantOut: "{\"a\":1}\n{\"a\":2}\n",
		},
		{
			name:    "final line without trailing newline",
			expr:    "@",
			input:   "{\"a\":1}\n{\"a\":2}",
			wantOut: "{\"a\":1}\n{\"a\":2}\n",
		},
		{
			name:    "blank and whitespace-only lines skipped",
			expr:    "@",
			input:   "{\"a\":1}\n\n  \n{\"a\":2}\n",
			wantOut: "{\"a\":1}\n{\"a\":2}\n",
		},
		{
			name:    "null input line emits null",
			expr:    "@",
			input:   "null\n{\"a\":1}\n",
			wantOut: "null\n{\"a\":1}\n",
		},
		{
			name:    "missing field result emits null",
			expr:    "missing",
			input:   "{\"a\":1}\n",
			wantOut: "null\n",
		},
		{
			name:    "compact output strips extra whitespace",
			expr:    "@",
			input:   "{ \"a\" : 1 }\n",
			wantOut: "{\"a\":1}\n",
		},
		{
			name:    "string result stays quoted",
			expr:    "a",
			input:   "{\"a\":\"x\"}\n",
			wantOut: "\"x\"\n",
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			compiled := compileForTest(t, tc.expr)
			var out, errOut bytes.Buffer
			code := processJSONL("stop", strings.NewReader(tc.input), &out, &errOut, compiled)
			if code != 0 {
				t.Fatalf("processJSONL returned %d, stderr=%q", code, errOut.String())
			}
			if out.String() != tc.wantOut {
				t.Fatalf("output = %q, want %q", out.String(), tc.wantOut)
			}
		})
	}
}

func TestJSONLEmptyAndWhitespaceInput(t *testing.T) {
	cases := []struct {
		name  string
		input string
	}{
		{"empty input", ""},
		{"blank lines only", "\n\n  \n"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			compiled := compileForTest(t, "@")
			var out bytes.Buffer
			code := processJSONL("stop", strings.NewReader(tc.input), &out, io.Discard, compiled)
			if code != 0 {
				t.Fatalf("processJSONL returned %d, want 0", code)
			}
			if out.Len() != 0 {
				t.Fatalf("expected no output, got %q", out.String())
			}
		})
	}
}

func TestJSONLBadJSONFailsWithLineNumber(t *testing.T) {
	compiled := compileForTest(t, "@")
	input := "{\"a\":1}\n\nnot-json\n{\"a\":3}\n"
	var out, errOut bytes.Buffer
	code := processJSONL("stop", strings.NewReader(input), &out, &errOut, compiled)
	if code != 2 {
		t.Fatalf("processJSONL returned %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "line 3") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "line 3")
	}
	if out.String() != "{\"a\":1}\n" {
		t.Fatalf("output = %q, want only records before the bad line", out.String())
	}
}

func TestJSONLEvaluationErrorFailsWithLineNumber(t *testing.T) {
	compiled := compileForTest(t, "sort(@)")
	input := "{\"a\":1}\n[3,2,1]\n"
	var out, errOut bytes.Buffer
	code := processJSONL("stop", strings.NewReader(input), &out, &errOut, compiled)
	if code != 2 {
		t.Fatalf("processJSONL returned %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "line 1")
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
}

// countingReader records how many times Read is invoked.
type countingReader struct {
	reads int
}

func (r *countingReader) Read([]byte) (int, error) {
	r.reads++
	return 0, io.EOF
}

func TestJSONLInvalidExpressionFailsBeforeReading(t *testing.T) {
	var out, errOut bytes.Buffer
	r := &countingReader{}
	code := runJSONLFrom("foo[", "stop", r, &out, &errOut)
	if code == 0 {
		t.Fatal("expected non-zero exit code for invalid expression")
	}
	if r.reads != 0 {
		t.Fatalf("input was read %d times before failing; expression must compile first", r.reads)
	}
	if out.Len() != 0 {
		t.Fatalf("expected no output, got %q", out.String())
	}
	if errOut.Len() == 0 {
		t.Fatal("expected an error message on stderr")
	}
}

func TestJSONLStreamsEachRecordImmediately(t *testing.T) {
	inR, inW := io.Pipe()
	outR, outW := io.Pipe()

	go func() {
		runJSONLFrom("@", "stop", inR, outW, io.Discard)
		outW.Close()
	}()

	if _, err := inW.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatalf("write first line: %v", err)
	}

	lineCh := make(chan string, 1)
	go func() {
		br := bufio.NewReader(outR)
		line, _ := br.ReadString('\n')
		lineCh <- line
	}()

	select {
	case line := <-lineCh:
		if line != "{\"a\":1}\n" {
			t.Fatalf("first line = %q, want %q", line, "{\"a\":1}\n")
		}
	case <-time.After(3 * time.Second):
		t.Fatal("no output emitted before EOF; implementation is not streaming")
	}

	if _, err := inW.Write([]byte("{\"a\":2}\n")); err != nil {
		t.Fatalf("write second line: %v", err)
	}
	inW.Close()

	rest, err := io.ReadAll(outR)
	if err != nil {
		t.Fatalf("read remaining output: %v", err)
	}
	if string(rest) != "{\"a\":2}\n" {
		t.Fatalf("remaining output = %q, want %q", string(rest), "{\"a\":2}\n")
	}
}

func TestJSONLReaderAndFileSourcesEquivalent(t *testing.T) {
	content := "{\"a\":1}\n{\"a\":2}\n"
	compiled := compileForTest(t, "@")

	var fromReader, fromFile bytes.Buffer
	if code := processJSONL("stop", strings.NewReader(content), &fromReader, io.Discard, compiled); code != 0 {
		t.Fatalf("reader source returned %d", code)
	}

	tmp, err := os.CreateTemp(t.TempDir(), "input-*.jsonl")
	if err != nil {
		t.Fatalf("create temp file: %v", err)
	}
	if _, err := tmp.WriteString(content); err != nil {
		t.Fatalf("write temp file: %v", err)
	}
	if _, err := tmp.Seek(0, io.SeekStart); err != nil {
		t.Fatalf("seek temp file: %v", err)
	}
	defer tmp.Close()

	if code := processJSONL("stop", tmp, &fromFile, io.Discard, compiled); code != 0 {
		t.Fatalf("file source returned %d", code)
	}

	if fromReader.String() != fromFile.String() {
		t.Fatalf("reader output = %q, file output = %q", fromReader.String(), fromFile.String())
	}
}

func TestValidateOnError(t *testing.T) {
	cases := []struct {
		name    string
		value   string
		want    int
		wantErr bool
	}{
		{"stop", "stop", 0, false},
		{"skip", "skip", 0, false},
		{"empty", "", 1, true},
		{"invalid", "foo", 1, true},
		{"uppercase", "STOP", 1, true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var errOut bytes.Buffer
			code := validateOnError(tc.value, &errOut)
			if code != tc.want {
				t.Fatalf("validateOnError(%q) = %d, want %d", tc.value, code, tc.want)
			}
			if tc.wantErr && !strings.Contains(errOut.String(), "on-error") {
				t.Fatalf("stderr = %q, want it to mention --on-error", errOut.String())
			}
			if !tc.wantErr && errOut.Len() != 0 {
				t.Fatalf("stderr = %q, want empty", errOut.String())
			}
		})
	}
}

func TestJSONLStopReportsLineNumberForRecordErrors(t *testing.T) {
	cases := []struct {
		name     string
		expr     string
		input    string
		wantOut  string
		wantLine string
	}{
		{
			name:     "bad JSON",
			expr:     "@",
			input:    "{\"a\":1}\n\nnot-json\n",
			wantOut:  "{\"a\":1}\n",
			wantLine: "line 3",
		},
		{
			name:     "multiple JSON values on one line",
			expr:     "@",
			input:    "{\"a\":1}\n\n{\"b\":2} {\"c\":3}\n",
			wantOut:  "{\"a\":1}\n",
			wantLine: "line 3",
		},
		{
			name:     "trailing garbage",
			expr:     "@",
			input:    "{\"a\":1}\n\n{\"b\":2} xyz\n",
			wantOut:  "{\"a\":1}\n",
			wantLine: "line 3",
		},
		{
			name:     "single evaluation error",
			expr:     "sort(@)",
			input:    "[]\n\n\"x\"\n",
			wantOut:  "[]\n",
			wantLine: "line 3",
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			compiled := compileForTest(t, tc.expr)
			var out, errOut bytes.Buffer
			code := processJSONL("stop", strings.NewReader(tc.input), &out, &errOut, compiled)
			if code != 2 {
				t.Fatalf("processJSONL returned %d, want 2; stderr=%q", code, errOut.String())
			}
			if !strings.Contains(errOut.String(), tc.wantLine) {
				t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), tc.wantLine)
			}
			if out.String() != tc.wantOut {
				t.Fatalf("output = %q, want %q", out.String(), tc.wantOut)
			}
		})
	}
}

func TestJSONLStopStopsAtFirstErrorAndPreservesOutput(t *testing.T) {
	compiled := compileForTest(t, "@")
	input := "{\"a\":1}\n{\"a\":2}\nnot-json\n{\"a\":4}\n"
	var out, errOut bytes.Buffer
	code := processJSONL("stop", strings.NewReader(input), &out, &errOut, compiled)
	if code != 2 {
		t.Fatalf("processJSONL returned %d, want 2", code)
	}
	if out.String() != "{\"a\":1}\n{\"a\":2}\n" {
		t.Fatalf("output = %q, want records before the first error only", out.String())
	}
	if !strings.Contains(errOut.String(), "line 3") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "line 3")
	}
}

func TestJSONLSkipSkipsAndContinuesReturningTwo(t *testing.T) {
	compiled := compileForTest(t, "@")
	input := "{\"a\":1}\n\nnot-json\n{\"a\":3}\n"
	var out, errOut bytes.Buffer
	code := processJSONL("skip", strings.NewReader(input), &out, &errOut, compiled)
	if code != 2 {
		t.Fatalf("processJSONL returned %d, want 2", code)
	}
	if out.String() != "{\"a\":1}\n{\"a\":3}\n" {
		t.Fatalf("output = %q, want valid records around the skipped one", out.String())
	}
	if !strings.Contains(errOut.String(), "line 3") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "line 3")
	}
}

func TestJSONLSkipMultipleErrorsStillExitsTwo(t *testing.T) {
	compiled := compileForTest(t, "@")
	input := "{\"a\":1}\nnot-json\n{\"a\":2}\nbad\n{\"a\":3}\n"
	var out, errOut bytes.Buffer
	code := processJSONL("skip", strings.NewReader(input), &out, &errOut, compiled)
	if code != 2 {
		t.Fatalf("processJSONL returned %d, want 2", code)
	}
	if out.String() != "{\"a\":1}\n{\"a\":2}\n{\"a\":3}\n" {
		t.Fatalf("output = %q, want all valid records", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "line 4") {
		t.Fatalf("stderr = %q, want it to contain line 2 and line 4", errOut.String())
	}
}

func TestJSONLSkipAllValidExitsZero(t *testing.T) {
	compiled := compileForTest(t, "@")
	input := "{\"a\":1}\n{\"a\":2}\n"
	var out, errOut bytes.Buffer
	code := processJSONL("skip", strings.NewReader(input), &out, &errOut, compiled)
	if code != 0 {
		t.Fatalf("processJSONL returned %d, want 0", code)
	}
	if out.String() != "{\"a\":1}\n{\"a\":2}\n" {
		t.Fatalf("output = %q, want %q", out.String(), "{\"a\":1}\n{\"a\":2}\n")
	}
}

// errAfterDataReader returns its data on the first Read and a fixed error on
// every subsequent Read, simulating a stream that fails partway through.
type errAfterDataReader struct {
	data []byte
	err  error
	done bool
}

func (r *errAfterDataReader) Read(p []byte) (int, error) {
	if !r.done {
		r.done = true
		return copy(p, r.data), nil
	}
	return 0, r.err
}

func TestJSONLStreamReadErrorExitsThree(t *testing.T) {
	compiled := compileForTest(t, "@")
	r := &errAfterDataReader{data: []byte("{\"a\":1}\n"), err: errors.New("read boom")}
	var out, errOut bytes.Buffer
	code := processJSONL("skip", r, &out, &errOut, compiled)
	if code != 3 {
		t.Fatalf("processJSONL returned %d, want 3", code)
	}
	if out.String() != "{\"a\":1}\n" {
		t.Fatalf("output = %q, want the record read before the failure", out.String())
	}
	if !strings.Contains(errOut.String(), "read boom") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "read boom")
	}
}

type failingWriter struct{}

func (failingWriter) Write([]byte) (int, error) {
	return 0, errors.New("write boom")
}

func TestJSONLStreamWriteErrorExitsThree(t *testing.T) {
	compiled := compileForTest(t, "@")
	var errOut bytes.Buffer
	code := processJSONL("skip", strings.NewReader("{\"a\":1}\n{\"a\":2}\n"), failingWriter{}, &errOut, compiled)
	if code != 3 {
		t.Fatalf("processJSONL returned %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "write boom") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "write boom")
	}
}

type flushFailingWriter struct {
	bytes.Buffer
}

func (w *flushFailingWriter) Flush() error {
	return errors.New("flush boom")
}

func TestJSONLFlushErrorExitsThree(t *testing.T) {
	compiled := compileForTest(t, "@")
	out := &flushFailingWriter{}
	var errOut bytes.Buffer
	code := processJSONL("stop", strings.NewReader("{\"a\":1}\n"), out, &errOut, compiled)
	if code != 3 {
		t.Fatalf("processJSONL returned %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "flush boom") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "flush boom")
	}
}
