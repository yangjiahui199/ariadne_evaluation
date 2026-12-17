package main

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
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
			code := processJSONL("stop", strings.NewReader(tc.input), &out, &errOut, compiled, maxRecordBytesDefault)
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
			code := processJSONL("stop", strings.NewReader(tc.input), &out, io.Discard, compiled, maxRecordBytesDefault)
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
	code := processJSONL("stop", strings.NewReader(input), &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("stop", strings.NewReader(input), &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := runJSONLFrom("foo[", "stop", maxRecordBytesDefault, r, &out, &errOut)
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
		runJSONLFrom("@", "stop", maxRecordBytesDefault, inR, outW, io.Discard)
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
	if code := processJSONL("stop", strings.NewReader(content), &fromReader, io.Discard, compiled, maxRecordBytesDefault); code != 0 {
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

	if code := processJSONL("stop", tmp, &fromFile, io.Discard, compiled, maxRecordBytesDefault); code != 0 {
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

func TestResolveQueryAlias(t *testing.T) {
	cases := []struct {
		name    string
		alias   string
		want    string
		wantErr bool
	}{
		{"alias_k037", "alias_k037", "record.payload.f_7c63307562bc291e9770d2643d3e8dbc", false},
		{"alias_k081", "alias_k081", "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0", false},
		{"alias_k109", "alias_k109", "record.payload.f_969998fa68ffb5e4c030958b7bf68743", false},
		{"unknown alias_k001", "alias_k001", "", true},
		{"unknown alias_k038", "alias_k038", "", true},
		{"unknown alias_k082", "alias_k082", "", true},
		{"unknown name", "foo", "", true},
		{"empty", "", "", true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var errOut bytes.Buffer
			got, code := resolveQueryAlias(tc.alias, &errOut)
			if tc.wantErr {
				if code != 1 {
					t.Fatalf("resolveQueryAlias(%q) = code %d, want 1", tc.alias, code)
				}
				if got != "" {
					t.Fatalf("resolveQueryAlias(%q) = %q, want empty", tc.alias, got)
				}
				if !strings.Contains(errOut.String(), "query-alias") {
					t.Fatalf("stderr = %q, want it to mention --query-alias", errOut.String())
				}
			} else {
				if code != 0 {
					t.Fatalf("resolveQueryAlias(%q) = code %d, stderr=%q", tc.alias, code, errOut.String())
				}
				if got != tc.want {
					t.Fatalf("resolveQueryAlias(%q) = %q, want %q", tc.alias, got, tc.want)
				}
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
			code := processJSONL("stop", strings.NewReader(tc.input), &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("stop", strings.NewReader(input), &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("skip", strings.NewReader(input), &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("skip", strings.NewReader(input), &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("skip", strings.NewReader(input), &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("skip", r, &out, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("skip", strings.NewReader("{\"a\":1}\n{\"a\":2}\n"), failingWriter{}, &errOut, compiled, maxRecordBytesDefault)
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
	code := processJSONL("stop", strings.NewReader("{\"a\":1}\n"), out, &errOut, compiled, maxRecordBytesDefault)
	if code != 3 {
		t.Fatalf("processJSONL returned %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "flush boom") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "flush boom")
	}
}

func TestValidateMaxRecordBytes(t *testing.T) {
	cases := []struct {
		name    string
		value   string
		want    int
		wantErr bool
	}{
		{"lower bound", "1", 1, false},
		{"default", "1048576", 1048576, false},
		{"upper bound", "67108864", 67108864, false},
		{"zero", "0", 0, true},
		{"negative", "-5", 0, true},
		{"above max", "67108865", 0, true},
		{"non-integer", "abc", 0, true},
		{"empty", "", 0, true},
		{"float", "1.5", 0, true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var errOut bytes.Buffer
			got, code := validateMaxRecordBytes(tc.value, &errOut)
			if code == 0 && tc.wantErr {
				t.Fatalf("validateMaxRecordBytes(%q) succeeded, want error", tc.value)
			}
			if code != 0 && !tc.wantErr {
				t.Fatalf("validateMaxRecordBytes(%q) returned code %d, stderr=%q", tc.value, code, errOut.String())
			}
			if !tc.wantErr && got != tc.want {
				t.Fatalf("validateMaxRecordBytes(%q) = %d, want %d", tc.value, got, tc.want)
			}
			if tc.wantErr && !strings.Contains(errOut.String(), "max-record-bytes") {
				t.Fatalf("stderr = %q, want it to mention --max-record-bytes", errOut.String())
			}
		})
	}
}

func TestValidateLegacyJSONLFlags(t *testing.T) {
	app := cli.NewApp()
	app.Flags = []cli.Flag{
		cli.BoolFlag{Name: "jsonl"},
		cli.StringFlag{Name: "on-error", Value: "stop"},
		cli.StringFlag{Name: "max-record-bytes", Value: "1048576"},
		cli.StringFlag{Name: "query-alias"},
	}
	newCtx := func(setFlags map[string]string) *cli.Context {
		set := flag.NewFlagSet("test", flag.ContinueOnError)
		for _, f := range app.Flags {
			f.Apply(set)
		}
		for name, val := range setFlags {
			if err := set.Set(name, val); err != nil {
				t.Fatalf("set %s: %v", name, err)
			}
		}
		return cli.NewContext(app, set, nil)
	}

	cases := []struct {
		name     string
		setFlags map[string]string
		want     int
	}{
		{"no JSONL-only flags", nil, 0},
		{"explicit on-error", map[string]string{"on-error": "stop"}, 1},
		{"explicit max-record-bytes", map[string]string{"max-record-bytes": "1048576"}, 1},
		{"both explicit", map[string]string{"on-error": "skip", "max-record-bytes": "1"}, 1},
		{"explicit query-alias", map[string]string{"query-alias": "alias_k037"}, 1},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var errOut bytes.Buffer
			code := validateLegacyJSONLFlags(newCtx(tc.setFlags), &errOut)
			if code != tc.want {
				t.Fatalf("validateLegacyJSONLFlags returned %d, want %d; stderr=%q", code, tc.want, errOut.String())
			}
			if tc.want != 0 && errOut.Len() == 0 {
				t.Fatal("expected an error message on stderr")
			}
		})
	}
}

func TestValidateJSONLUsage(t *testing.T) {
	app := cli.NewApp()
	app.Flags = []cli.Flag{
		cli.BoolFlag{Name: "jsonl"},
		cli.BoolFlag{Name: "ast"},
		cli.BoolFlag{Name: "unquoted"},
		cli.StringFlag{Name: "expr-file"},
		cli.StringFlag{Name: "query-alias"},
	}
	newCtx := func(setFlags map[string]string, args ...string) *cli.Context {
		set := flag.NewFlagSet("test", flag.ContinueOnError)
		for _, f := range app.Flags {
			f.Apply(set)
		}
		for name, val := range setFlags {
			if err := set.Set(name, val); err != nil {
				t.Fatalf("set %s: %v", name, err)
			}
		}
		if err := set.Parse(args); err != nil {
			t.Fatalf("parse args %v: %v", args, err)
		}
		return cli.NewContext(app, set, nil)
	}

	cases := []struct {
		name     string
		setFlags map[string]string
		args     []string
		want     int
		wantMsg  string
	}{
		{"ast conflicts", map[string]string{"ast": "true"}, nil, 1, "--ast"},
		{"unquoted conflicts", map[string]string{"unquoted": "true"}, nil, 1, "--unquoted"},
		{"both expression entries", map[string]string{"expr-file": "x"}, []string{"pos"}, 1, "expr-file"},
		{"no conflicts", nil, nil, 0, ""},
		{"positional only is fine", nil, []string{"pos"}, 0, ""},
		{"expr-file only is fine", map[string]string{"expr-file": "x"}, nil, 0, ""},
		{"unquoted false is fine", map[string]string{"unquoted": "false"}, nil, 0, ""},
		{"query-alias known is fine", map[string]string{"query-alias": "alias_k037"}, nil, 0, ""},
		{"query-alias unknown", map[string]string{"query-alias": "alias_k001"}, nil, 1, "query-alias"},
		{"query-alias empty", map[string]string{"query-alias": ""}, nil, 1, "query-alias"},
		{"query-alias with positional", map[string]string{"query-alias": "alias_k037"}, []string{"pos"}, 1, "query-alias"},
		{"query-alias with expr-file", map[string]string{"query-alias": "alias_k037", "expr-file": "x"}, nil, 1, "query-alias"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var errOut bytes.Buffer
			code := validateJSONLUsage(newCtx(tc.setFlags, tc.args...), &errOut)
			if code != tc.want {
				t.Fatalf("validateJSONLUsage returned %d, want %d; stderr=%q", code, tc.want, errOut.String())
			}
			if tc.want != 0 && !strings.Contains(errOut.String(), tc.wantMsg) {
				t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), tc.wantMsg)
			}
			if tc.want == 0 && errOut.Len() != 0 {
				t.Fatalf("stderr = %q, want empty", errOut.String())
			}
		})
	}
}

// jsonStringOf builds a JSON string value whose encoded byte length is exactly
// n bytes (for n >= 2): two quote bytes plus n-2 content bytes.
func jsonStringOf(n int) string {
	return "\"" + strings.Repeat("a", n-2) + "\""
}

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	compiled := compileForTest(t, "@")
	cases := []struct {
		name    string
		max     int
		input   string
		want    int
		wantOut string
	}{
		{
			name:    "length N is allowed",
			max:     5,
			input:   jsonStringOf(5) + "\n",
			want:    0,
			wantOut: jsonStringOf(5) + "\n",
		},
		{
			name:  "length N+1 is a record error",
			max:   5,
			input: jsonStringOf(6) + "\n",
			want:  2,
		},
		{
			name:    "multibyte counts bytes not runes (N bytes allowed)",
			max:     4,
			input:   "\"\u00e9\"\n", // "é" is 2 UTF-8 bytes: 4 bytes total
			want:    0,
			wantOut: "\"\u00e9\"\n",
		},
		{
			name:  "multibyte N+1 bytes is a record error",
			max:   3,
			input: "\"\u00e9\"\n",
			want:  2,
		},
		{
			name:    "lower bound max=1 allows 1 byte record",
			max:     1,
			input:   "1\n",
			want:    0,
			wantOut: "1\n",
		},
		{
			name:  "lower bound max=1 rejects 2 byte record",
			max:   1,
			input: "12\n",
			want:  2,
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var out, errOut bytes.Buffer
			code := processJSONL("stop", strings.NewReader(tc.input), &out, &errOut, compiled, tc.max)
			if code != tc.want {
				t.Fatalf("processJSONL returned %d, want %d; stderr=%q", code, tc.want, errOut.String())
			}
			if out.String() != tc.wantOut {
				t.Fatalf("output = %q, want %q", out.String(), tc.wantOut)
			}
			if tc.want == 2 && !strings.Contains(errOut.String(), "line 1") {
				t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "line 1")
			}
		})
	}
}

func TestJSONLMaxRecordBytesCRLF(t *testing.T) {
	compiled := compileForTest(t, "@")
	// "abc" is 5 bytes; the CRLF terminator must not count toward the length.
	var out, errOut bytes.Buffer
	code := processJSONL("stop", strings.NewReader("\"abc\"\r\n"), &out, &errOut, compiled, 5)
	if code != 0 {
		t.Fatalf("processJSONL returned %d, want 0; stderr=%q", code, errOut.String())
	}
	if out.String() != "\"abc\"\n" {
		t.Fatalf("output = %q, want %q", out.String(), "\"abc\"\n")
	}

	out.Reset()
	errOut.Reset()
	code = processJSONL("stop", strings.NewReader("\"abc\"\r\n"), &out, &errOut, compiled, 4)
	if code != 2 {
		t.Fatalf("processJSONL returned %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "line 1")
	}
}

func TestJSONLMaxRecordBytesBlankLine(t *testing.T) {
	compiled := compileForTest(t, "@")
	// A blank line within the limit is skipped silently; a whitespace-only line
	// that exceeds the limit is a record error (blank lines are length-checked
	// first).
	var out, errOut bytes.Buffer
	code := processJSONL("stop", strings.NewReader("1\n   \n2\n"), &out, &errOut, compiled, 3)
	if code != 0 {
		t.Fatalf("within-limit blank line: returned %d, want 0; stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("output = %q, want %q", out.String(), "1\n2\n")
	}

	out.Reset()
	errOut.Reset()
	code = processJSONL("stop", strings.NewReader("1\n   \n2\n"), &out, &errOut, compiled, 2)
	if code != 2 {
		t.Fatalf("overlong blank line: returned %d, want 2", code)
	}
	if out.String() != "1\n" {
		t.Fatalf("output = %q, want only the record before the blank line", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q, want it to contain %q", errOut.String(), "line 2")
	}
}

func TestJSONLMaxRecordBytesStopAndSkipRecovery(t *testing.T) {
	compiled := compileForTest(t, "@")
	input := "1\n" + jsonStringOf(6) + "\n2\n" // overlong middle record, max=5

	var out, errOut bytes.Buffer
	code := processJSONL("stop", strings.NewReader(input), &out, &errOut, compiled, 5)
	if code != 2 {
		t.Fatalf("stop: returned %d, want 2; stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("stop output = %q, want records before the overlong line only", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stop stderr = %q, want it to contain %q", errOut.String(), "line 2")
	}

	out.Reset()
	errOut.Reset()
	code = processJSONL("skip", strings.NewReader(input), &out, &errOut, compiled, 5)
	if code != 2 {
		t.Fatalf("skip: returned %d, want 2; stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("skip output = %q, want the overlong record dropped and next record emitted", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("skip stderr = %q, want it to contain %q", errOut.String(), "line 2")
	}
}

func TestReadRecordLineDoesNotAccumulateOverlongRecord(t *testing.T) {
	// A 100000-byte record with max=10 must be reported overlong while retaining
	// at most max+1 bytes, and the following record must still be readable.
	r := bufio.NewReaderSize(strings.NewReader(strings.Repeat("x", 100000)+"\nnext\n"), 64*1024)

	line, overlong, err := readRecordLine(r, 10)
	if err != nil {
		t.Fatalf("readRecordLine returned error %v", err)
	}
	if !overlong {
		t.Fatal("readRecordLine did not report the record as overlong")
	}
	if len(line) != 11 {
		t.Fatalf("overlong line retained %d bytes, want max+1 = 11", len(line))
	}

	next, overlong, err := readRecordLine(r, 10)
	if err != nil {
		t.Fatalf("readRecordLine(next) returned error %v", err)
	}
	if overlong {
		t.Fatal("next record unexpectedly overlong")
	}
	if string(next) != "next" {
		t.Fatalf("next record = %q, want %q", string(next), "next")
	}
}

func TestTrimLineTerminator(t *testing.T) {
	cases := []struct {
		name string
		in   string
		want string
	}{
		{"LF", "abc\n", "abc"},
		{"CRLF", "abc\r\n", "abc"},
		{"no terminator", "abc", "abc"},
		{"empty", "", ""},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := string(trimLineTerminator([]byte(tc.in))); got != tc.want {
				t.Fatalf("trimLineTerminator(%q) = %q, want %q", tc.in, got, tc.want)
			}
		})
	}
}

// buildJP builds the production jp binary into a fresh temp directory and
// returns its path. Go tests run with their working directory set to the
// package source directory, so "go build ." compiles the main package only
// (test files are not linked into the resulting binary).
func buildJP(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("go build -o %s . failed: %v\n%s", bin, err, out)
	}
	return bin
}

// jpProc wraps a live jp subprocess with its stdin/stdout pipes and captured
// stderr. It is used by the end-to-end tests to drive the real CLI over pipes.
type jpProc struct {
	t      *testing.T
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	stdout io.ReadCloser
	stderr *bytes.Buffer
	waited bool
}

// startJP starts a real jp subprocess with the given arguments and registers a
// cleanup that kills it if the test exits before the process finished normally.
func startJP(t *testing.T, bin string, args ...string) *jpProc {
	return startJPWithEnv(t, bin, nil, args...)
}

// startJPWithEnv is startJP with an optional list of extra environment
// variables (in KEY=VALUE form) applied to the subprocess.
func startJPWithEnv(t *testing.T, bin string, env []string, args ...string) *jpProc {
	t.Helper()
	cmd := exec.Command(bin, args...)
	if env != nil {
		cmd.Env = append(os.Environ(), env...)
	}
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("StdinPipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("StdoutPipe: %v", err)
	}
	stderr := &bytes.Buffer{}
	cmd.Stderr = stderr
	if err := cmd.Start(); err != nil {
		t.Fatalf("start jp: %v", err)
	}
	p := &jpProc{t: t, cmd: cmd, stdin: stdin, stdout: stdout, stderr: stderr}
	t.Cleanup(func() {
		if !p.waited {
			_ = p.cmd.Process.Kill()
			_ = p.cmd.Wait()
		}
	})
	return p
}

// finish closes stdin, drains the remaining stdout, and waits for the process
// to exit. It returns the process exit code and the remaining stdout bytes. A
// per-call timeout guards against a hung subprocess.
func (p *jpProc) finish() (int, []byte) {
	p.t.Helper()
	if p.stdin != nil {
		_ = p.stdin.Close()
		p.stdin = nil
	}
	type outcome struct {
		code int
		rest []byte
	}
	done := make(chan outcome, 1)
	go func() {
		rest, _ := io.ReadAll(p.stdout)
		_ = p.stdout.Close()
		err := p.cmd.Wait()
		p.waited = true
		code := 0
		if err != nil {
			code = -1
			if ee, ok := err.(*exec.ExitError); ok {
				code = ee.ExitCode()
			}
		}
		done <- outcome{code: code, rest: rest}
	}()
	select {
	case o := <-done:
		return o.code, o.rest
	case <-time.After(15 * time.Second):
		_ = p.cmd.Process.Kill()
		<-done
		p.t.Fatal("jp subprocess did not exit within timeout")
		return 0, nil
	}
}

// readLineWithTimeout reads one line from br, failing the test if no newline
// arrives within timeout. It proves output is available before stdin is closed.
func readLineWithTimeout(t *testing.T, br *bufio.Reader, timeout time.Duration) string {
	t.Helper()
	type result struct {
		line string
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		line, err := br.ReadString('\n')
		ch <- result{line: line, err: err}
	}()
	select {
	case r := <-ch:
		if r.err != nil {
			t.Fatalf("read first line: %v", r.err)
		}
		return r.line
	case <-time.After(timeout):
		t.Fatal("timed out waiting for first output; jp is not streaming before stdin closes")
		return ""
	}
}

func TestJSONLEndToEndStreamsBeforeStdinClose(t *testing.T) {
	bin := buildJP(t)
	p := startJP(t, bin, "--jsonl", "@")
	br := bufio.NewReader(p.stdout)

	// Write the first complete record but keep stdin open.
	if _, err := p.stdin.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatalf("write first record: %v", err)
	}

	// The first result must be readable now, before any further writes or
	// closing stdin. This proves streaming output does not depend on EOF.
	first := readLineWithTimeout(t, br, 5*time.Second)
	if first != "{\"a\":1}\n" {
		t.Fatalf("first output = %q, want %q", first, "{\"a\":1}\n")
	}

	// Send a second record, then close stdin and verify the remainder plus the
	// exit code.
	if _, err := p.stdin.Write([]byte("{\"a\":2}\n")); err != nil {
		t.Fatalf("write second record: %v", err)
	}
	code, rest := p.finish()
	if code != 0 {
		t.Fatalf("exit code = %d, want 0; stderr=%q", code, p.stderr.String())
	}
	if string(rest) != "{\"a\":2}\n" {
		t.Fatalf("remaining output = %q, want %q", string(rest), "{\"a\":2}\n")
	}
}

func TestJSONLEndToEndSkipOverlongLineRecovers(t *testing.T) {
	bin := buildJP(t)
	p := startJP(t, bin, "--jsonl", "--on-error=skip", "--max-record-bytes=5", "@")

	// Line 1 is a valid record, line 2 is blank (still counted toward the
	// physical line number), line 3 is overlong (8 bytes > 5), and line 4 is a
	// valid record that must still be processed after the overlong line.
	input := "1\n\n" + "\"abcdef\"\n" + "2\n"
	if _, err := p.stdin.Write([]byte(input)); err != nil {
		t.Fatalf("write input: %v", err)
	}

	code, rest := p.finish()
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr=%q", code, p.stderr.String())
	}
	if string(rest) != "1\n2\n" {
		t.Fatalf("stdout = %q, want %q", string(rest), "1\n2\n")
	}
	if !strings.Contains(p.stderr.String(), "line 3") {
		t.Fatalf("stderr = %q, want it to contain %q", p.stderr.String(), "line 3")
	}
}

// writeExprFile writes a JMESPath expression to a fresh temp file and returns
// its path.
func writeExprFile(t *testing.T, expr string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(path, []byte(expr), 0o644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	return path
}

func TestJSONLEndToEndExpressionEntries(t *testing.T) {
	bin := buildJP(t)

	// Positional expression entry.
	p := startJP(t, bin, "--jsonl", "foo")
	if _, err := p.stdin.Write([]byte("{\"foo\":\"bar\"}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	code, out := p.finish()
	if code != 0 || string(out) != "\"bar\"\n" {
		t.Fatalf("positional: code=%d out=%q stderr=%q", code, out, p.stderr.String())
	}

	// -e/--expr-file entry.
	expr := writeExprFile(t, "foo")
	p2 := startJP(t, bin, "--jsonl", "-e", expr)
	if _, err := p2.stdin.Write([]byte("{\"foo\":\"baz\"}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	code, out = p2.finish()
	if code != 0 || string(out) != "\"baz\"\n" {
		t.Fatalf("expr-file: code=%d out=%q stderr=%q", code, out, p2.stderr.String())
	}

	// Providing both entries at once is a usage error in --jsonl mode.
	p3 := startJP(t, bin, "--jsonl", "-e", expr, "foo")
	code, out = p3.finish()
	if code != 1 {
		t.Fatalf("both entries: code=%d, want 1; stderr=%q", code, p3.stderr.String())
	}
	if len(out) != 0 {
		t.Fatalf("both entries: output=%q, want empty", out)
	}
	if !strings.Contains(p3.stderr.String(), "expr-file") {
		t.Fatalf("both entries stderr=%q, want mention of expr-file", p3.stderr.String())
	}

	// Legacy mode keeps its existing priority: expr-file wins over positional.
	legacyExpr := writeExprFile(t, "a")
	p4 := startJP(t, bin, "-e", legacyExpr, "b")
	if _, err := p4.stdin.Write([]byte("{\"a\":1,\"b\":2}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	code, out = p4.finish()
	if code != 0 || string(out) != "1\n" {
		t.Fatalf("legacy both entries: code=%d out=%q stderr=%q", code, out, p4.stderr.String())
	}
}

func TestJSONLEndToEndQueryAlias(t *testing.T) {
	bin := buildJP(t)

	aliases := []struct {
		name  string
		field string
		value string
	}{
		{"alias_k037", "f_7c63307562bc291e9770d2643d3e8dbc", "val037"},
		{"alias_k081", "f_c8720bffcec25512f88bd5f401cb0ed0", "val081"},
		{"alias_k109", "f_969998fa68ffb5e4c030958b7bf68743", "val109"},
	}
	for _, a := range aliases {
		a := a
		t.Run(a.name+" resolves to exact expression", func(t *testing.T) {
			input := "{\"record\":{\"payload\":{\"" + a.field + "\":\"" + a.value + "\"}}}\n"
			p := startJP(t, bin, "--jsonl", "--query-alias", a.name)
			if _, err := p.stdin.Write([]byte(input)); err != nil {
				t.Fatalf("write: %v", err)
			}
			code, out := p.finish()
			if code != 0 {
				t.Fatalf("--query-alias %s: code=%d, stderr=%q", a.name, code, p.stderr.String())
			}
			if want := "\"" + a.value + "\"\n"; string(out) != want {
				t.Fatalf("--query-alias %s output=%q, want %q", a.name, out, want)
			}
		})
	}

	// The alias must produce byte-identical output to its equivalent positional
	// expression.
	t.Run("matches equivalent positional expression", func(t *testing.T) {
		input := "{\"record\":{\"payload\":{\"f_7c63307562bc291e9770d2643d3e8dbc\":\"x\"}}}\n"
		p1 := startJP(t, bin, "--jsonl", "--query-alias", "alias_k037")
		if _, err := p1.stdin.Write([]byte(input)); err != nil {
			t.Fatalf("write: %v", err)
		}
		code1, out1 := p1.finish()
		if code1 != 0 {
			t.Fatalf("alias: code=%d, stderr=%q", code1, p1.stderr.String())
		}

		p2 := startJP(t, bin, "--jsonl", "record.payload.f_7c63307562bc291e9770d2643d3e8dbc")
		if _, err := p2.stdin.Write([]byte(input)); err != nil {
			t.Fatalf("write: %v", err)
		}
		code2, out2 := p2.finish()
		if code2 != 0 {
			t.Fatalf("positional: code=%d, stderr=%q", code2, p2.stderr.String())
		}
		if string(out1) != string(out2) {
			t.Fatalf("alias output=%q, positional output=%q", out1, out2)
		}
	})

	// Unknown aliases (including names from the original table that are not
	// supported) and an empty value are usage errors.
	for _, name := range []string{"alias_k001", "alias_k038", "alias_k082", "foo", ""} {
		name := name
		t.Run("unknown alias "+name, func(t *testing.T) {
			p := startJP(t, bin, "--jsonl", "--query-alias="+name)
			code, out := p.finish()
			if code != 1 {
				t.Fatalf("--query-alias=%q: code=%d, want 1; stderr=%q", name, code, p.stderr.String())
			}
			if len(out) != 0 {
				t.Fatalf("--query-alias=%q: output=%q, want empty", name, out)
			}
			if !strings.Contains(p.stderr.String(), "query-alias") {
				t.Fatalf("--query-alias=%q stderr=%q, want mention of --query-alias", name, p.stderr.String())
			}
		})
	}

	// --query-alias is mutually exclusive with a positional expression and with
	// -e/--expr-file.
	t.Run("mutually exclusive with positional", func(t *testing.T) {
		p := startJP(t, bin, "--jsonl", "--query-alias", "alias_k037", "record.payload")
		code, _ := p.finish()
		if code != 1 || !strings.Contains(p.stderr.String(), "query-alias") {
			t.Fatalf("query-alias+positional: code=%d, stderr=%q", code, p.stderr.String())
		}
	})

	t.Run("mutually exclusive with expr-file", func(t *testing.T) {
		expr := writeExprFile(t, "record.payload")
		p := startJP(t, bin, "--jsonl", "--query-alias", "alias_k037", "-e", expr)
		code, _ := p.finish()
		if code != 1 || !strings.Contains(p.stderr.String(), "query-alias") {
			t.Fatalf("query-alias+expr-file: code=%d, stderr=%q", code, p.stderr.String())
		}
	})

	// Legacy (non --jsonl) mode rejects --query-alias.
	t.Run("legacy mode rejects", func(t *testing.T) {
		p := startJP(t, bin, "--query-alias", "alias_k037", "@")
		code, _ := p.finish()
		if code != 1 || !strings.Contains(p.stderr.String(), "query-alias") {
			t.Fatalf("legacy query-alias: code=%d, stderr=%q", code, p.stderr.String())
		}
	})
}

func TestJSONLEndToEndSyntaxErrorExitsOne(t *testing.T) {
	bin := buildJP(t)
	for _, mode := range [][]string{{"--jsonl"}, {}} {
		args := append(append([]string{}, mode...), "foo[")
		p := startJP(t, bin, args...)
		code, out := p.finish()
		if code != 1 {
			t.Fatalf("args %v: code=%d, want 1; stderr=%q", args, code, p.stderr.String())
		}
		if len(out) != 0 {
			t.Fatalf("args %v: output=%q, want empty", args, out)
		}
		if p.stderr.Len() == 0 {
			t.Fatalf("args %v: expected a syntax error on stderr", args)
		}
	}
}

func TestJSONLEndToEndJSONLUsageErrors(t *testing.T) {
	bin := buildJP(t)

	// --ast + --jsonl is a usage error.
	p := startJP(t, bin, "--jsonl", "--ast", "@")
	code, _ := p.finish()
	if code != 1 || !strings.Contains(p.stderr.String(), "--ast") {
		t.Fatalf("--ast+--jsonl: code=%d stderr=%q", code, p.stderr.String())
	}

	// An actually-enabled --unquoted + --jsonl is a usage error.
	p2 := startJP(t, bin, "--jsonl", "-u", "@")
	code, _ = p2.finish()
	if code != 1 || !strings.Contains(p2.stderr.String(), "--unquoted") {
		t.Fatalf("--unquoted+--jsonl: code=%d stderr=%q", code, p2.stderr.String())
	}

	// JP_UNQUOTED=true also enables --unquoted for --jsonl.
	p3 := startJPWithEnv(t, bin, []string{"JP_UNQUOTED=true"}, "--jsonl", "@")
	code, _ = p3.finish()
	if code != 1 || !strings.Contains(p3.stderr.String(), "--unquoted") {
		t.Fatalf("JP_UNQUOTED+--jsonl: code=%d stderr=%q", code, p3.stderr.String())
	}

	// --unquoted=false is not enabled and must not fail for that reason.
	p4 := startJP(t, bin, "--jsonl", "--unquoted=false", "@")
	if _, err := p4.stdin.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatalf("write: %v", err)
	}
	code, out := p4.finish()
	if code != 0 || string(out) != "{\"a\":1}\n" {
		t.Fatalf("--unquoted=false: code=%d out=%q stderr=%q", code, out, p4.stderr.String())
	}

	// Legacy --ast still prints the AST and exits 0.
	p5 := startJP(t, bin, "--ast", "foo")
	code, out = p5.finish()
	if code != 0 {
		t.Fatalf("legacy --ast: code=%d, want 0; stderr=%q", code, p5.stderr.String())
	}
	if !strings.Contains(string(out), "ASTField") {
		t.Fatalf("legacy --ast output=%q, want it to contain ASTField", out)
	}
}
