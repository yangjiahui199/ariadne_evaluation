package main

import (
	"bufio"
	"bytes"
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// jpBinPath is the path to a real jp binary built in a temporary directory by
// TestMain.  The integration tests below exercise the executable end to end,
// including its streaming behavior and exit codes.
var jpBinPath string

func TestMain(m *testing.M) {
	dir, err := os.MkdirTemp("", "jp-integration-*")
	if err != nil {
		fmt.Fprintf(os.Stderr, "creating temp dir: %v\n", err)
		os.Exit(1)
	}
	jpBinPath = filepath.Join(dir, "jp")
	if out, err := exec.Command("go", "build", "-o", jpBinPath, ".").CombinedOutput(); err != nil {
		fmt.Fprintf(os.Stderr, "building jp: %v\n%s\n", err, out)
		os.RemoveAll(dir)
		os.Exit(1)
	}
	code := m.Run()
	os.RemoveAll(dir)
	os.Exit(code)
}

// readLineWithTimeout reads one line from r, failing if it takes longer than
// timeout.  The returned error distinguishes a timeout from a read error.
func readLineWithTimeout(r *bufio.Reader, timeout time.Duration) (string, error) {
	type result struct {
		line string
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		line, err := r.ReadString('\n')
		ch <- result{line: line, err: err}
	}()

	select {
	case res := <-ch:
		return res.line, res.err
	case <-time.After(timeout):
		return "", fmt.Errorf("timed out waiting for output")
	}
}

// TestJSONLStreamsFirstRecordWhileStdinOpen writes a single complete record,
// keeps stdin open, and asserts that the first result is readable before any
// further input (or EOF) is delivered.
func TestJSONLStreamsFirstRecordWhileStdinOpen(t *testing.T) {
	cmd := exec.Command(jpBinPath, "--jsonl", "a")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		t.Fatalf("start: %v", err)
	}
	defer func() {
		_ = stdin.Close()
		if cmd.Process != nil {
			_ = cmd.Process.Kill()
		}
		_, _ = io.ReadAll(stdout)
	}()

	// Write the first complete record, but do not close stdin.
	if _, err := stdin.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatalf("write first record: %v", err)
	}

	reader := bufio.NewReader(stdout)
	first, err := readLineWithTimeout(reader, 5*time.Second)
	if err != nil {
		t.Fatalf("read first record while stdin is still open: %v (stderr=%q)", err, stderr.String())
	}
	if got, want := strings.TrimRight(first, "\r\n"), "1"; got != want {
		t.Fatalf("first output = %q, want %q", got, want)
	}

	// stdin is still open here.  Deliver a second record and then close it.
	if _, err := stdin.Write([]byte("{\"a\":2}\n")); err != nil {
		t.Fatalf("write second record: %v", err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}

	rest, err := io.ReadAll(reader)
	if err != nil {
		t.Fatalf("read remaining output: %v", err)
	}
	if got, want := string(rest), "2\n"; got != want {
		t.Fatalf("remaining output = %q, want %q", got, want)
	}

	if err := cmd.Wait(); err != nil {
		t.Fatalf("wait: %v (stderr=%q)", err, stderr.String())
	}
}

// TestJSONLSkipOverlongLineRecovery verifies that, in skip mode, an over-length
// record is reported with its physical line number (counting blank lines) and
// that the next normal record is still processed, with a final exit code of 2.
func TestJSONLSkipOverlongLineRecovery(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, jpBinPath, "--jsonl", "--on-error=skip", "--max-record-bytes=5", "@")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		t.Fatalf("start: %v", err)
	}
	defer func() {
		_ = stdin.Close()
		if cmd.Process != nil {
			_ = cmd.Process.Kill()
		}
	}()

	// Physical lines: 1 "123", 2 blank, 3 over-length, 4 "789".
	input := "123\n\n" + strings.Repeat("x", 1000) + "\n789\n"
	if _, err := stdin.Write([]byte(input)); err != nil {
		t.Fatalf("write input: %v", err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatalf("close stdin: %v", err)
	}

	err = cmd.Wait()
	var exitErr *exec.ExitError
	if !errors.As(err, &exitErr) {
		t.Fatalf("wait err = %v, want exit code 2", err)
	}
	if got := exitErr.ExitCode(); got != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", got, stderr.String())
	}
	if got, want := stdout.String(), "123\n789\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if !strings.Contains(stderr.String(), "line 3") {
		t.Fatalf("stderr = %q, want mention of physical line 3", stderr.String())
	}
}

// runJPWithInput runs the jp binary with the given arguments, writes input to
// stdin (if any), closes stdin, and returns stdout, stderr, and the exit code.
func runJPWithInput(t *testing.T, input string, args ...string) (stdout, stderr string, exitCode int) {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, jpBinPath, args...)
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	var outBuf, errBuf bytes.Buffer
	cmd.Stdout = &outBuf
	cmd.Stderr = &errBuf
	if err := cmd.Start(); err != nil {
		t.Fatalf("start: %v", err)
	}
	if _, err := io.WriteString(stdin, input); err != nil {
		t.Fatalf("write stdin: %v", err)
	}
	_ = stdin.Close()

	err = cmd.Wait()
	exitCode = 0
	if err != nil {
		var exitErr *exec.ExitError
		if !errors.As(err, &exitErr) {
			t.Fatalf("wait err = %v", err)
		}
		exitCode = exitErr.ExitCode()
	}
	return outBuf.String(), errBuf.String(), exitCode
}

func TestJSONLExprFile(t *testing.T) {
	exprPath := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprPath, []byte("a\n"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}

	stdout, stderr, code := runJPWithInput(t, "{\"a\":1}\n{\"a\":2}\n", "--jsonl", "-e", exprPath)
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "1\n2\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestJSONLUnquotedFalseNotError(t *testing.T) {
	stdout, stderr, code := runJPWithInput(t, "{\"a\":1}\n", "--jsonl", "--unquoted=false", "a")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "1\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestJSONLUsageErrors(t *testing.T) {
	tests := []struct {
		name string
		args []string
	}{
		{"both entries", []string{"--jsonl", "-e", "expr.txt", "a"}},
		{"ast", []string{"--jsonl", "--ast", "a"}},
		{"unquoted", []string{"--jsonl", "--unquoted", "a"}},
		{"syntax error", []string{"--jsonl", "bad[expr"}},
		{"unknown query alias", []string{"--jsonl", "--query-alias", "alias_k001"}},
		{"query alias plus positional", []string{"--jsonl", "--query-alias", "alias_k037", "a"}},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			stdout, stderr, code := runJPWithInput(t, "", tt.args...)
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty", stdout)
			}
			if stderr == "" {
				t.Fatalf("expected error message on stderr")
			}
		})
	}
}

func TestJSONLQueryAlias(t *testing.T) {
	tests := []struct {
		alias string
		field string
	}{
		{"alias_k037", "f_7c63307562bc291e9770d2643d3e8dbc"},
		{"alias_k081", "f_c8720bffcec25512f88bd5f401cb0ed0"},
		{"alias_k109", "f_969998fa68ffb5e4c030958b7bf68743"},
	}
	for _, tt := range tests {
		t.Run(tt.alias, func(t *testing.T) {
			input := fmt.Sprintf(`{"record":{"payload":{"%s":"V"}}}`+"\n", tt.field)
			stdout, stderr, code := runJPWithInput(t, input, "--jsonl", "--query-alias", tt.alias)
			if code != 0 {
				t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
			}
			if got, want := stdout, "\"V\"\n"; got != want {
				t.Fatalf("stdout = %q, want %q", got, want)
			}
		})
	}
}
