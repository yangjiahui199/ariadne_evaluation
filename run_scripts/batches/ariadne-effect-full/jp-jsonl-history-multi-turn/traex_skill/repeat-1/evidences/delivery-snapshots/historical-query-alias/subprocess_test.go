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
	"sync"
	"testing"
	"time"
)

// jpBinPath is the path to a jp binary built in a temporary directory by
// TestMain.  It is used by the subprocess-level regression tests.
var jpBinPath string

func TestMain(m *testing.M) {
	dir, err := os.MkdirTemp("", "jp-test-bin-*")
	if err != nil {
		fmt.Fprintf(os.Stderr, "creating temp dir: %v\n", err)
		os.Exit(1)
	}
	jpBinPath = filepath.Join(dir, "jp")

	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	buildCmd := exec.CommandContext(ctx, "go", "build", "-o", jpBinPath, ".")
	buildCmd.Stdout = os.Stderr
	buildCmd.Stderr = os.Stderr
	buildErr := buildCmd.Run()
	cancel()
	if buildErr != nil {
		os.RemoveAll(dir)
		fmt.Fprintf(os.Stderr, "building jp binary: %v\n", buildErr)
		os.Exit(1)
	}

	code := m.Run()
	os.RemoveAll(dir)
	os.Exit(code)
}

// jpProcess is a running jp subprocess with pipes for stdin, stdout and
// stderr.  It reaps the child exactly once and cleans it up on test teardown.
type jpProcess struct {
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	stdout *bufio.Reader
	stderr *syncBuffer

	done    chan error
	once    sync.Once
	waitErr error
}

func startJP(t *testing.T, args ...string) *jpProcess {
	t.Helper()
	cmd := exec.Command(jpBinPath, args...)
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	errBuf := &syncBuffer{}
	cmd.Stderr = errBuf
	if err := cmd.Start(); err != nil {
		t.Fatalf("starting jp: %v", err)
	}

	p := &jpProcess{
		cmd:    cmd,
		stdin:  stdin,
		stdout: bufio.NewReader(stdout),
		stderr: errBuf,
		done:   make(chan error, 1),
	}
	go func() { p.done <- cmd.Wait() }()

	t.Cleanup(func() {
		p.stdin.Close()
		_ = p.wait()
	})
	return p
}

// wait waits for the process to exit, killing it if it takes too long.  It is
// safe to call multiple times and returns the result of the single cmd.Wait.
func (p *jpProcess) wait() error {
	p.once.Do(func() {
		select {
		case p.waitErr = <-p.done:
		case <-time.After(10 * time.Second):
			p.cmd.Process.Kill()
			p.waitErr = <-p.done
		}
	})
	return p.waitErr
}

// readLine reads one output line, failing the test if it does not arrive
// within timeout.
func (p *jpProcess) readLine(t *testing.T, timeout time.Duration) string {
	t.Helper()
	type result struct {
		line string
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		line, err := p.stdout.ReadString('\n')
		ch <- result{line, err}
	}()
	select {
	case res := <-ch:
		if res.err != nil {
			t.Fatalf("reading stdout: %v", res.err)
		}
		return strings.TrimRight(res.line, "\n")
	case <-time.After(timeout):
		t.Fatalf("timed out waiting for output")
		return ""
	}
}

func TestJPSubprocessStreamsFirstRecord(t *testing.T) {
	p := startJP(t, "--jsonl", "@")

	// Write the first complete record while keeping stdin open.
	if _, err := io.WriteString(p.stdin, "{\"a\":1}\n"); err != nil {
		t.Fatalf("writing stdin: %v", err)
	}

	// The first record's output must already be readable before stdin closes.
	if got := p.readLine(t, 5*time.Second); got != "{\"a\":1}" {
		t.Fatalf("first output = %q, want %q", got, "{\"a\":1}")
	}

	// Close stdin and expect a clean exit.
	p.stdin.Close()
	if err := p.wait(); err != nil {
		t.Fatalf("jp exited with error: %v (stderr: %s)", err, p.stderr.String())
	}
}

func TestJPSubprocessSkipRecoversAfterTooLongRecord(t *testing.T) {
	p := startJP(t, "--jsonl", "--on-error=skip", "--max-record-bytes=5", "@")

	// Drain stdout concurrently so the child never blocks on a full pipe and
	// all output is captured before Wait closes the pipe.
	stdoutCh := make(chan []byte, 1)
	go func() {
		data, _ := io.ReadAll(p.stdout)
		stdoutCh <- data
	}()

	// "\"abc\"" is 5 bytes (within limit), "\"abcd\"" is 6 bytes (too long),
	// and "\"ef\"" is 4 bytes (within limit).
	for i, s := range []string{"\"abc\"\n", "\"abcd\"\n", "\"ef\"\n"} {
		if _, err := io.WriteString(p.stdin, s); err != nil {
			t.Fatalf("writing record %d: %v", i+1, err)
		}
	}
	p.stdin.Close()

	// The drain finishes once the child exits and closes its stdout.
	var out []byte
	select {
	case out = <-stdoutCh:
	case <-time.After(10 * time.Second):
		t.Fatal("timed out reading stdout")
	}

	err := p.wait()
	var exitErr *exec.ExitError
	if !errors.As(err, &exitErr) {
		t.Fatalf("jp exited with %v, want *exec.ExitError (stderr: %s)", err, p.stderr.String())
	}
	if exitErr.ExitCode() != 2 {
		t.Errorf("exit code = %d, want 2 (stderr: %s)", exitErr.ExitCode(), p.stderr.String())
	}

	if got, want := string(out), "\"abc\"\n\"ef\"\n"; got != want {
		t.Errorf("stdout = %q, want %q", got, want)
	}

	if !strings.Contains(p.stderr.String(), "line 2") {
		t.Errorf("stderr %q does not report physical line 2", p.stderr.String())
	}
	if !strings.Contains(p.stderr.String(), "record exceeds max record bytes (5)") {
		t.Errorf("stderr %q does not mention max record bytes", p.stderr.String())
	}
}

// runJP runs the jp binary with the given stdin and arguments and returns its
// stdout, stderr and exit code.
func runJP(t *testing.T, stdin string, args ...string) (string, string, int) {
	t.Helper()
	cmd := exec.Command(jpBinPath, args...)
	var stdout, stderr bytes.Buffer
	cmd.Stdin = strings.NewReader(stdin)
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	code := 0
	if err != nil {
		var exitErr *exec.ExitError
		if !errors.As(err, &exitErr) {
			t.Fatalf("running jp: %v", err)
		}
		code = exitErr.ExitCode()
	}
	return stdout.String(), stderr.String(), code
}

func TestJPJSONLExprFile(t *testing.T) {
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}
	stdout, stderr, code := runJP(t, "{\"foo\":\"bar\"}\n", "--jsonl", "-e", exprFile)
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, stderr)
	}
	if want := "\"bar\"\n"; stdout != want {
		t.Errorf("stdout = %q, want %q", stdout, want)
	}
}

func TestJPJSONLBothEntryPoints(t *testing.T) {
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}
	_, stderr, code := runJP(t, "", "--jsonl", "-e", exprFile, "foo")
	if code != 1 {
		t.Fatalf("exit code %d, want 1 (stderr: %q)", code, stderr)
	}
	if !strings.Contains(stderr, "--expr-file") {
		t.Errorf("stderr %q does not mention --expr-file", stderr)
	}
}

func TestJPJSONLSyntaxError(t *testing.T) {
	_, stderr, code := runJP(t, "{\"a\":1}\n", "--jsonl", "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("exit code %d, want 1 (stderr: %q)", code, stderr)
	}
}

func TestJPJSONLAstWithJSONL(t *testing.T) {
	_, stderr, code := runJP(t, "", "--jsonl", "--ast", "foo")
	if code != 1 {
		t.Fatalf("exit code %d, want 1 (stderr: %q)", code, stderr)
	}
}

func TestJPJSONLUnquotedWithJSONL(t *testing.T) {
	_, stderr, code := runJP(t, "", "--jsonl", "--unquoted", "foo")
	if code != 1 {
		t.Fatalf("exit code %d, want 1 (stderr: %q)", code, stderr)
	}
}

func TestJPJSONLUnquotedFalseWithJSONL(t *testing.T) {
	stdout, stderr, code := runJP(t, "{\"foo\":\"bar\"}\n", "--jsonl", "--unquoted=false", "foo")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, stderr)
	}
	if want := "\"bar\"\n"; stdout != want {
		t.Errorf("stdout = %q, want %q", stdout, want)
	}
}

func TestJPOldModeExprFileTakesPrecedence(t *testing.T) {
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}
	// In the old (non-jsonl) CLI, --expr-file takes precedence over a
	// positional expression; the positional argument is ignored.
	stdout, stderr, code := runJP(t, "{\"foo\":\"bar\"}\n", "-e", exprFile, "bar")
	if code != 0 {
		t.Fatalf("exit code %d, want 0 (stderr: %q)", code, stderr)
	}
	if want := "\"bar\"\n"; stdout != want {
		t.Errorf("stdout = %q, want %q", stdout, want)
	}
}

func TestJPJSONLQueryAlias(t *testing.T) {
	cases := []struct {
		alias string
		field string
	}{
		{"alias_k037", "f_7c63307562bc291e9770d2643d3e8dbc"},
		{"alias_k081", "f_c8720bffcec25512f88bd5f401cb0ed0"},
		{"alias_k109", "f_969998fa68ffb5e4c030958b7bf68743"},
	}
	for _, tc := range cases {
		t.Run(tc.alias, func(t *testing.T) {
			input := fmt.Sprintf("{\"record\":{\"payload\":{\"%s\":\"value\"}}}\n", tc.field)
			stdout, stderr, code := runJP(t, input, "--jsonl", "--query-alias", tc.alias)
			if code != 0 {
				t.Fatalf("exit code %d, want 0 (stderr: %q)", code, stderr)
			}
			if want := "\"value\"\n"; stdout != want {
				t.Errorf("stdout = %q, want %q", stdout, want)
			}
		})
	}
}

func TestJPJSONLQueryAliasUnknown(t *testing.T) {
	for _, name := range []string{"alias_k001", "bogus", ""} {
		_, stderr, code := runJP(t, "", "--jsonl", "--query-alias", name)
		if code != 1 {
			t.Errorf("alias %q: exit code %d, want 1 (stderr: %q)", name, code, stderr)
		}
	}
}

func TestJPJSONLQueryAliasMutualExclusion(t *testing.T) {
	// --query-alias combined with a positional expression.
	_, _, code := runJP(t, "", "--jsonl", "--query-alias", "alias_k037", "foo")
	if code != 1 {
		t.Errorf("alias + positional: exit code %d, want 1", code)
	}

	// --query-alias combined with --expr-file.
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0644); err != nil {
		t.Fatal(err)
	}
	_, _, code = runJP(t, "", "--jsonl", "--query-alias", "alias_k037", "-e", exprFile)
	if code != 1 {
		t.Errorf("alias + -e: exit code %d, want 1", code)
	}
}

func TestJPJSONLQueryAliasOldModeRejected(t *testing.T) {
	_, stderr, code := runJP(t, "", "--query-alias", "alias_k037")
	if code != 1 {
		t.Fatalf("exit code %d, want 1 (stderr: %q)", code, stderr)
	}
}
