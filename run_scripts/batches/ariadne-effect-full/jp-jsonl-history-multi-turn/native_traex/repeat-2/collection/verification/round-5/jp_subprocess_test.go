package main

import (
	"bufio"
	"bytes"
	"context"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// jpBinary is the path to a freshly built jp executable, prepared once by
// TestMain and removed when the test run finishes.
var jpBinary string

func TestMain(m *testing.M) {
	wd, err := os.Getwd()
	if err != nil {
		fmt.Fprintf(os.Stderr, "getting working directory: %v\n", err)
		os.Exit(1)
	}
	dir, err := os.MkdirTemp("", "jp-ut-*")
	if err != nil {
		fmt.Fprintf(os.Stderr, "creating temp dir: %v\n", err)
		os.Exit(1)
	}

	jpBinary = filepath.Join(dir, "jp")
	build := exec.Command("go", "build", "-o", jpBinary, ".")
	build.Dir = wd
	build.Stdout = os.Stderr
	build.Stderr = os.Stderr
	if err := build.Run(); err != nil {
		os.RemoveAll(dir)
		fmt.Fprintf(os.Stderr, "building jp binary: %v\n", err)
		os.Exit(1)
	}

	code := m.Run()
	os.RemoveAll(dir)
	os.Exit(code)
}

// TestJSONLSubprocessStreamsFirstRecord launches a real jp process, writes the
// first complete record while leaving stdin open, and verifies that the first
// output line is already readable before stdin is closed.
func TestJSONLSubprocessStreamsFirstRecord(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, jpBinary, "--jsonl", "foo")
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
		t.Fatalf("start jp: %v", err)
	}
	t.Cleanup(func() {
		stdin.Close()
		if cmd.ProcessState == nil || !cmd.ProcessState.Exited() {
			cmd.Process.Kill()
			cmd.Wait()
		}
	})

	// Write the first complete record, keeping stdin open.
	if _, err := io.WriteString(stdin, "{\"foo\":1}\n"); err != nil {
		t.Fatalf("write first record: %v", err)
	}

	// The first result must already be readable, before stdin is closed.
	f, ok := stdout.(*os.File)
	if !ok {
		t.Fatalf("stdout pipe is %T, not *os.File", stdout)
	}
	if err := f.SetReadDeadline(time.Now().Add(5 * time.Second)); err != nil {
		t.Fatalf("set read deadline: %v", err)
	}
	line, err := bufio.NewReader(stdout).ReadString('\n')
	if err != nil {
		t.Fatalf("read first output while stdin still open: %v", err)
	}
	if line != "1\n" {
		t.Fatalf("first output = %q, want %q", line, "1\n")
	}

	// Close stdin and confirm the process exits cleanly on a single record.
	stdin.Close()
	if err := cmd.Wait(); err != nil {
		t.Fatalf("expected clean exit 0, got %v", err)
	}
	if stderr.Len() != 0 {
		t.Fatalf("unexpected stderr: %q", stderr.String())
	}
}

// TestJSONLSubprocessSkipOverlongRecovery runs jp in skip mode with an
// oversized record between two valid records, and verifies the next record is
// still processed, the physical line number is reported, and the exit code is 2.
func TestJSONLSubprocessSkipOverlongRecovery(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, jpBinary, "--jsonl", "--on-error=skip", "--max-record-bytes=5", "@")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		t.Fatalf("start jp: %v", err)
	}
	t.Cleanup(func() {
		stdin.Close()
		if cmd.ProcessState == nil || !cmd.ProcessState.Exited() {
			cmd.Process.Kill()
			cmd.Wait()
		}
	})

	// Normal record, oversized record (6 bytes > limit 5), then normal record.
	if _, err := io.WriteString(stdin, "1\n123456\n2\n"); err != nil {
		t.Fatalf("write records: %v", err)
	}
	stdin.Close()

	if err := cmd.Wait(); err != nil {
		// Non-zero exit is expected; the exact code is checked below.
		_ = err
	}
	if ctx.Err() != nil {
		t.Fatalf("jp did not exit before timeout: %v", ctx.Err())
	}
	if code := cmd.ProcessState.ExitCode(); code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}

	if got := stdout.String(); got != "1\n2\n" {
		t.Fatalf("stdout = %q, want %q", got, "1\n2\n")
	}
	if !strings.Contains(stderr.String(), "line 2") {
		t.Fatalf("stderr should reference physical line 2, got: %q", stderr.String())
	}
	if !strings.Contains(stderr.String(), "exceeds maximum byte length") {
		t.Fatalf("stderr should mention the byte limit, got: %q", stderr.String())
	}
}
