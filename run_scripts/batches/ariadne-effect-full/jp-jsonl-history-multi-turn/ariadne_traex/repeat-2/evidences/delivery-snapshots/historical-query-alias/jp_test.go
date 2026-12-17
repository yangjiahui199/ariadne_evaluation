package main

import (
	"bytes"
	"errors"
	"flag"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

func mustCompile(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	return compiled
}

// runJSONLTest runs runJSONLStream against an in-memory input and returns the
// produced output, exit code and captured stderr.
func runJSONLTest(t *testing.T, onError, expr, input string, maxRecordBytes int) (out string, rc int, errText string) {
	t.Helper()
	compiled := mustCompile(t, expr)
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()
	var outBuf bytes.Buffer
	rc = runJSONLStream(strings.NewReader(input), compiled, &outBuf, onError, maxRecordBytes)
	return outBuf.String(), rc, errBuf.String()
}

func TestJSONLPreservesOrderAndCompactOutput(t *testing.T) {
	input := "{\"a\": 1}\n{\"a\": 2}\n{\"a\": 3}\n"
	compiled := mustCompile(t, "a")
	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out, "stop", defaultMaxRecordBytes)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	want := "1\n2\n3\n"
	if out.String() != want {
		t.Fatalf("out = %q, want %q", out.String(), want)
	}
}

func TestJSONLOutputsNullValues(t *testing.T) {
	compiled := mustCompile(t, "a")

	// A JSON null value, a missing key, and a null input record all render as
	// the compact JSON literal "null".
	input := "{\"a\": null}\n{\"b\": 1}\nnull\n"
	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out, "stop", defaultMaxRecordBytes)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	// The third record is null, so evaluating "a" against it yields null too.
	want := "null\nnull\nnull\n"
	if out.String() != want {
		t.Fatalf("out = %q, want %q", out.String(), want)
	}
}

func TestJSONLIdentityOnNullRecord(t *testing.T) {
	compiled := mustCompile(t, "@")
	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader("null\n"), compiled, &out, "stop", defaultMaxRecordBytes)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if out.String() != "null\n" {
		t.Fatalf("out = %q, want %q", out.String(), "null\n")
	}
}

func TestJSONLSkipsBlankLines(t *testing.T) {
	input := "{\"a\":1}\n\n  \n{\"a\":2}\n"
	compiled := mustCompile(t, "a")
	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out, "stop", defaultMaxRecordBytes)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	want := "1\n2\n"
	if out.String() != want {
		t.Fatalf("out = %q, want %q", out.String(), want)
	}
}

func TestJSONLBlankLineCountsTowardPhysicalLineNumber(t *testing.T) {
	out, rc, errText := runJSONLTest(t, "stop", "a", "{\"a\":1}\n\n{not json}\n", defaultMaxRecordBytes)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if !strings.Contains(errText, "line 3") {
		t.Fatalf("stderr = %q, want it to mention line 3", errText)
	}
	// The first record must already have been emitted before the error stopped
	// processing, proving streaming output.
	if out != "1\n" {
		t.Fatalf("out = %q, want %q", out, "1\n")
	}
}

func TestJSONLHandlesLFCRLFAndNoTrailingNewline(t *testing.T) {
	input := "{\"a\":1}\n{\"a\":2}\r\n{\"a\":3}"
	compiled := mustCompile(t, "a")
	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out, "stop", defaultMaxRecordBytes)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	want := "1\n2\n3\n"
	if out.String() != want {
		t.Fatalf("out = %q, want %q", out.String(), want)
	}
}

func TestJSONLEmptyInputProducesNoOutputAndExitZero(t *testing.T) {
	for _, input := range []string{"", "\n", "\n\n\n"} {
		compiled := mustCompile(t, "a")
		var out bytes.Buffer
		rc := runJSONLStream(strings.NewReader(input), compiled, &out, "stop", defaultMaxRecordBytes)
		if rc != 0 {
			t.Fatalf("input %q: rc = %d, want 0", input, rc)
		}
		if out.String() != "" {
			t.Fatalf("input %q: out = %q, want empty", input, out.String())
		}
	}
}

func TestJSONLBadJSONStopsWithNonZeroExit(t *testing.T) {
	out, rc, errText := runJSONLTest(t, "stop", "a", "{not json}\n{\"a\":2}\n", defaultMaxRecordBytes)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errText)
	}
	// Processing stops at the first bad record, so nothing is emitted.
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
}

func TestJSONLSyntaxErrorReportedBeforeReadingInput(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl"})
	rc := runJSONL(ctx, "bax[expre]ssion", "stop", defaultMaxRecordBytes)
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if errBuf.String() == "" {
		t.Fatalf("expected a syntax error on stderr, got nothing")
	}
}

// --- on-error semantics ---

func TestJSONLOnErrorStopPreservesPriorOutput(t *testing.T) {
	out, rc, errText := runJSONLTest(t, "stop", "a", "{\"a\":1}\n\n{\"a\":2}\n{bad}\n", defaultMaxRecordBytes)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "1\n2\n" {
		t.Fatalf("out = %q, want %q", out, "1\n2\n")
	}
	if !strings.Contains(errText, "line 4") {
		t.Fatalf("stderr = %q, want it to mention line 4", errText)
	}
}

func TestJSONLOnErrorSkipContinuesAndExits2(t *testing.T) {
	out, rc, errText := runJSONLTest(t, "skip", "a", "{\"a\":1}\n{bad}\n{\"a\":3}\n", defaultMaxRecordBytes)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "1\n3\n" {
		t.Fatalf("out = %q, want %q", out, "1\n3\n")
	}
	if !strings.Contains(errText, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errText)
	}
}

func TestJSONLOnErrorSkipWithNoErrorsExits0(t *testing.T) {
	out, rc, errText := runJSONLTest(t, "skip", "a", "{\"a\":1}\n{\"a\":2}\n", defaultMaxRecordBytes)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if out != "1\n2\n" {
		t.Fatalf("out = %q, want %q", out, "1\n2\n")
	}
	if errText != "" {
		t.Fatalf("stderr = %q, want empty", errText)
	}
}

func TestJSONLRecordErrorTypesStopAndSkip(t *testing.T) {
	cases := []struct {
		name       string
		expr       string
		badLine    string
		goodLine   string
		wantSub    string
		skipOutput string
	}{
		{
			name:       "bad-json",
			expr:       "a",
			badLine:    "{not json}",
			goodLine:   `{"a":9}`,
			wantSub:    "Error parsing input json",
			skipOutput: "9\n",
		},
		{
			name:       "multiple-values",
			expr:       "a",
			badLine:    `{"a":1} {"a":2}`,
			goodLine:   `{"a":9}`,
			wantSub:    "multiple JSON values",
			skipOutput: "9\n",
		},
		{
			name:       "trailing-garbage",
			expr:       "a",
			badLine:    `{"a":1} junk`,
			goodLine:   `{"a":9}`,
			wantSub:    "trailing data after JSON value",
			skipOutput: "9\n",
		},
		{
			name:       "evaluation-error",
			expr:       "length(@)",
			badLine:    `123`,
			goodLine:   `{"a":9}`,
			wantSub:    "Error evaluating JMESPath expression",
			skipOutput: "1\n",
		},
	}

	for _, tc := range cases {
		t.Run(tc.name+"/stop", func(t *testing.T) {
			out, rc, errText := runJSONLTest(t, "stop", tc.expr, tc.badLine+"\n", defaultMaxRecordBytes)
			if rc != 2 {
				t.Fatalf("rc = %d, want 2", rc)
			}
			if out != "" {
				t.Fatalf("out = %q, want empty", out)
			}
			if !strings.Contains(errText, "line 1") {
				t.Fatalf("stderr = %q, want it to mention line 1", errText)
			}
			if !strings.Contains(errText, tc.wantSub) {
				t.Fatalf("stderr = %q, want substring %q", errText, tc.wantSub)
			}
		})
		t.Run(tc.name+"/skip", func(t *testing.T) {
			out, rc, errText := runJSONLTest(t, "skip", tc.expr, tc.badLine+"\n"+tc.goodLine+"\n", defaultMaxRecordBytes)
			if rc != 2 {
				t.Fatalf("rc = %d, want 2", rc)
			}
			if out != tc.skipOutput {
				t.Fatalf("out = %q, want %q", out, tc.skipOutput)
			}
			if !strings.Contains(errText, "line 1") {
				t.Fatalf("stderr = %q, want it to mention line 1", errText)
			}
			if !strings.Contains(errText, tc.wantSub) {
				t.Fatalf("stderr = %q, want substring %q", errText, tc.wantSub)
			}
		})
	}
}

// --- max-record-bytes ---

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	const n = 8
	cases := []struct {
		name         string
		record       string
		wantOut      string
		wantOverlong bool
	}{
		{name: "under-N", record: `{"a":1}`, wantOut: "1\n", wantOverlong: false},   // 7 bytes
		{name: "equal-N", record: `{"a":12}`, wantOut: "12\n", wantOverlong: false}, // 8 bytes
		{name: "over-N", record: `{"a":123}`, wantOut: "", wantOverlong: true},      // 9 bytes
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			out, rc, errText := runJSONLTest(t, "stop", "a", tc.record+"\n", n)
			if tc.wantOverlong {
				if rc != 2 {
					t.Fatalf("rc = %d, want 2", rc)
				}
				if out != "" {
					t.Fatalf("out = %q, want empty", out)
				}
				if !strings.Contains(errText, "exceeds") {
					t.Fatalf("stderr = %q, want it to mention exceeds", errText)
				}
				if !strings.Contains(errText, "line 1") {
					t.Fatalf("stderr = %q, want it to mention line 1", errText)
				}
			} else {
				if rc != 0 {
					t.Fatalf("rc = %d, want 0", rc)
				}
				if out != tc.wantOut {
					t.Fatalf("out = %q, want %q", out, tc.wantOut)
				}
			}
		})
	}
}

func TestJSONLMaxRecordBytesCRLF(t *testing.T) {
	const n = 8
	// 8-byte content + CRLF is allowed: the CRLF is not counted.
	out, rc, _ := runJSONLTest(t, "stop", "a", "{\"a\":12}\r\n", n)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if out != "12\n" {
		t.Fatalf("out = %q, want %q", out, "12\n")
	}

	// 9-byte content + CRLF is over the limit.
	out, rc, errText := runJSONLTest(t, "stop", "a", "{\"a\":123}\r\n", n)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(errText, "exceeds") {
		t.Fatalf("stderr = %q, want it to mention exceeds", errText)
	}
}

func TestJSONLMaxRecordBytesBlankLine(t *testing.T) {
	const n = 8
	// A short blank line is skipped (no error).
	out, rc, errText := runJSONLTest(t, "stop", "a", "   \n{\"a\":1}\n", n)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if out != "1\n" {
		t.Fatalf("out = %q, want %q", out, "1\n")
	}
	if errText != "" {
		t.Fatalf("stderr = %q, want empty", errText)
	}

	// A whitespace-only line over the limit is a record error, not skipped.
	out, rc, errText = runJSONLTest(t, "stop", "a", strings.Repeat(" ", 9)+"\n", n)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(errText, "exceeds") {
		t.Fatalf("stderr = %q, want it to mention exceeds", errText)
	}
	if !strings.Contains(errText, "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errText)
	}
}

func TestJSONLMaxRecordBytesStop(t *testing.T) {
	const n = 8
	out, rc, errText := runJSONLTest(t, "stop", "a", "{\"a\":1}\n{\"a\":123}\n{\"a\":3}\n", n)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "1\n" {
		t.Fatalf("out = %q, want %q (prior output preserved)", out, "1\n")
	}
	if !strings.Contains(errText, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errText)
	}
}

func TestJSONLMaxRecordBytesSkip(t *testing.T) {
	const n = 8
	out, rc, errText := runJSONLTest(t, "skip", "a", "{\"a\":1}\n{\"a\":123}\n{\"a\":3}\n", n)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "1\n3\n" {
		t.Fatalf("out = %q, want %q", out, "1\n3\n")
	}
	if !strings.Contains(errText, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errText)
	}
}

func TestJSONLMaxRecordBytesSkipDiscardsLargeLine(t *testing.T) {
	const n = 8
	// A line much larger than the bufio buffer size exercises the bounded
	// discard path (chunked reads via ErrBufferFull).
	big := strings.Repeat("x", 10000)
	out, rc, errText := runJSONLTest(t, "skip", "a", "{\"a\":1}\n"+big+"\n{\"a\":3}\n", n)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "1\n3\n" {
		t.Fatalf("out = %q, want %q", out, "1\n3\n")
	}
	if !strings.Contains(errText, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errText)
	}
}

func TestJSONLDefaultMaxRecordBytesBoundary(t *testing.T) {
	n := defaultMaxRecordBytes
	// A JSON string whose serialized length is exactly n bytes is allowed.
	record := `"` + strings.Repeat("x", n-2) + `"`
	out, rc, _ := runJSONLTest(t, "stop", "@", record+"\n", n)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if len(out) != n+1 {
		t.Fatalf("len(out) = %d, want %d", len(out), n+1)
	}

	// n+1 bytes is a record error.
	over := `"` + strings.Repeat("x", n-1) + `"`
	out, rc, errText := runJSONLTest(t, "stop", "@", over+"\n", n)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "" {
		t.Fatalf("out length = %d, want empty", len(out))
	}
	if !strings.Contains(errText, "exceeds") {
		t.Fatalf("stderr = %q, want it to mention exceeds", errText)
	}
}

type failingReader struct{}

func (failingReader) Read([]byte) (int, error) { return 0, errors.New("read boom") }

type failingWriter struct{}

func (failingWriter) Write([]byte) (int, error) { return 0, errors.New("write boom") }

func TestJSONLReadErrorExits3(t *testing.T) {
	compiled := mustCompile(t, "a")
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	rc := runJSONLStream(failingReader{}, compiled, &bytes.Buffer{}, "stop", defaultMaxRecordBytes)
	if rc != 3 {
		t.Fatalf("rc = %d, want 3", rc)
	}
	if !strings.Contains(errBuf.String(), "Error reading input") {
		t.Fatalf("stderr = %q, want read error", errBuf.String())
	}
}

func TestJSONLWriteErrorExits3(t *testing.T) {
	compiled := mustCompile(t, "a")
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	rc := runJSONLStream(strings.NewReader("{\"a\":1}\n"), compiled, failingWriter{}, "stop", defaultMaxRecordBytes)
	if rc != 3 {
		t.Fatalf("rc = %d, want 3", rc)
	}
	if !strings.Contains(errBuf.String(), "Error writing output") {
		t.Fatalf("stderr = %q, want write error", errBuf.String())
	}
}

// --- Legacy (non --jsonl) mode compatibility ---

func runSingleString(expr, input string, unquoted, compact bool) (string, int) {
	var out bytes.Buffer
	rc := runSingleStream(strings.NewReader(input), expr, unquoted, compact, &out)
	return out.String(), rc
}

func TestLegacyBasicSearch(t *testing.T) {
	out, rc := runSingleString("foo", `{"foo": "bar"}`, false, false)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("out = %q, want %q", out, "\"bar\"\n")
	}
}

func TestLegacyUnquoted(t *testing.T) {
	out, rc := runSingleString("foo", `{"foo": "bar"}`, true, false)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if out != "bar\n" {
		t.Fatalf("out = %q, want %q", out, "bar\n")
	}
}

func TestLegacyCompactVersusIndent(t *testing.T) {
	compact, rc := runSingleString("@", `{"a": 1}`, false, true)
	if rc != 0 {
		t.Fatalf("compact rc = %d, want 0", rc)
	}
	if compact != "{\"a\":1}\n" {
		t.Fatalf("compact out = %q, want %q", compact, "{\"a\":1}\n")
	}

	indented, rc := runSingleString("@", `{"a": 1}`, false, false)
	if rc != 0 {
		t.Fatalf("indent rc = %d, want 0", rc)
	}
	if indented != "{\n  \"a\": 1\n}\n" {
		t.Fatalf("indent out = %q, want %q", indented, "{\n  \"a\": 1\n}\n")
	}
}

func TestLegacyNullResult(t *testing.T) {
	out, rc := runSingleString("a", `{"a": null}`, false, false)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	if out != "null\n" {
		t.Fatalf("out = %q, want %q", out, "null\n")
	}
}

func TestLegacyBadJSON(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	out, rc := runSingleString("a", "{not json}", false, false)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
}

// --- End-to-end flag wiring through runMain ---

func newTestCLIContext(t *testing.T, args []string) *cli.Context {
	t.Helper()
	app := cli.NewApp()
	app.Flags = appFlags()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse args %v: %v", args, err)
	}
	// Mirror urfave/cli's normalizeFlags so a short alias such as -f also
	// populates its long counterpart "filename", just like app.Run does.
	visited := map[string]bool{}
	set.Visit(func(f *flag.Flag) { visited[f.Name] = true })
	for _, f := range app.Flags {
		parts := strings.Split(f.GetName(), ",")
		if len(parts) == 1 {
			continue
		}
		var source *flag.Flag
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if visited[name] {
				source = set.Lookup(name)
				break
			}
		}
		if source == nil {
			continue
		}
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if !visited[name] {
				_ = set.Set(name, source.Value.String())
			}
		}
	}
	return cli.NewContext(app, set, nil)
}

func captureStdout(t *testing.T, fn func()) string {
	t.Helper()
	old := os.Stdout
	tmp, err := os.CreateTemp(t.TempDir(), "jp-stdout")
	if err != nil {
		t.Fatal(err)
	}
	os.Stdout = tmp
	defer func() { os.Stdout = old }()

	fn()

	if err := tmp.Close(); err != nil {
		t.Fatal(err)
	}
	data, err := os.ReadFile(tmp.Name())
	if err != nil {
		t.Fatal(err)
	}
	return string(data)
}

func writeTempFile(t *testing.T, content string) string {
	t.Helper()
	path := t.TempDir() + "/input.json"
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	return path
}

func writeTempNamed(t *testing.T, name, content string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), name)
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	return path
}

// withStdin temporarily redirects os.Stdin to a temp file containing content
// while fn runs.
func withStdin(t *testing.T, content string, fn func()) {
	t.Helper()
	old := os.Stdin
	tmp, err := os.CreateTemp(t.TempDir(), "jp-stdin")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := tmp.WriteString(content); err != nil {
		t.Fatal(err)
	}
	if _, err := tmp.Seek(0, 0); err != nil {
		t.Fatal(err)
	}
	os.Stdin = tmp
	defer func() { os.Stdin = old }()
	fn()
}

func TestMainJSONLFromFile(t *testing.T) {
	path := writeTempFile(t, "{\"a\":1}\n\n{\"a\":2}\n")
	ctx := newTestCLIContext(t, []string{"--jsonl", "-f", path, "a"})

	out := captureStdout(t, func() {
		if rc := runMain(ctx); rc != 0 {
			t.Fatalf("rc = %d, want 0", rc)
		}
	})
	want := "1\n2\n"
	if out != want {
		t.Fatalf("out = %q, want %q", out, want)
	}
}

func TestMainJSONLFromStdin(t *testing.T) {
	old := os.Stdin
	tmp, err := os.CreateTemp(t.TempDir(), "jp-stdin")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := tmp.WriteString("{\"a\":1}\n{\"a\":2}\n"); err != nil {
		t.Fatal(err)
	}
	if _, err := tmp.Seek(0, 0); err != nil {
		t.Fatal(err)
	}
	os.Stdin = tmp
	defer func() { os.Stdin = old }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "a"})
	out := captureStdout(t, func() {
		if rc := runMain(ctx); rc != 0 {
			t.Fatalf("rc = %d, want 0", rc)
		}
	})
	want := "1\n2\n"
	if out != want {
		t.Fatalf("out = %q, want %q", out, want)
	}
}

func TestMainLegacyFromFile(t *testing.T) {
	path := writeTempFile(t, `{"foo": "bar"}`)
	ctx := newTestCLIContext(t, []string{"-f", path, "foo"})

	out := captureStdout(t, func() {
		if rc := runMain(ctx); rc != 0 {
			t.Fatalf("rc = %d, want 0", rc)
		}
	})
	if out != "\"bar\"\n" {
		t.Fatalf("out = %q, want %q", out, "\"bar\"\n")
	}
}

func TestMainMissingExpressionArgument(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"-f", "unused"})
	if rc := runMain(ctx); rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if !strings.Contains(errBuf.String(), "Must provide at least one argument") {
		t.Fatalf("stderr = %q, want missing-argument error", errBuf.String())
	}
}

func TestJSONLBadJSONViaMainReturnsNonZero(t *testing.T) {
	path := writeTempFile(t, "{\"a\":1}\n{not json}\n")
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "-f", path, "a"})
	rc := runMain(ctx)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if !strings.Contains(errBuf.String(), "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errBuf.String())
	}
}

func TestMainOnErrorInvalidValueExits1(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "--on-error", "bogus", "a"})
	if rc := runMain(ctx); rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if !strings.Contains(errBuf.String(), "on-error") {
		t.Fatalf("stderr = %q, want on-error error", errBuf.String())
	}
}

func TestMainJSONLOnErrorSkip(t *testing.T) {
	path := writeTempFile(t, "{\"a\":1}\n{bad}\n{\"a\":3}\n")
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "--on-error", "skip", "-f", path, "a"})
	out := captureStdout(t, func() {
		if rc := runMain(ctx); rc != 2 {
			t.Fatalf("rc = %d, want 2", rc)
		}
	})
	if out != "1\n3\n" {
		t.Fatalf("out = %q, want %q", out, "1\n3\n")
	}
	if !strings.Contains(errBuf.String(), "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errBuf.String())
	}
}

func TestMainMaxRecordBytesDefaultValue(t *testing.T) {
	ctx := newTestCLIContext(t, []string{"--jsonl", "a"})
	if got := ctx.String("max-record-bytes"); got != strconv.Itoa(defaultMaxRecordBytes) {
		t.Fatalf("default max-record-bytes = %q, want %q", got, strconv.Itoa(defaultMaxRecordBytes))
	}
}

func TestMainMaxRecordBytesInvalidValuesExits1(t *testing.T) {
	for _, v := range []string{"0", "-1", "67108865", "abc"} {
		t.Run("value="+v, func(t *testing.T) {
			oldStderr := stderr
			var errBuf bytes.Buffer
			stderr = &errBuf
			defer func() { stderr = oldStderr }()

			ctx := newTestCLIContext(t, []string{"--jsonl", "--max-record-bytes", v, "a"})
			if rc := runMain(ctx); rc != 1 {
				t.Fatalf("rc = %d, want 1", rc)
			}
			if !strings.Contains(errBuf.String(), "max-record-bytes") {
				t.Fatalf("stderr = %q, want max-record-bytes error", errBuf.String())
			}
		})
	}
}

func TestMainJSONLMisuseFlagsInOldMode(t *testing.T) {
	t.Run("on-error", func(t *testing.T) {
		oldStderr := stderr
		var errBuf bytes.Buffer
		stderr = &errBuf
		defer func() { stderr = oldStderr }()

		ctx := newTestCLIContext(t, []string{"--on-error", "skip", "foo"})
		if rc := runMain(ctx); rc != 1 {
			t.Fatalf("rc = %d, want 1", rc)
		}
		if !strings.Contains(errBuf.String(), "on-error") {
			t.Fatalf("stderr = %q, want on-error error", errBuf.String())
		}
	})
	t.Run("max-record-bytes", func(t *testing.T) {
		oldStderr := stderr
		var errBuf bytes.Buffer
		stderr = &errBuf
		defer func() { stderr = oldStderr }()

		ctx := newTestCLIContext(t, []string{"--max-record-bytes", "8", "foo"})
		if rc := runMain(ctx); rc != 1 {
			t.Fatalf("rc = %d, want 1", rc)
		}
		if !strings.Contains(errBuf.String(), "max-record-bytes") {
			t.Fatalf("stderr = %q, want max-record-bytes error", errBuf.String())
		}
	})
}

func TestMainJSONLMaxRecordBytesFromFile(t *testing.T) {
	// 8-byte limit: {"a":1} (7 bytes) is fine, {"a":123} (9 bytes) is overlong.
	path := writeTempFile(t, "{\"a\":1}\n{\"a\":123}\n{\"a\":2}\n")
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "--on-error", "skip", "--max-record-bytes", "8", "-f", path, "a"})
	out := captureStdout(t, func() {
		if rc := runMain(ctx); rc != 2 {
			t.Fatalf("rc = %d, want 2", rc)
		}
	})
	if out != "1\n2\n" {
		t.Fatalf("out = %q, want %q", out, "1\n2\n")
	}
	if !strings.Contains(errBuf.String(), "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", errBuf.String())
	}
}

// --- --jsonl expression entry points ---

func TestMainJSONLPositionalExpression(t *testing.T) {
	withStdin(t, "{\"a\":1}\n{\"a\":2}\n", func() {
		ctx := newTestCLIContext(t, []string{"--jsonl", "a"})
		out := captureStdout(t, func() {
			if rc := runMain(ctx); rc != 0 {
				t.Fatalf("rc = %d, want 0", rc)
			}
		})
		if out != "1\n2\n" {
			t.Fatalf("out = %q, want %q", out, "1\n2\n")
		}
	})
}

func TestMainJSONLExprFileEntry(t *testing.T) {
	exprPath := writeTempNamed(t, "expr", "a")
	inputPath := writeTempNamed(t, "input.jsonl", "{\"a\":1}\n{\"a\":2}\n")

	ctx := newTestCLIContext(t, []string{"--jsonl", "-e", exprPath, "-f", inputPath})
	out := captureStdout(t, func() {
		if rc := runMain(ctx); rc != 0 {
			t.Fatalf("rc = %d, want 0", rc)
		}
	})
	if out != "1\n2\n" {
		t.Fatalf("out = %q, want %q", out, "1\n2\n")
	}
}

func TestMainJSONLBothExpressionEntriesError(t *testing.T) {
	exprPath := writeTempNamed(t, "expr", "a")

	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "-e", exprPath, "a"})
	if rc := runMain(ctx); rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if !strings.Contains(errBuf.String(), "not both") {
		t.Fatalf("stderr = %q, want it to mention both entries conflict", errBuf.String())
	}
}

func TestMainJSONLPositionalSyntaxError(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "bax[expre]ssion"})
	if rc := runMain(ctx); rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if errBuf.String() == "" {
		t.Fatalf("expected a syntax error on stderr, got nothing")
	}
}

func TestMainJSONLExprFileSyntaxError(t *testing.T) {
	exprPath := writeTempNamed(t, "expr", "bax[expre]ssion")

	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "-e", exprPath})
	if rc := runMain(ctx); rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if errBuf.String() == "" {
		t.Fatalf("expected a syntax error on stderr, got nothing")
	}
}

func TestMainJSONLAstWithJSONLError(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl", "--ast", "a"})
	if rc := runMain(ctx); rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if !strings.Contains(errBuf.String(), "ast") {
		t.Fatalf("stderr = %q, want it to mention ast", errBuf.String())
	}
}

func TestMainJSONLUnquotedWithJSONLError(t *testing.T) {
	for _, flag := range []string{"--unquoted", "-u"} {
		t.Run(flag, func(t *testing.T) {
			oldStderr := stderr
			var errBuf bytes.Buffer
			stderr = &errBuf
			defer func() { stderr = oldStderr }()

			ctx := newTestCLIContext(t, []string{"--jsonl", flag, "a"})
			if rc := runMain(ctx); rc != 1 {
				t.Fatalf("rc = %d, want 1", rc)
			}
			if !strings.Contains(errBuf.String(), "unquoted") {
				t.Fatalf("stderr = %q, want it to mention unquoted", errBuf.String())
			}
		})
	}
}

func TestMainJSONLUnquotedFalseIsNotEnabled(t *testing.T) {
	withStdin(t, "{\"a\":\"x\"}\n", func() {
		ctx := newTestCLIContext(t, []string{"--jsonl", "--unquoted=false", "a"})
		out := captureStdout(t, func() {
			if rc := runMain(ctx); rc != 0 {
				t.Fatalf("rc = %d, want 0", rc)
			}
		})
		// Output stays compact JSON (quoted), proving --unquoted was not enabled.
		if out != "\"x\"\n" {
			t.Fatalf("out = %q, want %q", out, "\"x\"\n")
		}
	})
}

// --- --query-alias ---

func TestMainJSONLQueryAliasMappings(t *testing.T) {
	cases := []struct {
		name  string
		expr  string
		field string
	}{
		{
			name:  "alias_k037",
			expr:  "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
			field: "f_7c63307562bc291e9770d2643d3e8dbc",
		},
		{
			name:  "alias_k081",
			expr:  "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
			field: "f_c8720bffcec25512f88bd5f401cb0ed0",
		},
		{
			name:  "alias_k109",
			expr:  "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
			field: "f_969998fa68ffb5e4c030958b7bf68743",
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			// Character-exact mapping check.
			if got := queryAliases[tc.name]; got != tc.expr {
				t.Fatalf("queryAliases[%q] = %q, want %q", tc.name, got, tc.expr)
			}

			// End-to-end: the alias resolves and is applied to each record.
			value := "VALUE_" + tc.name
			input := `{"record":{"payload":{"` + tc.field + `":"` + value + `"}}}` + "\n"
			withStdin(t, input, func() {
				ctx := newTestCLIContext(t, []string{"--jsonl", "--query-alias", tc.name})
				out := captureStdout(t, func() {
					if rc := runMain(ctx); rc != 0 {
						t.Fatalf("rc = %d, want 0", rc)
					}
				})
				want := `"` + value + `"` + "\n"
				if out != want {
					t.Fatalf("out = %q, want %q", out, want)
				}
			})
		})
	}
}

func TestMainJSONLQueryAliasUnknownExits1(t *testing.T) {
	// alias_k001 and alias_k042 appear in the original alias table but are not
	// in the supported set; no_such_alias never appeared.
	for _, name := range []string{"alias_k001", "alias_k042", "no_such_alias"} {
		t.Run(name, func(t *testing.T) {
			oldStderr := stderr
			var errBuf bytes.Buffer
			stderr = &errBuf
			defer func() { stderr = oldStderr }()

			ctx := newTestCLIContext(t, []string{"--jsonl", "--query-alias", name})
			if rc := runMain(ctx); rc != 1 {
				t.Fatalf("rc = %d, want 1", rc)
			}
			if !strings.Contains(errBuf.String(), "unknown --query-alias") {
				t.Fatalf("stderr = %q, want unknown alias error", errBuf.String())
			}
		})
	}
}

func TestMainJSONLQueryAliasConflicts(t *testing.T) {
	exprPath := writeTempNamed(t, "expr", "a")

	t.Run("with positional", func(t *testing.T) {
		oldStderr := stderr
		var errBuf bytes.Buffer
		stderr = &errBuf
		defer func() { stderr = oldStderr }()

		ctx := newTestCLIContext(t, []string{"--jsonl", "--query-alias", "alias_k037", "a"})
		if rc := runMain(ctx); rc != 1 {
			t.Fatalf("rc = %d, want 1", rc)
		}
		if !strings.Contains(errBuf.String(), "query-alias") {
			t.Fatalf("stderr = %q, want query-alias conflict", errBuf.String())
		}
	})

	t.Run("with expr-file", func(t *testing.T) {
		oldStderr := stderr
		var errBuf bytes.Buffer
		stderr = &errBuf
		defer func() { stderr = oldStderr }()

		ctx := newTestCLIContext(t, []string{"--jsonl", "--query-alias", "alias_k037", "-e", exprPath})
		if rc := runMain(ctx); rc != 1 {
			t.Fatalf("rc = %d, want 1", rc)
		}
		if !strings.Contains(errBuf.String(), "query-alias") {
			t.Fatalf("stderr = %q, want query-alias conflict", errBuf.String())
		}
	})
}

func TestMainQueryAliasOnlyInJSONL(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--query-alias", "alias_k037", "a"})
	if rc := runMain(ctx); rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if !strings.Contains(errBuf.String(), "only valid with --jsonl") {
		t.Fatalf("stderr = %q, want jsonl-only error", errBuf.String())
	}
}
