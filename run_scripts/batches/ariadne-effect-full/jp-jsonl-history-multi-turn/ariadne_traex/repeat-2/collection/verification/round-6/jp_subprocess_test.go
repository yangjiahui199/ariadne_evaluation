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
	"testing"
	"time"
)

// subprocessTimeout is the ceiling for any read or wait performed against the
// real jp subprocess, so a regression that stops streaming (or never exits)
// fails the test instead of hanging the suite.
const subprocessTimeout = 10 * time.Second

// buildJPBinary compiles the jp executable into a fresh temporary directory and
// returns its path.  Building a real binary (rather than calling runMain
// in-process) makes these tests exercise the actual stdin/stdout streaming
// behavior of the program.
func buildJPBinary(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	return bin
}

// readLineWithTimeout reads one line from r, failing if no line arrives within
// timeout.  The read runs in a goroutine so the test cannot hang.
func readLineWithTimeout(r *bufio.Reader, timeout time.Duration) (string, error) {
	type result struct {
		line string
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		line, err := r.ReadString('\n')
		ch <- result{line, err}
	}()
	select {
	case res := <-ch:
		if res.err != nil {
			return "", res.err
		}
		return strings.TrimRight(res.line, "\r\n"), nil
	case <-time.After(timeout):
		return "", fmt.Errorf("timed out after %s waiting for output", timeout)
	}
}

// drainAll reads r to EOF with a timeout, so a process that never exits cannot
// hang the test.
func drainAll(r io.Reader, timeout time.Duration) ([]byte, error) {
	type result struct {
		data []byte
		err  error
	}
	ch := make(chan result, 1)
	go func() {
		data, err := io.ReadAll(r)
		ch <- result{data, err}
	}()
	select {
	case res := <-ch:
		return res.data, res.err
	case <-time.After(timeout):
		return nil, fmt.Errorf("timed out after %s draining output", timeout)
	}
}

func exitCode(err error) int {
	if err == nil {
		return 0
	}
	if ee, ok := err.(*exec.ExitError); ok {
		return ee.ExitCode()
	}
	return -1
}

// TestJSONLSubprocessStreamsFirstRecordBeforeStdinClose verifies that the first
// record's output is available on stdout while stdin is still open, i.e. the
// program streams instead of buffering everything until EOF.
func TestJSONLSubprocessStreamsFirstRecordBeforeStdinClose(t *testing.T) {
	bin := buildJPBinary(t)

	cmd := exec.Command(bin, "--jsonl", "a")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	var stderrBuf bytes.Buffer
	cmd.Stderr = &stderrBuf
	if err := cmd.Start(); err != nil {
		t.Fatalf("start jp: %v", err)
	}

	waitCh := make(chan error, 1)
	go func() { waitCh <- cmd.Wait() }()

	// Ensure the process is always reaped, even on early failure.
	waited := false
	defer func() {
		stdin.Close()
		if !waited {
			_ = cmd.Process.Kill()
			<-waitCh
		}
	}()

	// Write the first complete record but keep stdin open.
	if _, err := io.WriteString(stdin, "{\"a\":1}\n"); err != nil {
		t.Fatalf("write stdin: %v", err)
	}

	br := bufio.NewReader(stdout)

	// Read the first result before stdin is closed.
	line, err := readLineWithTimeout(br, subprocessTimeout)
	if err != nil {
		t.Fatalf("read first streaming output: %v", err)
	}
	if line != "1" {
		t.Fatalf("first output = %q, want %q", line, "1")
	}

	// Now close stdin. Draining stdout reaches EOF once the process exits, so
	// this also acts as a bounded wait; the final Wait then returns promptly.
	stdin.Close()
	if _, err := drainAll(br, subprocessTimeout); err != nil {
		t.Fatalf("drain stdout: %v", err)
	}
	waitErr := <-waitCh
	waited = true
	if waitErr != nil {
		t.Fatalf("jp should exit 0 after stdin close, got: %v", waitErr)
	}
}

// TestJSONLSubprocessSkipOverlongRecord verifies end-to-end that an overlong
// record is discarded under --on-error=skip, the following record is still
// processed, stderr reports the correct physical line number, and the process
// exits 2.
func TestJSONLSubprocessSkipOverlongRecord(t *testing.T) {
	bin := buildJPBinary(t)

	overlong := strings.Repeat("x", 100)
	input := "{\"a\":1}\n" + overlong + "\n" + "{\"a\":3}\n"

	ctx, cancel := context.WithTimeout(context.Background(), subprocessTimeout)
	defer cancel()

	cmd := exec.CommandContext(ctx, bin, "--jsonl", "--on-error=skip", "--max-record-bytes=8", "a")
	var stdout, stderr bytes.Buffer
	cmd.Stdin = strings.NewReader(input)
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if code := exitCode(cmd.Run()); code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}

	if got := stdout.String(); got != "1\n3\n" {
		t.Fatalf("stdout = %q, want %q", got, "1\n3\n")
	}
	stderrText := stderr.String()
	if !strings.Contains(stderrText, "line 2") {
		t.Fatalf("stderr = %q, want it to mention line 2", stderrText)
	}
	if !strings.Contains(stderrText, "exceeds") {
		t.Fatalf("stderr = %q, want it to mention exceeds", stderrText)
	}
}
