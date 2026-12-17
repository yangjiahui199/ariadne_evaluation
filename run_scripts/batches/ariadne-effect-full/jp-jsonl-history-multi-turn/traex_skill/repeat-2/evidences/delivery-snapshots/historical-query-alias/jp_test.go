package main

import (
	"bufio"
	"bytes"
	"flag"
	"io"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

func mustCompileJSONL(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("compile %q: %s", expression, err)
	}
	return compiled
}

func runProcessJSONL(expression, input string) (string, string, int) {
	return runProcessJSONLMode(expression, input, "stop")
}

func runProcessJSONLMode(expression, input, onError string) (string, string, int) {
	return runProcessJSONLModeBytes(expression, input, onError, maxRecordBytesDefault)
}

func runProcessJSONLModeBytes(expression, input, onError string, maxBytes int) (string, string, int) {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		return "", err.Error(), 1
	}
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader(input), &out, &errOut, compiled, onError, maxBytes)
	return out.String(), errOut.String(), code
}

func TestProcessJSONLBasic(t *testing.T) {
	out, errOut, code := runProcessJSONL("a", "{\"a\":1}\n{\"a\":2}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "1\n2\n" {
		t.Fatalf("out = %q, want %q", out, "1\n2\n")
	}
}

func TestProcessJSONLNullResult(t *testing.T) {
	out, errOut, code := runProcessJSONL("missing", "{\"a\":1}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("out = %q, want %q", out, "null\n")
	}
}

func TestProcessJSONLNullLine(t *testing.T) {
	out, errOut, code := runProcessJSONL("@", "null\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "null\n" {
		t.Fatalf("out = %q, want %q", out, "null\n")
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	out, errOut, code := runProcessJSONL("a", "{\"a\":1}\n\n  \n{\"a\":2}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "1\n2\n" {
		t.Fatalf("out = %q, want %q", out, "1\n2\n")
	}
}

func TestProcessJSONLLineEndings(t *testing.T) {
	tests := []struct {
		name  string
		input string
		want  string
	}{
		{"LF", "{\"a\":1}\n{\"a\":2}\n", "1\n2\n"},
		{"CRLF", "{\"a\":1}\r\n{\"a\":2}\r\n", "1\n2\n"},
		{"mixed", "{\"a\":1}\n{\"a\":2}\r\n{\"a\":3}\n", "1\n2\n3\n"},
		{"no trailing newline", "{\"a\":1}\n{\"a\":2}", "1\n2\n"},
		{"CRLF no trailing newline", "{\"a\":1}\r\n{\"a\":2}", "1\n2\n"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, errOut, code := runProcessJSONL("a", tt.input)
			if code != 0 {
				t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
			}
			if out != tt.want {
				t.Fatalf("out = %q, want %q", out, tt.want)
			}
		})
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	out, errOut, code := runProcessJSONL("a", "")
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty output", out)
	}
}

func TestProcessJSONLBadJSONStops(t *testing.T) {
	out, errOut, code := runProcessJSONL("a", "{\"a\":1}\nnot-json\n{\"a\":3}\n")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "1\n" {
		t.Fatalf("out = %q, want %q (must stop before later lines)", out, "1\n")
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want mention of line 2", errOut)
	}
}

func TestProcessJSONLBadJSONLineNumberCountsBlankLines(t *testing.T) {
	out, errOut, code := runProcessJSONL("a", "{\"a\":1}\n\nnot-json\n")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "1\n" {
		t.Fatalf("out = %q, want %q", out, "1\n")
	}
	if !strings.Contains(errOut, "line 3") {
		t.Fatalf("stderr = %q, want mention of physical line 3", errOut)
	}
}

func TestProcessJSONLMultipleValuesOnLine(t *testing.T) {
	out, errOut, code := runProcessJSONL("a", "{\"a\":1}{\"a\":2}\n")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want mention of line 1", errOut)
	}
}

func TestProcessJSONLTrailingGarbage(t *testing.T) {
	out, errOut, code := runProcessJSONL("a", "{\"a\":1} trailing\n")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want mention of line 1", errOut)
	}
}

func TestProcessJSONLEvaluationErrorStop(t *testing.T) {
	out, errOut, code := runProcessJSONL("sort(@)", "{\"a\":1}\n[2,1]\n")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want mention of line 1", errOut)
	}
}

func TestProcessJSONLOnErrorSkip(t *testing.T) {
	out, errOut, code := runProcessJSONLMode("a", "{\"a\":1}\nnot-json\n{\"a\":3}\n", "skip")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "1\n3\n" {
		t.Fatalf("out = %q, want %q", out, "1\n3\n")
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want mention of line 2", errOut)
	}
}

func TestProcessJSONLOnErrorSkipEvaluationError(t *testing.T) {
	out, errOut, code := runProcessJSONLMode("sort(@)", "{\"a\":1}\n[2,1]\n", "skip")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "[1,2]\n" {
		t.Fatalf("out = %q, want %q", out, "[1,2]\n")
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want mention of line 1", errOut)
	}
}

type failingReader struct{}

func (failingReader) Read(p []byte) (int, error) {
	return 0, io.ErrUnexpectedEOF
}

type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) {
	return 0, io.ErrClosedPipe
}

func TestProcessJSONLReadError(t *testing.T) {
	compiled := mustCompileJSONL(t, "a")
	var out, errOut bytes.Buffer
	code := processJSONL(failingReader{}, &out, &errOut, compiled, "skip", maxRecordBytesDefault)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if out.String() != "" {
		t.Fatalf("out = %q, want empty", out.String())
	}
}

func TestProcessJSONLWriteError(t *testing.T) {
	compiled := mustCompileJSONL(t, "a")
	var errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{\"a\":1}\n"), failingWriter{}, &errOut, compiled, "skip", maxRecordBytesDefault)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

type lockedBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *lockedBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *lockedBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

func TestProcessJSONLStreamsBeforeInputClosed(t *testing.T) {
	compiled := mustCompileJSONL(t, "a")
	pr, pw := io.Pipe()
	var out lockedBuffer

	done := make(chan int, 1)
	go func() {
		done <- processJSONL(pr, &out, io.Discard, compiled, "stop", maxRecordBytesDefault)
	}()

	// Write a complete record but keep the pipe open.
	if _, err := pw.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatalf("write: %s", err)
	}

	deadline := time.Now().Add(2 * time.Second)
	for out.String() == "" && time.Now().Before(deadline) {
		time.Sleep(time.Millisecond)
	}
	if out.String() == "" {
		t.Fatalf("expected record to be emitted while input is still open")
	}

	if _, err := pw.Write([]byte("{\"a\":2}\n")); err != nil {
		t.Fatalf("write: %s", err)
	}
	pw.Close()

	if code := <-done; code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("out = %q, want %q", got, want)
	}
}

func newTestJSONLContext(t *testing.T, filename, onError, maxRecordBytes string) *cli.Context {
	t.Helper()
	fs := flag.NewFlagSet("test", flag.ContinueOnError)
	fs.String("filename", "", "")
	fs.String("on-error", "stop", "")
	fs.String("max-record-bytes", "1048576", "")
	if filename != "" {
		if err := fs.Set("filename", filename); err != nil {
			t.Fatalf("set filename: %s", err)
		}
	}
	if onError != "" {
		if err := fs.Set("on-error", onError); err != nil {
			t.Fatalf("set on-error: %s", err)
		}
	}
	if maxRecordBytes != "" {
		if err := fs.Set("max-record-bytes", maxRecordBytes); err != nil {
			t.Fatalf("set max-record-bytes: %s", err)
		}
	}
	return cli.NewContext(cli.NewApp(), fs, nil)
}

func captureStdoutStderr(t *testing.T, fn func()) (string, string) {
	t.Helper()
	oldOut, oldErr := os.Stdout, os.Stderr
	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatalf("pipe: %s", err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatalf("pipe: %s", err)
	}
	os.Stdout, os.Stderr = outW, errW
	defer func() {
		os.Stdout, os.Stderr = oldOut, oldErr
	}()

	fn()

	outW.Close()
	errW.Close()
	outBytes, _ := io.ReadAll(outR)
	errBytes, _ := io.ReadAll(errR)
	return string(outBytes), string(errBytes)
}

func TestRunJSONLFromFile(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(path, []byte("{\"a\":1}\n\n{\"a\":2}\n"), 0644); err != nil {
		t.Fatalf("write file: %s", err)
	}

	ctx := newTestJSONLContext(t, path, "", "")
	stdout, stderr := captureStdoutStderr(t, func() {
		if code := runJSONL(ctx, "a"); code != 0 {
			t.Fatalf("runJSONL code = %d, want 0", code)
		}
	})
	if stdout != "1\n2\n" {
		t.Fatalf("stdout = %q, want %q; stderr = %q", stdout, "1\n2\n", stderr)
	}
}

func TestRunJSONLBadExpression(t *testing.T) {
	ctx := newTestJSONLContext(t, "", "", "")
	stdout, stderr := captureStdoutStderr(t, func() {
		if code := runJSONL(ctx, "bax[expre]ssion"); code != 1 {
			t.Fatalf("runJSONL code = %d, want 1", code)
		}
	})
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if stderr == "" {
		t.Fatalf("expected error message on stderr")
	}
}

func TestRunJSONLInvalidOnError(t *testing.T) {
	ctx := newTestJSONLContext(t, "", "bogus", "")
	stdout, stderr := captureStdoutStderr(t, func() {
		if code := runJSONL(ctx, "a"); code != 1 {
			t.Fatalf("runJSONL code = %d, want 1", code)
		}
	})
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if stderr == "" {
		t.Fatalf("expected error message on stderr")
	}
}

func TestRunJSONLInvalidMaxRecordBytes(t *testing.T) {
	for _, value := range []string{"0", "67108865", "abc"} {
		t.Run(value, func(t *testing.T) {
			ctx := newTestJSONLContext(t, "", "", value)
			stdout, stderr := captureStdoutStderr(t, func() {
				if code := runJSONL(ctx, "a"); code != 1 {
					t.Fatalf("runJSONL code = %d, want 1", code)
				}
			})
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if stderr == "" {
				t.Fatalf("expected error message on stderr")
			}
		})
	}
}

func newRunMainContext(t *testing.T, jsonl bool, onError, maxRecordBytes string) *cli.Context {
	t.Helper()
	fs := flag.NewFlagSet("test", flag.ContinueOnError)
	fs.Bool("jsonl", false, "")
	fs.String("on-error", "stop", "")
	fs.String("max-record-bytes", "1048576", "")
	if jsonl {
		if err := fs.Set("jsonl", "true"); err != nil {
			t.Fatalf("set jsonl: %s", err)
		}
	}
	if onError != "" {
		if err := fs.Set("on-error", onError); err != nil {
			t.Fatalf("set on-error: %s", err)
		}
	}
	if maxRecordBytes != "" {
		if err := fs.Set("max-record-bytes", maxRecordBytes); err != nil {
			t.Fatalf("set max-record-bytes: %s", err)
		}
	}
	return cli.NewContext(cli.NewApp(), fs, nil)
}

func TestRunMainRejectsJSONLOnlyFlags(t *testing.T) {
	tests := []struct {
		name           string
		onError        string
		maxRecordBytes string
	}{
		{"on-error", "skip", ""},
		{"max-record-bytes", "", "12345"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			ctx := newRunMainContext(t, false, tt.onError, tt.maxRecordBytes)
			stdout, stderr := captureStdoutStderr(t, func() {
				if code := runMain(ctx); code != 1 {
					t.Fatalf("runMain code = %d, want 1", code)
				}
			})
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if stderr == "" {
				t.Fatalf("expected error message on stderr")
			}
		})
	}
}

func TestProcessJSONLMaxRecordBytesBoundary(t *testing.T) {
	out, errOut, code := runProcessJSONLModeBytes("@", "12345\n", "stop", 5)
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "12345\n" {
		t.Fatalf("out = %q, want %q", out, "12345\n")
	}

	out, errOut, code = runProcessJSONLModeBytes("@", "123456\n", "stop", 5)
	if code != 2 {
		t.Fatalf("code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want mention of line 1", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesCRLF(t *testing.T) {
	out, errOut, code := runProcessJSONLModeBytes("@", "12345\r\n", "stop", 5)
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "12345\n" {
		t.Fatalf("out = %q, want %q", out, "12345\n")
	}

	out, errOut, code = runProcessJSONLModeBytes("@", "123456\r\n", "stop", 5)
	if code != 2 {
		t.Fatalf("code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
}

func TestProcessJSONLMaxRecordBytesBlankLine(t *testing.T) {
	// A blank line within the limit is skipped.
	out, errOut, code := runProcessJSONLModeBytes("@", "     \n", "stop", 5)
	if code != 0 {
		t.Fatalf("code = %d, want 0; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}

	// A blank line over the limit is length-checked first and reported.
	out, errOut, code = runProcessJSONLModeBytes("@", "      \n", "stop", 5)
	if code != 2 {
		t.Fatalf("code = %d, want 2; stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("out = %q, want empty", out)
	}
	if !strings.Contains(errOut, "line 1") {
		t.Fatalf("stderr = %q, want mention of line 1", errOut)
	}
}

func TestProcessJSONLMaxRecordBytesSkipRecovery(t *testing.T) {
	big := strings.Repeat("x", 10000)
	input := "123\n" + big + "\n789\n"
	out, errOut, code := runProcessJSONLModeBytes("@", input, "skip", 5)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out != "123\n789\n" {
		t.Fatalf("out = %q, want %q", out, "123\n789\n")
	}
	if !strings.Contains(errOut, "line 2") {
		t.Fatalf("stderr = %q, want mention of line 2", errOut)
	}
}

func TestReadRecordChunkBoundary(t *testing.T) {
	maxBytes := 5000
	content := strings.Repeat("a", maxBytes)
	r := bufio.NewReader(strings.NewReader(content + "\n"))
	got, over, err := readRecord(r, maxBytes)
	if err != nil {
		t.Fatalf("err = %v", err)
	}
	if over {
		t.Fatalf("over = true, want false")
	}
	if len(got) != maxBytes {
		t.Fatalf("len = %d, want %d", len(got), maxBytes)
	}

	overContent := strings.Repeat("a", maxBytes+1)
	r2 := bufio.NewReader(strings.NewReader(overContent + "\n"))
	got2, over2, err2 := readRecord(r2, maxBytes)
	if err2 != nil {
		t.Fatalf("err = %v", err2)
	}
	if !over2 {
		t.Fatalf("over = false, want true")
	}
	if got2 != nil {
		t.Fatalf("got = %d bytes, want nil", len(got2))
	}
}

func TestReadRecordCRLFAtChunkBoundary(t *testing.T) {
	maxBytes := 4096
	content := strings.Repeat("a", maxBytes)
	r := bufio.NewReaderSize(strings.NewReader(content+"\r\n"), 4096)
	got, over, err := readRecord(r, maxBytes)
	if err != nil {
		t.Fatalf("err = %v", err)
	}
	if over {
		t.Fatalf("over = true, want false")
	}
	if string(got) != content {
		t.Fatalf("got len = %d, want %d", len(got), maxBytes)
	}
}

func newRunMainTestContext(t *testing.T, flags map[string]string, args ...string) *cli.Context {
	t.Helper()
	fs := flag.NewFlagSet("test", flag.ContinueOnError)
	fs.Bool("jsonl", false, "")
	fs.Bool("ast", false, "")
	fs.Bool("unquoted", false, "")
	fs.String("expr-file", "", "")
	fs.String("filename", "", "")
	fs.String("on-error", "stop", "")
	fs.String("max-record-bytes", "1048576", "")
	fs.String("query-alias", "", "")
	for name, value := range flags {
		if err := fs.Set(name, value); err != nil {
			t.Fatalf("set %s: %s", name, err)
		}
	}
	if len(args) > 0 {
		if err := fs.Parse(args); err != nil {
			t.Fatalf("parse args: %s", err)
		}
	}
	return cli.NewContext(cli.NewApp(), fs, nil)
}

func TestRunMainJSONLUsageErrors(t *testing.T) {
	tests := []struct {
		name  string
		flags map[string]string
		args  []string
	}{
		{"both entries", map[string]string{"jsonl": "true", "expr-file": "expr.txt"}, []string{"a"}},
		{"ast", map[string]string{"jsonl": "true", "ast": "true"}, []string{"a"}},
		{"unquoted", map[string]string{"jsonl": "true", "unquoted": "true"}, []string{"a"}},
		{"unknown query alias", map[string]string{"jsonl": "true", "query-alias": "alias_k001"}, nil},
		{"query alias plus positional", map[string]string{"jsonl": "true", "query-alias": "alias_k037"}, []string{"a"}},
		{"query alias plus expr file", map[string]string{"jsonl": "true", "query-alias": "alias_k037", "expr-file": "expr.txt"}, nil},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			ctx := newRunMainTestContext(t, tt.flags, tt.args...)
			stdout, stderr := captureStdoutStderr(t, func() {
				if code := runMain(ctx); code != 1 {
					t.Fatalf("runMain code = %d, want 1", code)
				}
			})
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if stderr == "" {
				t.Fatalf("expected error message on stderr")
			}
		})
	}
}

func TestQueryAliasesMapping(t *testing.T) {
	want := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	if len(queryAliases) != len(want) {
		t.Fatalf("queryAliases has %d entries, want %d", len(queryAliases), len(want))
	}
	for name, expr := range want {
		if got := queryAliases[name]; got != expr {
			t.Errorf("queryAliases[%q] = %q, want %q", name, got, expr)
		}
	}
}

func TestRunMainRejectsQueryAliasWithoutJSONL(t *testing.T) {
	ctx := newRunMainTestContext(t, map[string]string{"query-alias": "alias_k037"})
	stdout, stderr := captureStdoutStderr(t, func() {
		if code := runMain(ctx); code != 1 {
			t.Fatalf("runMain code = %d, want 1", code)
		}
	})
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if stderr == "" {
		t.Fatalf("expected error message on stderr")
	}
}

func TestRunMainJSONLSyntaxError(t *testing.T) {
	ctx := newRunMainTestContext(t, map[string]string{"jsonl": "true"}, "bad[expr")
	stdout, stderr := captureStdoutStderr(t, func() {
		if code := runMain(ctx); code != 1 {
			t.Fatalf("runMain code = %d, want 1", code)
		}
	})
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if stderr == "" {
		t.Fatalf("expected error message on stderr")
	}
}
