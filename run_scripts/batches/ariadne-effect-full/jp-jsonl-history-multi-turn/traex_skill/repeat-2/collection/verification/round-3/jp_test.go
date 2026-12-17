package main

import (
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
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		return "", err.Error(), 1
	}
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader(input), &out, &errOut, compiled, onError)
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
	code := processJSONL(failingReader{}, &out, &errOut, compiled, "skip")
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
	code := processJSONL(strings.NewReader("{\"a\":1}\n"), failingWriter{}, &errOut, compiled, "skip")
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
		done <- processJSONL(pr, &out, io.Discard, compiled, "stop")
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

func newTestJSONLContext(t *testing.T, filename, onError string) *cli.Context {
	t.Helper()
	fs := flag.NewFlagSet("test", flag.ContinueOnError)
	fs.String("filename", "", "")
	fs.String("on-error", "stop", "")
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

	ctx := newTestJSONLContext(t, path, "")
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
	ctx := newTestJSONLContext(t, "", "")
	stdout, stderr := captureStdoutStderr(t, func() {
		if code := runJSONL(ctx, "bax[expre]ssion"); code == 0 {
			t.Fatalf("runJSONL code = 0, want non-zero")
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
	ctx := newTestJSONLContext(t, "", "bogus")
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
