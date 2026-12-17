package main

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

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

func runStream(t *testing.T, expr, in string, maxRecordBytes int, onError string) (code int, stdout, stderr string) {
	t.Helper()
	var out, errOut bytes.Buffer
	code = runJSONLStream(mustCompile(t, expr), strings.NewReader(in), &out, &errOut, maxRecordBytes, onError)
	return code, out.String(), errOut.String()
}

func TestJSONLLFCRLFNoNewline(t *testing.T) {
	inputs := []string{
		"{\"a\":1}\n{\"a\":2}\n",
		"{\"a\":1}\r\n{\"a\":2}\r\n",
		"{\"a\":1}\n{\"a\":2}",
	}
	for _, in := range inputs {
		code, out, errOut := runStream(t, "a", in, defaultMaxRecordBytes, "stop")
		if code != 0 {
			t.Fatalf("input %q: code=%d stderr=%q", in, code, errOut)
		}
		if out != "1\n2\n" {
			t.Fatalf("input %q: output=%q, want %q", in, out, "1\n2\n")
		}
		if errOut != "" {
			t.Fatalf("input %q: unexpected stderr %q", in, errOut)
		}
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	code, out, errOut := runStream(t, "a", "{\"a\":1}\n   \n\n\t\n{\"a\":2}\n", defaultMaxRecordBytes, "stop")
	if code != 0 || out != "1\n2\n" || errOut != "" {
		t.Fatalf("code=%d out=%q err=%q", code, out, errOut)
	}
}

func TestJSONLNullResult(t *testing.T) {
	code, out, _ := runStream(t, "a", "{\"a\":1}\n{\"b\":2}\n", defaultMaxRecordBytes, "stop")
	if code != 0 || out != "1\nnull\n" {
		t.Fatalf("code=%d out=%q", code, out)
	}
}

func TestJSONLCompactObject(t *testing.T) {
	code, out, _ := runStream(t, "a", "{\"a\":{\"b\":[1,2]}}\n", defaultMaxRecordBytes, "stop")
	if code != 0 || out != "{\"b\":[1,2]}\n" {
		t.Fatalf("code=%d out=%q", code, out)
	}
}

func TestJSONLInvalidJSONMultipleValues(t *testing.T) {
	code, out, errOut := runStream(t, "a", "{\"a\":1}{\"a\":2}\n", defaultMaxRecordBytes, "stop")
	if code != 2 || out != "" {
		t.Fatalf("code=%d out=%q", code, out)
	}
	if !strings.Contains(errOut, "line 1") || !strings.Contains(errOut, "invalid-json") {
		t.Fatalf("stderr=%q missing line/category", errOut)
	}
}

func TestJSONLInvalidJSONTrailingContent(t *testing.T) {
	code, _, errOut := runStream(t, "a", "{\"a\":1} x\n", defaultMaxRecordBytes, "stop")
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
	if !strings.Contains(errOut, "invalid-json") {
		t.Fatalf("stderr=%q missing invalid-json", errOut)
	}
}

func TestJSONLStopPreservesOutput(t *testing.T) {
	code, out, errOut := runStream(t, "a", "{\"a\":1}\nbad\n{\"a\":3}\n", defaultMaxRecordBytes, "stop")
	if code != 2 || out != "1\n" {
		t.Fatalf("code=%d out=%q", code, out)
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "invalid-json") {
		t.Fatalf("stderr=%q", errOut)
	}
}

func TestJSONLSkipContinues(t *testing.T) {
	code, out, errOut := runStream(t, "a", "{\"a\":1}\nbad\n{\"a\":3}\n", defaultMaxRecordBytes, "skip")
	if code != 2 || out != "1\n3\n" {
		t.Fatalf("code=%d out=%q", code, out)
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "invalid-json") {
		t.Fatalf("stderr=%q", errOut)
	}
}

func TestJSONLPhysicalLineNumbers(t *testing.T) {
	code, _, errOut := runStream(t, "a", "{\"a\":1}\n   \nnot-json\n", defaultMaxRecordBytes, "skip")
	if code != 2 {
		t.Fatalf("code=%d", code)
	}
	if !strings.Contains(errOut, "line 3") {
		t.Fatalf("stderr=%q missing physical line number 3", errOut)
	}
}

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	// "{\"a\":1}" is exactly 7 bytes of content.
	code, out, _ := runStream(t, "a", "{\"a\":1}\n", 7, "stop")
	if code != 0 || out != "1\n" {
		t.Fatalf("exact-limit: code=%d out=%q", code, out)
	}
	code, _, errOut := runStream(t, "a", "{\"a\":1}\n", 6, "stop")
	if code != 2 || !strings.Contains(errOut, "record-too-long") {
		t.Fatalf("over-limit: code=%d stderr=%q", code, errOut)
	}
}

func TestJSONLMaxRecordBytesCRLFNotCounted(t *testing.T) {
	// 7 content bytes plus CRLF terminator; the CRLF must not count.
	code, out, errOut := runStream(t, "a", "{\"a\":1}\r\n", 7, "stop")
	if code != 0 || out != "1\n" || errOut != "" {
		t.Fatalf("code=%d out=%q err=%q", code, out, errOut)
	}
}

func TestJSONLLengthCheckedBeforeBlank(t *testing.T) {
	// A whitespace-only record that exceeds the limit is record-too-long,
	// not skipped as blank.
	code, _, errOut := runStream(t, "a", "   \n", 2, "stop")
	if code != 2 || !strings.Contains(errOut, "record-too-long") {
		t.Fatalf("code=%d stderr=%q", code, errOut)
	}
}

func TestJSONLSkipRecoversAfterOverlong(t *testing.T) {
	code, out, errOut := runStream(t, "a", "{\"a\":1}\n{\"a\":123456789}\n{\"a\":2}\n", 10, "skip")
	if code != 2 || out != "1\n2\n" {
		t.Fatalf("code=%d out=%q", code, out)
	}
	if !strings.Contains(errOut, "line 2") || !strings.Contains(errOut, "record-too-long") {
		t.Fatalf("stderr=%q", errOut)
	}
}

func TestJSONLEvaluationError(t *testing.T) {
	code, _, errOut := runStream(t, "length(a)", "{\"a\":1}\n", defaultMaxRecordBytes, "stop")
	if code != 2 || !strings.Contains(errOut, "line 1") || !strings.Contains(errOut, "evaluation-error") {
		t.Fatalf("code=%d stderr=%q", code, errOut)
	}
}

func TestJSONLEncodeFailureExit3(t *testing.T) {
	// sum of two max float64 values overflows to +Inf, which json.Marshal
	// cannot encode.
	code, _, errOut := runStream(t, "sum(a)", "{\"a\":[1e308,1e308]}\n", defaultMaxRecordBytes, "stop")
	if code != 3 {
		t.Fatalf("code=%d stderr=%q", code, errOut)
	}
	if !strings.Contains(errOut, "marshalling") {
		t.Fatalf("stderr=%q missing marshalling", errOut)
	}
}

type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) { return 0, errors.New("write failed") }

func TestJSONLStreamWriteFailure(t *testing.T) {
	var errOut bytes.Buffer
	code := runJSONLStream(mustCompile(t, "a"), strings.NewReader("{\"a\":1}\n"), failingWriter{}, &errOut, defaultMaxRecordBytes, "stop")
	if code != 1 {
		t.Fatalf("code=%d stderr=%q", code, errOut.String())
	}
}

func TestJSONLStreamsBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	var out, errOut bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONLStream(mustCompile(t, "a"), pr, &out, &errOut, defaultMaxRecordBytes, "stop")
	}()

	// Write the first record but keep the pipe open: the result must appear
	// before EOF.
	if _, err := io.WriteString(pw, "{\"a\":1}\n"); err != nil {
		t.Fatalf("write: %v", err)
	}
	deadline := time.After(2 * time.Second)
	for !strings.Contains(out.String(), "1\n") {
		select {
		case <-deadline:
			t.Fatal("no output before EOF")
		default:
			time.Sleep(time.Millisecond)
		}
	}

	if _, err := io.WriteString(pw, "{\"a\":2}\n"); err != nil {
		t.Fatalf("write: %v", err)
	}
	pw.Close()
	if code := <-done; code != 0 {
		t.Fatalf("code=%d stderr=%q", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("output=%q", out.String())
	}
}

type errorReader struct{ err error }

func (r errorReader) Read(p []byte) (int, error) { return 0, r.err }

func TestJSONLStreamReadFailure(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONLStream(mustCompile(t, "a"), errorReader{err: errors.New("read failed")}, &out, &errOut, defaultMaxRecordBytes, "stop")
	if code != 1 {
		t.Fatalf("code=%d stderr=%q", code, errOut.String())
	}
}

func TestReadJSONLLine(t *testing.T) {
	cases := []struct {
		name       string
		in         string
		max        int
		wantLine   string
		wantTooLong bool
	}{
		{"lf", "abc\n", 10, "abc", false},
		{"crlf", "abc\r\n", 10, "abc", false},
		{"no newline", "abc", 10, "abc", false},
		{"exact limit", "abc\n", 3, "abc", false},
		{"over limit", "abcd\n", 3, "", true},
		{"crlf not counted", "abc\r\n", 3, "abc", false},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			br := bufio.NewReaderSize(strings.NewReader(tc.in), 64*1024)
			content, tooLong, done, err := readJSONLLine(br, tc.max)
			if err != nil {
				t.Fatalf("err=%v", err)
			}
			if done {
				t.Fatalf("unexpected done")
			}
			if tooLong != tc.wantTooLong {
				t.Fatalf("tooLong=%v want %v", tooLong, tc.wantTooLong)
			}
			if string(content) != tc.wantLine {
				t.Fatalf("content=%q want %q", content, tc.wantLine)
			}
		})
	}
}

func TestReadJSONLLineDone(t *testing.T) {
	br := bufio.NewReaderSize(strings.NewReader("abc\n"), 64*1024)
	if _, _, done, err := readJSONLLine(br, 100); err != nil || done {
		t.Fatalf("first read: done=%v err=%v", done, err)
	}
	_, _, done, err := readJSONLLine(br, 100)
	if err != nil || !done {
		t.Fatalf("second read: done=%v err=%v", done, err)
	}
}

func TestReadJSONLLineDiscardsOverlong(t *testing.T) {
	// A line far longer than the limit is discarded without buffering the
	// whole line; a following line is still read correctly.
	long := strings.Repeat("x", 200*1024)
	br := bufio.NewReaderSize(strings.NewReader(long+"\nnext\n"), 64*1024)
	content, tooLong, _, err := readJSONLLine(br, 1024)
	if err != nil || !tooLong || content != nil {
		t.Fatalf("content=%q tooLong=%v err=%v", content, tooLong, err)
	}
	content, tooLong, _, err = readJSONLLine(br, 1024)
	if err != nil || tooLong || string(content) != "next" {
		t.Fatalf("content=%q tooLong=%v err=%v", content, tooLong, err)
	}
}

// ---- CLI-level tests (context builders + stdio capture) ----

func newJPApp() *cli.App {
	app := cli.NewApp()
	app.Name = "jp"
	app.Flags = []cli.Flag{
		cli.BoolFlag{Name: "compact, c", Usage: "Produce compact JSON output that omits nonessential whitespace."},
		cli.StringFlag{Name: "filename, f", Usage: "Read input JSON from a file instead of stdin."},
		cli.StringFlag{Name: "expr-file, e", Usage: "Read JMESPath expression from the specified file."},
		cli.BoolFlag{Name: "unquoted, u", Usage: "If the final result is a string, it will be printed without quotes.", EnvVar: "JP_UNQUOTED"},
		cli.BoolFlag{Name: "ast", Usage: "Only print the AST of the parsed expression."},
		cli.BoolFlag{Name: "jsonl", Usage: "Treat input as JSON Lines."},
		cli.StringFlag{Name: "on-error", Value: "stop", Usage: "JSON Lines error policy."},
		cli.IntFlag{Name: "max-record-bytes", Value: defaultMaxRecordBytes, Usage: "JSON Lines maximum record length in bytes."},
	}
	return app
}

func newJPContext(args ...string) (*cli.App, *cli.Context) {
	app := newJPApp()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	_ = set.Parse(args)
	return app, cli.NewContext(app, set, nil)
}

// runWithIO swaps os.Stdin/os.Stdout/os.Stderr for the duration of run so that
// functions reading/writing process stdio can be exercised in-process. The
// stdio file handles are restored before reading the captured output.
func runWithIO(t *testing.T, stdin string, run func() int) (code int, stdout, stderr string) {
	t.Helper()
	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr

	inR, inW, err := os.Pipe()
	if err != nil {
		t.Fatalf("pipe stdin: %v", err)
	}
	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatalf("pipe stdout: %v", err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatalf("pipe stderr: %v", err)
	}

	os.Stdin, os.Stdout, os.Stderr = inR, outW, errW
	if _, err := inW.WriteString(stdin); err != nil {
		t.Fatalf("write stdin: %v", err)
	}
	inW.Close()

	code = run()

	os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr
	outW.Close()
	errW.Close()
	inR.Close()

	stdoutB, _ := io.ReadAll(outR)
	stderrB, _ := io.ReadAll(errR)
	outR.Close()
	errR.Close()
	return code, string(stdoutB), string(stderrB)
}

func runContext(t *testing.T, stdin string, args []string, fn func(*cli.Context) int) (int, string, string) {
	t.Helper()
	_, ctx := newJPContext(args...)
	return runWithIO(t, stdin, func() int { return fn(ctx) })
}

func TestErrMsg(t *testing.T) {
	code, _, stderr := runWithIO(t, "", func() int { return errMsg("boom %d", 7) })
	if code != 1 {
		t.Fatalf("code=%d", code)
	}
	if !strings.Contains(stderr, "boom 7") {
		t.Fatalf("stderr=%q", stderr)
	}
}

func TestValidateJSONLOptions(t *testing.T) {
	cases := []struct {
		name    string
		args    []string
		env     map[string]string
		want    int
		wantErr string
	}{
		{"valid without jsonl", []string{}, nil, 0, ""},
		{"on-error requires jsonl", []string{"--on-error=skip"}, nil, 1, "--jsonl"},
		{"max-record-bytes requires jsonl", []string{"--max-record-bytes=16"}, nil, 1, "--jsonl"},
		{"jsonl conflicts ast", []string{"--jsonl", "--ast"}, nil, 1, "--ast"},
		{"jsonl conflicts unquoted flag", []string{"--jsonl", "--unquoted"}, nil, 1, "--unquoted"},
		{"jsonl conflicts unquoted env", []string{"--jsonl"}, map[string]string{"JP_UNQUOTED": "true"}, 1, "--unquoted"},
		{"invalid on-error", []string{"--jsonl", "--on-error=bogus"}, nil, 1, "--on-error"},
		{"max-record-bytes below range", []string{"--jsonl", "--max-record-bytes=0"}, nil, 1, "--max-record-bytes"},
		{"max-record-bytes above range", []string{"--jsonl", "--max-record-bytes=67108865"}, nil, 1, "--max-record-bytes"},
		{"valid jsonl", []string{"--jsonl", "--on-error=skip", "--max-record-bytes=123"}, nil, 0, ""},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			for k, v := range tc.env {
				os.Setenv(k, v)
				defer os.Unsetenv(k)
			}
			_, ctx := newJPContext(tc.args...)
			code, _, stderr := runWithIO(t, "", func() int { return validateJSONLOptions(ctx) })
			if code != tc.want {
				t.Fatalf("code=%d want %d stderr=%q", code, tc.want, stderr)
			}
			if tc.wantErr != "" && !strings.Contains(stderr, tc.wantErr) {
				t.Fatalf("stderr=%q missing %q", stderr, tc.wantErr)
			}
		})
	}
}

func TestJSONLExpression(t *testing.T) {
	dir := t.TempDir()
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("a"), 0o644); err != nil {
		t.Fatalf("write expr: %v", err)
	}

	_, ctx := newJPContext("--expr-file", exprFile)
	if expr, code := jsonlExpression(ctx); code != 0 || expr != "a" {
		t.Fatalf("expr=%q code=%d", expr, code)
	}

	_, ctx = newJPContext("--expr-file", filepath.Join(dir, "missing"))
	if _, code := jsonlExpression(ctx); code != 1 {
		t.Fatalf("missing expr-file code=%d", code)
	}

	_, ctx = newJPContext()
	if _, code := jsonlExpression(ctx); code != 1 {
		t.Fatalf("no args code=%d", code)
	}

	_, ctx = newJPContext("foo")
	if expr, code := jsonlExpression(ctx); code != 0 || expr != "foo" {
		t.Fatalf("expr=%q code=%d", expr, code)
	}
}

func TestRunJSONL(t *testing.T) {
	if code, _, _ := runContext(t, "", []string{"--jsonl"}, runJSONL); code != 1 {
		t.Fatalf("no expression code=%d", code)
	}
	if code, _, _ := runContext(t, "{\"a\":1}\n", []string{"--jsonl", "bax[expre]ssion"}, runJSONL); code != 1 {
		t.Fatalf("compile error code=%d", code)
	}
	if code, _, _ := runContext(t, "", []string{"--jsonl", "--filename", "/nonexistent/jsonl", "a"}, runJSONL); code != 1 {
		t.Fatalf("missing input file code=%d", code)
	}
	code, out, _ := runContext(t, "{\"a\":1}\n{\"a\":2}\n", []string{"--jsonl", "a"}, runJSONL)
	if code != 0 || out != "1\n2\n" {
		t.Fatalf("stdin code=%d out=%q", code, out)
	}
	inFile := filepath.Join(t.TempDir(), "in")
	if err := os.WriteFile(inFile, []byte("{\"a\":1}\n{\"a\":2}\n"), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	code, out, _ = runContext(t, "", []string{"--jsonl", "--filename", inFile, "a"}, runJSONL)
	if code != 0 || out != "1\n2\n" {
		t.Fatalf("file code=%d out=%q", code, out)
	}
}

func TestRunMainOldMode(t *testing.T) {
	dir := t.TempDir()

	// Invalid option combination fails before processing input.
	code, _, stderr := runContext(t, "{\"a\":1}\n", []string{"--on-error=skip", "a"}, runMain)
	if code != 1 || !strings.Contains(stderr, "--jsonl") {
		t.Fatalf("code=%d stderr=%q", code, stderr)
	}

	// JSON Lines routing through runMain.
	inFile := filepath.Join(dir, "in.jsonl")
	if err := os.WriteFile(inFile, []byte("{\"a\":1}\n{\"a\":2}\n"), 0o644); err != nil {
		t.Fatalf("write input: %v", err)
	}
	code, out, _ := runContext(t, "", []string{"--jsonl", "--filename", inFile, "a"}, runMain)
	if code != 0 || out != "1\n2\n" {
		t.Fatalf("jsonl route code=%d out=%q", code, out)
	}

	// Expression file path.
	exprFile := filepath.Join(dir, "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0o644); err != nil {
		t.Fatalf("write expr: %v", err)
	}
	code, out, _ = runContext(t, "{\"foo\":\"bar\"}\n", []string{"--expr-file", exprFile}, runMain)
	if code != 0 || out != "\"bar\"\n" {
		t.Fatalf("expr-file code=%d out=%q", code, out)
	}

	// Missing expression.
	if code, _, _ := runContext(t, "{\"foo\":\"bar\"}\n", []string{}, runMain); code != 1 {
		t.Fatalf("missing expression code=%d", code)
	}

	// AST success.
	code, out, _ = runContext(t, "", []string{"--ast", "foo"}, runMain)
	if code != 0 || !strings.Contains(out, "ASTField") || !strings.Contains(out, "foo") {
		t.Fatalf("ast code=%d out=%q", code, out)
	}

	// AST syntax error.
	if code, _, _ := runContext(t, "", []string{"--ast", "bax[expre]ssion"}, runMain); code != 1 {
		t.Fatalf("ast syntax code=%d", code)
	}

	// Missing input file in legacy mode.
	if code, _, _ := runContext(t, "", []string{"--filename", filepath.Join(dir, "missing.json"), "foo"}, runMain); code != 1 {
		t.Fatalf("missing input file code=%d", code)
	}

	// Invalid input JSON (file path).
	badFile := filepath.Join(dir, "bad.json")
	if err := os.WriteFile(badFile, []byte("not-json"), 0o644); err != nil {
		t.Fatalf("write bad input: %v", err)
	}
	if code, _, _ := runContext(t, "", []string{"--filename", badFile, "foo"}, runMain); code != 2 {
		t.Fatalf("bad input code=%d", code)
	}

	// Stdin input, string result (default output).
	code, out, _ = runContext(t, "{\"foo\":\"bar\"}\n", []string{"foo"}, runMain)
	if code != 0 || out != "\"bar\"\n" {
		t.Fatalf("stdin code=%d out=%q", code, out)
	}

	// Unquoted string output.
	code, out, _ = runContext(t, "{\"foo\":\"bar\"}\n", []string{"--unquoted", "foo"}, runMain)
	if code != 0 || out != "bar\n" {
		t.Fatalf("unquoted code=%d out=%q", code, out)
	}

	// Compact output.
	code, out, _ = runContext(t, "{\"foo\":{\"bar\":\"baz\"}}\n", []string{"--compact", "foo"}, runMain)
	if code != 0 || out != "{\"bar\":\"baz\"}\n" {
		t.Fatalf("compact code=%d out=%q", code, out)
	}

	// Non-compact output is indented.
	code, out, _ = runContext(t, "{\"foo\":{\"bar\":\"baz\"}}\n", []string{"foo"}, runMain)
	if code != 0 || out != "{\n  \"bar\": \"baz\"\n}\n" {
		t.Fatalf("indented code=%d out=%q", code, out)
	}

	// JMESPath syntax error in legacy mode.
	if code, _, _ := runContext(t, "{\"foo\":\"bar\"}\n", []string{"bax[expre]ssion"}, runMain); code != 1 {
		t.Fatalf("search syntax code=%d", code)
	}

	// JMESPath evaluation error in legacy mode.
	if code, _, _ := runContext(t, "{\"a\":1}\n", []string{"length(a)"}, runMain); code != 1 {
		t.Fatalf("search eval code=%d", code)
	}
}

func TestJSONLSkipEvaluationError(t *testing.T) {
	code, out, errOut := runStream(t, "length(a)", "{\"a\":1}\n{\"a\":[1]}\n", defaultMaxRecordBytes, "skip")
	if code != 2 || out != "1\n" {
		t.Fatalf("code=%d out=%q", code, out)
	}
	if !strings.Contains(errOut, "evaluation-error") {
		t.Fatalf("stderr=%q missing evaluation-error", errOut)
	}
}

type newlineFailingWriter struct{ writes int }

func (w *newlineFailingWriter) Write(p []byte) (int, error) {
	w.writes++
	if w.writes >= 2 {
		return 0, errors.New("newline write failed")
	}
	return len(p), nil
}

func TestJSONLStreamNewlineWriteFailure(t *testing.T) {
	var errOut bytes.Buffer
	code := runJSONLStream(mustCompile(t, "a"), strings.NewReader("{\"a\":1}\n"), &newlineFailingWriter{}, &errOut, defaultMaxRecordBytes, "stop")
	if code != 1 {
		t.Fatalf("code=%d stderr=%q", code, errOut.String())
	}
}

func TestJSONLDiagnosticEmptyDetail(t *testing.T) {
	var buf bytes.Buffer
	jsonlDiagnostic(&buf, "invalid-json", 3, "")
	if s := buf.String(); !strings.Contains(s, "line 3") || !strings.Contains(s, "invalid-json") {
		t.Fatalf("stderr=%q", s)
	}
}
