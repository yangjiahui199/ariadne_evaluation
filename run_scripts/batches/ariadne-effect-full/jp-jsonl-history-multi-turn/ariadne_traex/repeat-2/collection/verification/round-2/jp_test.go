package main

import (
	"bytes"
	"flag"
	"os"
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

func TestJSONLPreservesOrderAndCompactOutput(t *testing.T) {
	input := "{\"a\": 1}\n{\"a\": 2}\n{\"a\": 3}\n"
	compiled := mustCompile(t, "a")
	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out)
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
	rc := runJSONLStream(strings.NewReader(input), compiled, &out)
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
	rc := runJSONLStream(strings.NewReader("null\n"), compiled, &out)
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
	rc := runJSONLStream(strings.NewReader(input), compiled, &out)
	if rc != 0 {
		t.Fatalf("rc = %d, want 0", rc)
	}
	want := "1\n2\n"
	if out.String() != want {
		t.Fatalf("out = %q, want %q", out.String(), want)
	}
}

func TestJSONLBlankLineCountsTowardPhysicalLineNumber(t *testing.T) {
	input := "{\"a\":1}\n\n{not json}\n"
	compiled := mustCompile(t, "a")

	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if !strings.Contains(errBuf.String(), "line 3") {
		t.Fatalf("stderr = %q, want it to mention line 3", errBuf.String())
	}
	// The first record must already have been emitted before the error stopped
	// processing, proving streaming output.
	if out.String() != "1\n" {
		t.Fatalf("out = %q, want %q", out.String(), "1\n")
	}
}

func TestJSONLHandlesLFCRLFAndNoTrailingNewline(t *testing.T) {
	input := "{\"a\":1}\n{\"a\":2}\r\n{\"a\":3}"
	compiled := mustCompile(t, "a")
	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out)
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
		rc := runJSONLStream(strings.NewReader(input), compiled, &out)
		if rc != 0 {
			t.Fatalf("input %q: rc = %d, want 0", input, rc)
		}
		if out.String() != "" {
			t.Fatalf("input %q: out = %q, want empty", input, out.String())
		}
	}
}

func TestJSONLBadJSONStopsWithNonZeroExit(t *testing.T) {
	input := "{not json}\n{\"a\":2}\n"
	compiled := mustCompile(t, "a")

	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	var out bytes.Buffer
	rc := runJSONLStream(strings.NewReader(input), compiled, &out)
	if rc != 2 {
		t.Fatalf("rc = %d, want 2", rc)
	}
	if !strings.Contains(errBuf.String(), "line 1") {
		t.Fatalf("stderr = %q, want it to mention line 1", errBuf.String())
	}
	// Processing stops at the first bad record, so nothing is emitted.
	if out.String() != "" {
		t.Fatalf("out = %q, want empty", out.String())
	}
}

func TestJSONLSyntaxErrorReportedBeforeReadingInput(t *testing.T) {
	oldStderr := stderr
	var errBuf bytes.Buffer
	stderr = &errBuf
	defer func() { stderr = oldStderr }()

	ctx := newTestCLIContext(t, []string{"--jsonl"})
	rc := runJSONL(ctx, "bax[expre]ssion")
	if rc != 1 {
		t.Fatalf("rc = %d, want 1", rc)
	}
	if errBuf.String() == "" {
		t.Fatalf("expected a syntax error on stderr, got nothing")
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
