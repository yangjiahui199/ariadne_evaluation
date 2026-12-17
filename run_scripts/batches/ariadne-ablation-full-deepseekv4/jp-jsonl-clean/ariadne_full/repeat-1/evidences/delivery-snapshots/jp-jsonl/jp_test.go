package main

import (
	"bufio"
	"bytes"
	"errors"
	"io"
	"math"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

type recordResult struct {
	line     string
	overlong bool
}

func readAllRecords(t *testing.T, input string, maxBytes int) []recordResult {
	t.Helper()
	r := bufio.NewReader(strings.NewReader(input))
	var out []recordResult
	for {
		line, overlong, ok, err := readJSONLRecord(r, maxBytes)
		if err != nil {
			t.Fatalf("readJSONLRecord unexpected error: %v", err)
		}
		if !ok {
			return out
		}
		out = append(out, recordResult{line: string(line), overlong: overlong})
	}
}

func TestReadJSONLRecordLineEndings(t *testing.T) {
	cases := []struct {
		name  string
		input string
		want  []recordResult
	}{
		{"lf", "a\nb\n", []recordResult{{"a", false}, {"b", false}}},
		{"no trailing newline", "a\nb", []recordResult{{"a", false}, {"b", false}}},
		{"crlf", "a\r\nb\r\n", []recordResult{{"a", false}, {"b", false}}},
		{"empty lines", "\n\n", []recordResult{{"", false}, {"", false}}},
		{"empty input", "", nil},
		{"lone cr is content", "a\rb\n", []recordResult{{"a\rb", false}}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := readAllRecords(t, tc.input, 1024)
			if len(got) != len(tc.want) {
				t.Fatalf("got %d records %+v, want %+v", len(got), got, tc.want)
			}
			for i := range tc.want {
				if got[i] != tc.want[i] {
					t.Fatalf("record %d = %+v, want %+v", i, got[i], tc.want[i])
				}
			}
		})
	}
}

func TestReadJSONLRecordLengthLimit(t *testing.T) {
	cases := []struct {
		name     string
		input    string
		maxBytes int
		want     []recordResult
	}{
		{"exactly N allowed", "12\n", 2, []recordResult{{"12", false}}},
		{"N plus 1 overlong", "123\n", 2, []recordResult{{"", true}}},
		{"crlf not counted", "12\r\n", 2, []recordResult{{"12", false}}},
		{"crlf N plus 1 overlong", "123\r\n", 2, []recordResult{{"", true}}},
		{"overlong then recover", "12\r\n345\r\n6", 2, []recordResult{{"12", false}, {"", true}, {"6", false}}},
		{"overlong no trailing newline", "12345", 2, []recordResult{{"", true}}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := readAllRecords(t, tc.input, tc.maxBytes)
			if len(got) != len(tc.want) {
				t.Fatalf("got %d records %+v, want %+v", len(got), got, tc.want)
			}
			for i := range tc.want {
				if got[i] != tc.want[i] {
					t.Fatalf("record %d = %+v, want %+v", i, got[i], tc.want[i])
				}
			}
		})
	}
}

func TestReadJSONLRecordStreamError(t *testing.T) {
	r := bufio.NewReader(errorReader{})
	_, _, _, err := readJSONLRecord(r, 1024)
	if err == nil {
		t.Fatal("expected stream read error")
	}
}

func TestDecodeJSONLRecord(t *testing.T) {
	cases := []struct {
		name    string
		line    string
		wantErr bool
	}{
		{"object", `{"a":1}`, false},
		{"number", "42", false},
		{"string", `"hi"`, false},
		{"leading trailing whitespace", `  {"a":1}  `, false},
		{"multiple values", `{}{}`, true},
		{"trailing garbage", `{"a":1} x`, true},
		{"invalid", `{bad`, true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var v interface{}
			err := decodeJSONLRecord([]byte(tc.line), &v)
			if (err != nil) != tc.wantErr {
				t.Fatalf("decodeJSONLRecord(%q) err=%v, wantErr=%v", tc.line, err, tc.wantErr)
			}
		})
	}
}

func TestIsBlankLine(t *testing.T) {
	for _, s := range []string{"", "   ", "\t", " \t "} {
		if !isBlankLine([]byte(s)) {
			t.Errorf("isBlankLine(%q) = false, want true", s)
		}
	}
	for _, s := range []string{"a", " a ", "\ta\t"} {
		if isBlankLine([]byte(s)) {
			t.Errorf("isBlankLine(%q) = true, want false", s)
		}
	}
}

func compileOrFatal(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	return compiled
}

func runStream(t *testing.T, input, expr, onError string, maxBytes int) (int, string, string) {
	t.Helper()
	var out, errBuf bytes.Buffer
	code := runJSONLStream(strings.NewReader(input), compileOrFatal(t, expr), onError, maxBytes, &out, &errBuf)
	return code, out.String(), errBuf.String()
}

func TestRunJSONLStreamBasic(t *testing.T) {
	code, out, errOut := runStream(t, "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n", "name", "stop", 10485776)
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errOut)
	}
	if out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out = %q, want %q", out, "\"Ada\"\n\"Lin\"\n")
	}
}

func TestRunJSONLStreamNullResult(t *testing.T) {
	code, out, _ := runStream(t, "{}\n", "missing", "stop", 10485776)
	if code != 0 {
		t.Fatalf("exit = %d, want 0", code)
	}
	if out != "null\n" {
		t.Fatalf("out = %q, want %q", out, "null\n")
	}
}

func TestRunJSONLStreamSkipBadLine(t *testing.T) {
	code, out, errOut := runStream(t, "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n", "name", "skip", 10485776)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out = %q, want %q", out, "\"Ada\"\n\"Lin\"\n")
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want mention of line 2", errOut)
	}
}

func TestRunJSONLStreamStopBadLine(t *testing.T) {
	code, out, errOut := runStream(t, "{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n", "name", "stop", 10485776)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "\"Ada\"\n" {
		t.Fatalf("out = %q, want %q", out, "\"Ada\"\n")
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want mention of line 2", errOut)
	}
}

func TestRunJSONLStreamOverlongRecovery(t *testing.T) {
	code, out, errOut := runStream(t, "12\r\n345\r\n6", "@", "skip", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out != "12\n6\n" {
		t.Fatalf("out = %q, want %q", out, "12\n6\n")
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "too long") {
		t.Fatalf("stderr = %q, want line 2 and too long", errOut)
	}
}

func TestRunJSONLStreamEvaluationError(t *testing.T) {
	code, _, errOut := runStream(t, "42\n", "length(@)", "skip", 10485776)
	if code != 2 {
		t.Fatalf("exit = %d, want 2 (stderr: %s)", code, errOut)
	}
	if !strings.Contains(errOut, "evaluation error") {
		t.Fatalf("stderr = %q, want evaluation error", errOut)
	}
}

func TestRunJSONLStreamReadError(t *testing.T) {
	var out, errBuf bytes.Buffer
	code := runJSONLStream(errorReader{}, compileOrFatal(t, "@"), "skip", 10485776, &out, &errBuf)
	if code != 3 {
		t.Fatalf("exit = %d, want 3", code)
	}
}

func TestRunJSONLStreamWriteError(t *testing.T) {
	var errBuf bytes.Buffer
	code := runJSONLStream(strings.NewReader("{}\n"), compileOrFatal(t, "@"), "stop", 10485776, failingWriter{}, &errBuf)
	if code != 3 {
		t.Fatalf("exit = %d, want 3", code)
	}
}

func TestRunJSONLCompileError(t *testing.T) {
	code := runJSONL("", "bax[expre]ssion", "stop", 10485776)
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
}

func TestWriteJSONLResultSerializationError(t *testing.T) {
	if err := writeJSONLResult(&bytes.Buffer{}, math.NaN()); err == nil {
		t.Fatal("expected serialization error for NaN")
	}
}

type errorReader struct{}

func (errorReader) Read([]byte) (int, error) { return 0, errors.New("boom") }

type failingWriter struct{}

func (failingWriter) Write([]byte) (int, error) { return 0, errors.New("boom") }

// runMainTest parses args through the real CLI flag set, captures the
// resulting context, and invokes runMain with injected stdin/stdout/stderr.
func runMainTest(t *testing.T, args []string, stdin string) (int, string, string) {
	t.Helper()
	app := newApp()
	var ctx *cli.Context
	app.Action = func(c *cli.Context) error {
		ctx = c
		return nil
	}

	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr
	defer func() { os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr }()

	inR, inW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	os.Stdin = inR
	go func() {
		_, _ = inW.WriteString(stdin)
		_ = inW.Close()
	}()

	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stderr pipe: %v", err)
	}
	os.Stdout = outW
	os.Stderr = errW

	if err := app.Run(args); err != nil {
		t.Fatalf("app.Run(%v): %v", args, err)
	}
	if ctx == nil {
		t.Fatal("action did not receive a context")
	}
	code := runMain(ctx)

	_ = outW.Close()
	_ = errW.Close()
	outBytes, _ := io.ReadAll(outR)
	errBytes, _ := io.ReadAll(errR)
	return code, string(outBytes), string(errBytes)
}

func TestRunMainLegacy(t *testing.T) {
	code, out, errOut := runMainTest(t, []string{"jp", "@"}, `{"foo":"bar"}`)
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errOut)
	}
	if out != "{\n  \"foo\": \"bar\"\n}\n" {
		t.Fatalf("out = %q", out)
	}
}

func TestRunMainLegacyCompact(t *testing.T) {
	code, out, _ := runMainTest(t, []string{"jp", "-c", "@"}, `{"foo":"bar"}`)
	if code != 0 {
		t.Fatalf("exit = %d, want 0", code)
	}
	if out != "{\"foo\":\"bar\"}\n" {
		t.Fatalf("out = %q", out)
	}
}

func TestRunMainLegacyUnquoted(t *testing.T) {
	code, out, _ := runMainTest(t, []string{"jp", "-u", "foo"}, `{"foo":"bar"}`)
	if code != 0 {
		t.Fatalf("exit = %d, want 0", code)
	}
	if out != "bar\n" {
		t.Fatalf("out = %q", out)
	}
}

func TestRunMainLegacyFilename(t *testing.T) {
	path := filepath.Join(t.TempDir(), "input.json")
	if err := os.WriteFile(path, []byte(`{"foo":"bar"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	code, out, errOut := runMainTest(t, []string{"jp", "-f", path, "foo"}, "")
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("out = %q", out)
	}
}

func TestRunMainAst(t *testing.T) {
	code, out, errOut := runMainTest(t, []string{"jp", "--ast", "foo"}, "")
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errOut)
	}
	if out == "" {
		t.Fatal("expected AST output")
	}
}

func TestRunMainAstSyntaxError(t *testing.T) {
	code, _, errOut := runMainTest(t, []string{"jp", "--ast", "foo["}, "")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "SyntaxError") && !strings.Contains(errOut, "syntax") {
		t.Fatalf("stderr = %q, want syntax error", errOut)
	}
}

func TestRunMainExprFile(t *testing.T) {
	path := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(path, []byte("foo"), 0o600); err != nil {
		t.Fatal(err)
	}
	code, out, errOut := runMainTest(t, []string{"jp", "-e", path}, `{"foo":"bar"}`)
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errOut)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("out = %q", out)
	}
}

func TestRunMainExprFileMissing(t *testing.T) {
	code, _, errOut := runMainTest(t, []string{"jp", "-e", "/no/such/expr"}, "")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "Error opening expression file") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestRunMainNoArgs(t *testing.T) {
	code, _, errOut := runMainTest(t, []string{"jp"}, "")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "Must provide at least one argument") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestRunMainInputFileMissing(t *testing.T) {
	code, _, errOut := runMainTest(t, []string{"jp", "-f", "/no/such/input", "foo"}, "")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "Error opening input file") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestRunMainInvalidJSON(t *testing.T) {
	code, _, errOut := runMainTest(t, []string{"jp", "foo"}, `{bad`)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if !strings.Contains(errOut, "Error parsing input json") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestRunMainEvaluationError(t *testing.T) {
	code, _, errOut := runMainTest(t, []string{"jp", "length(@)"}, `42`)
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "Error evaluating JMESPath expression") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestRunMainSearchSyntaxError(t *testing.T) {
	code, _, errOut := runMainTest(t, []string{"jp", "foo["}, `{}`)
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
	if !strings.Contains(errOut, "SyntaxError") && !strings.Contains(errOut, "syntax") {
		t.Fatalf("stderr = %q, want syntax error", errOut)
	}
}

func TestRunMainJSONLConflicts(t *testing.T) {
	cases := []struct {
		name string
		args []string
		want string
	}{
		{"ast", []string{"jp", "--jsonl", "--ast", "@"}, "--ast cannot be combined"},
		{"unquoted", []string{"jp", "--jsonl", "-u", "@"}, "--unquoted cannot be combined"},
		{"invalid on-error", []string{"jp", "--jsonl", "--on-error", "bogus", "@"}, "Invalid --on-error"},
		{"invalid max bytes low", []string{"jp", "--jsonl", "--max-record-bytes", "0", "@"}, "Invalid --max-record-bytes"},
		{"invalid max bytes high", []string{"jp", "--jsonl", "--max-record-bytes", "67108865", "@"}, "Invalid --max-record-bytes"},
		{"on-error without jsonl", []string{"jp", "--on-error", "skip", "@"}, "require --jsonl"},
		{"max bytes without jsonl", []string{"jp", "--max-record-bytes", "10", "@"}, "require --jsonl"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			code, _, errOut := runMainTest(t, tc.args, "")
			if code != 1 {
				t.Fatalf("exit = %d, want 1 (stderr: %s)", code, errOut)
			}
			if !strings.Contains(errOut, tc.want) {
				t.Fatalf("stderr = %q, want substring %q", errOut, tc.want)
			}
		})
	}
}

func TestRunMainJSONLStreaming(t *testing.T) {
	code, out, errOut := runMainTest(t, []string{"jp", "--jsonl", "name"}, "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n")
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errOut)
	}
	if out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out = %q", out)
	}
}

func TestErrMsgCode(t *testing.T) {
	old := os.Stderr
	defer func() { os.Stderr = old }()
	r, w, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	os.Stderr = w
	code := errMsgCode(3, "stream failure: %s", "boom")
	_ = w.Close()
	out, _ := io.ReadAll(r)
	if code != 3 {
		t.Fatalf("exit = %d, want 3", code)
	}
	if !strings.Contains(string(out), "stream failure: boom") {
		t.Fatalf("stderr = %q", out)
	}
}

func TestRunJSONLStreamOutputBeforeEOF(t *testing.T) {
	compiled := compileOrFatal(t, "name")
	pr, pw := io.Pipe()
	out := &notifyWriter{wrote: make(chan struct{})}
	var errBuf bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONLStream(pr, compiled, "stop", 10485776, out, &errBuf)
	}()

	if _, err := pw.Write([]byte("{\"name\":\"Ada\"}\n")); err != nil {
		t.Fatal(err)
	}

	select {
	case <-out.wrote:
		// The first record's result was written while the pipe is still open.
	case <-time.After(5 * time.Second):
		_ = pw.Close()
		t.Fatal("first result was not written before EOF")
	}

	if _, err := pw.Write([]byte("{\"name\":\"Lin\"}\n")); err != nil {
		t.Fatal(err)
	}
	if err := pw.Close(); err != nil {
		t.Fatal(err)
	}

	if code := <-done; code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errBuf.String())
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out = %q", out.String())
	}
}

// notifyWriter records writes and closes wrote on the first write, so a test
// can observe that output is produced before the input stream reaches EOF.
type notifyWriter struct {
	mu    sync.Mutex
	buf   bytes.Buffer
	wrote chan struct{}
	once  sync.Once
}

func (w *notifyWriter) Write(p []byte) (int, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	n, err := w.buf.Write(p)
	w.once.Do(func() { close(w.wrote) })
	return n, err
}

func (w *notifyWriter) String() string {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.buf.String()
}

func TestRunJSONLFileInput(t *testing.T) {
	path := filepath.Join(t.TempDir(), "input.jsonl")
	if err := os.WriteFile(path, []byte("{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n"), 0o600); err != nil {
		t.Fatal(err)
	}

	oldOut, oldErr := os.Stdout, os.Stderr
	defer func() { os.Stdout, os.Stderr = oldOut, oldErr }()
	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	os.Stdout = outW
	os.Stderr = errW

	code := runJSONL(path, "name", "stop", 10485776)

	_ = outW.Close()
	_ = errW.Close()
	out, _ := io.ReadAll(outR)
	errOut, _ := io.ReadAll(errR)
	if code != 0 {
		t.Fatalf("exit = %d, want 0 (stderr: %s)", code, errOut)
	}
	if string(out) != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("out = %q", out)
	}
}
