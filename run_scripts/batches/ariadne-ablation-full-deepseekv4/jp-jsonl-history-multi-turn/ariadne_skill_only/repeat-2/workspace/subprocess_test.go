package main

import (
	"bufio"
	"bytes"
	"context"
	"fmt"
	"io"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

// buildJP builds the real jp binary into a fresh temporary directory and
// returns its path.  The directory (and binary) is removed by the testing
// package when the test finishes.
func buildJP(t *testing.T) string {
	t.Helper()
	dir := t.TempDir()
	bin := filepath.Join(dir, "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	out, err := cmd.CombinedOutput()
	if err != nil {
		t.Fatalf("build jp binary: %v\n%s", err, out)
	}
	return bin
}

// jpProc is a running jp subprocess with its stdio pipes.
type jpProc struct {
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	stdout *bufio.Reader
	stderr *bufio.Reader

	waitOnce sync.Once
	waitErr  error
}

// startJP launches the built jp binary with the given arguments, wired to pipes
// so the test can drive stdin and observe stdout/stderr.  The process is always
// killed and reaped on test completion, including failure paths.
func startJP(t *testing.T, bin string, timeout time.Duration, args ...string) *jpProc {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	cmd := exec.CommandContext(ctx, bin, args...)

	stdin, err := cmd.StdinPipe()
	if err != nil {
		cancel()
		t.Fatalf("stdin pipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		cancel()
		t.Fatalf("stdout pipe: %v", err)
	}
	stderr, err := cmd.StderrPipe()
	if err != nil {
		cancel()
		t.Fatalf("stderr pipe: %v", err)
	}
	if err := cmd.Start(); err != nil {
		cancel()
		t.Fatalf("start jp: %v", err)
	}

	p := &jpProc{
		cmd:    cmd,
		stdin:  stdin,
		stdout: bufio.NewReader(stdout),
		stderr: bufio.NewReader(stderr),
	}
	t.Cleanup(func() {
		cancel()
		stdin.Close()
		if cmd.Process != nil {
			cmd.Process.Kill()
		}
		p.wait()
	})
	return p
}

// wait reaps the subprocess exactly once and returns its exit code.  A non-zero
// exit is reported as its code rather than as an error.
func (p *jpProc) wait() (int, error) {
	p.waitOnce.Do(func() {
		p.waitErr = p.cmd.Wait()
	})
	if p.waitErr == nil {
		return p.cmd.ProcessState.ExitCode(), nil
	}
	if ee, ok := p.waitErr.(*exec.ExitError); ok {
		return ee.ExitCode(), nil
	}
	return -1, p.waitErr
}

// readLineWithTimeout reads one line (without its trailing newline) from r,
// failing if it does not arrive within timeout.  It is used to prove that the
// first record is emitted while stdin is still open.
func readLineWithTimeout(r *bufio.Reader, timeout time.Duration) (string, error) {
	type result struct {
		line string
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		line, err := r.ReadString('\n')
		ch <- result{strings.TrimSuffix(line, "\n"), err}
	}()
	select {
	case res := <-ch:
		return res.line, res.err
	case <-time.After(timeout):
		return "", fmt.Errorf("timed out after %s", timeout)
	}
}

// TestSubprocessJSONLStreamsBeforeEOF proves streaming: the first complete
// record is emitted while stdin remains open (no EOF yet).
func TestSubprocessJSONLStreamsBeforeEOF(t *testing.T) {
	bin := buildJP(t)
	p := startJP(t, bin, 15*time.Second, "--jsonl", "@")

	if _, err := p.stdin.Write([]byte("{\"foo\":\"bar\"}\n")); err != nil {
		t.Fatalf("write stdin: %v", err)
	}

	// This must return before stdin is closed.
	line, err := readLineWithTimeout(p.stdout, 5*time.Second)
	if err != nil {
		t.Fatalf("first record not streamed before EOF: %v", err)
	}
	if line != `{"foo":"bar"}` {
		t.Fatalf("unexpected first output line: %q", line)
	}

	// Feed a second record and close stdin to end the stream cleanly.
	if _, err := p.stdin.Write([]byte("{\"foo\":\"baz\"}\n")); err != nil {
		t.Fatalf("write stdin: %v", err)
	}
	p.stdin.Close()

	rest, err := io.ReadAll(p.stdout)
	if err != nil {
		t.Fatalf("read remaining stdout: %v", err)
	}
	if string(rest) != "{\"foo\":\"baz\"}\n" {
		t.Fatalf("unexpected remaining output: %q", rest)
	}
	_, _ = io.ReadAll(p.stderr)

	code, err := p.wait()
	if err != nil {
		t.Fatalf("wait: %v", err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, want 0", code)
	}
}

// TestSubprocessJSONLSkipRecoversAfterOverlong proves that skip mode discards
// an over-long record, keeps processing the next record, reports the correct
// physical line number on stderr, and exits with code 2.
func TestSubprocessJSONLSkipRecoversAfterOverlong(t *testing.T) {
	bin := buildJP(t)
	p := startJP(t, bin, 15*time.Second, "--jsonl", "--on-error", "skip", "--max-record-bytes", "4", "@")

	// Line 1 is over-long (5 bytes > 4); line 2 is a normal 3-byte record.
	if _, err := p.stdin.Write([]byte("12345\n123\n")); err != nil {
		t.Fatalf("write stdin: %v", err)
	}
	p.stdin.Close()

	var stdout, stderr bytes.Buffer
	var wg sync.WaitGroup
	wg.Add(2)
	go func() { defer wg.Done(); io.Copy(&stdout, p.stdout) }()
	go func() { defer wg.Done(); io.Copy(&stderr, p.stderr) }()
	wg.Wait()

	if stdout.String() != "123\n" {
		t.Fatalf("unexpected stdout: %q", stdout.String())
	}
	if !strings.Contains(stderr.String(), "line 1") {
		t.Fatalf("expected error on physical line 1, got %q", stderr.String())
	}
	if !strings.Contains(stderr.String(), "exceeds 4 bytes") {
		t.Fatalf("expected over-size message, got %q", stderr.String())
	}

	code, err := p.wait()
	if err != nil {
		t.Fatalf("wait: %v", err)
	}
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
}
