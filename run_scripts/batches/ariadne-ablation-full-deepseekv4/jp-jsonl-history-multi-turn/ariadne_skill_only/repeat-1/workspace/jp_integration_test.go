package main

import (
	"bufio"
	"bytes"
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// buildJPBin builds the jp binary into a fresh temp directory and returns its
// path. The directory is removed automatically when the test completes.
func buildJPBin(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "jp")
	cmd := exec.Command("go", "build", "-o", bin, ".")
	cmd.Env = os.Environ()
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("failed to build jp: %v\n%s", err, out)
	}
	return bin
}

// readLineWithTimeout reads one newline-terminated line from r, failing the
// test if no line arrives within timeout.
func readLineWithTimeout(t *testing.T, r *bufio.Reader, timeout time.Duration) string {
	t.Helper()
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
			t.Fatalf("error reading output: %v", res.err)
		}
		return res.line
	case <-time.After(timeout):
		t.Fatalf("timed out waiting for output")
		return ""
	}
}

func TestJSONLSubprocessStreamsFirstRecord(t *testing.T) {
	bin := buildJPBin(t)

	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, bin, "--jsonl", "a")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	defer func() {
		if cmd.ProcessState == nil {
			_ = stdin.Close()
			_ = cmd.Process.Kill()
			_ = cmd.Wait()
		}
	}()

	reader := bufio.NewReader(stdout)

	// Write the first complete record and keep stdin open.
	if _, err := stdin.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatal(err)
	}

	// The first result must already be readable now, while stdin is still open.
	if got := readLineWithTimeout(t, reader, 5*time.Second); got != "1\n" {
		t.Fatalf("expected first record output %q, got %q", "1\n", got)
	}

	// Send the second record and close stdin.
	if _, err := stdin.Write([]byte("{\"a\":2}\n")); err != nil {
		t.Fatal(err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatal(err)
	}

	if got := readLineWithTimeout(t, reader, 5*time.Second); got != "2\n" {
		t.Fatalf("expected second record output %q, got %q", "2\n", got)
	}

	if err := cmd.Wait(); err != nil {
		t.Fatalf("jp exited with error: %v\nstderr: %s", err, stderr.String())
	}
}

func TestJSONLSubprocessSkipOversizedRecord(t *testing.T) {
	bin := buildJPBin(t)

	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()

	// max-record-bytes=3: "1" and "2" are valid one-byte records; the middle
	// line is far larger than the limit.
	cmd := exec.CommandContext(ctx, bin, "--jsonl", "--on-error=skip", "--max-record-bytes=3", "@")
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	defer func() {
		if cmd.ProcessState == nil {
			_ = stdin.Close()
			_ = cmd.Process.Kill()
			_ = cmd.Wait()
		}
	}()

	oversized := strings.Repeat("1", 5000)
	if _, err := stdin.Write([]byte("1\n" + oversized + "\n2\n")); err != nil {
		t.Fatal(err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatal(err)
	}

	if err := cmd.Wait(); err == nil {
		t.Fatal("expected non-zero exit code for skip mode with a record error")
	}
	if code := cmd.ProcessState.ExitCode(); code != 2 {
		t.Fatalf("expected exit code 2, got %d", code)
	}
	if got := stdout.String(); got != "1\n2\n" {
		t.Fatalf("expected stdout %q, got %q", "1\n2\n", got)
	}
	if !strings.Contains(stderr.String(), "line 2") {
		t.Fatalf("expected stderr to report line 2, got %q", stderr.String())
	}
	if !strings.Contains(stderr.String(), "exceeds 3 bytes") {
		t.Fatalf("expected stderr to report record exceeds 3 bytes, got %q", stderr.String())
	}
}

// runJP runs the jp binary with the given arguments and stdin content, returning
// stdout, stderr, and the process exit code.
func runJP(t *testing.T, bin, stdin string, args ...string) (string, string, int) {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, bin, args...)
	cmd.Stdin = strings.NewReader(stdin)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	code := 0
	if err != nil {
		exitErr, ok := err.(*exec.ExitError)
		if !ok {
			t.Fatalf("failed to run jp: %v", err)
		}
		code = exitErr.ExitCode()
	}
	return stdout.String(), stderr.String(), code
}

func TestJSONLSubprocessExpressionEntries(t *testing.T) {
	bin := buildJPBin(t)

	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("a"), 0644); err != nil {
		t.Fatal(err)
	}

	cases := []struct {
		name     string
		args     []string
		stdin    string
		wantCode int
		wantOut  string
	}{
		{
			name:     "positional expression",
			args:     []string{"--jsonl", "a"},
			stdin:    "{\"a\":1}\n{\"a\":2}\n",
			wantCode: 0,
			wantOut:  "1\n2\n",
		},
		{
			name:     "expr-file expression",
			args:     []string{"--jsonl", "-e", exprFile},
			stdin:    "{\"a\":1}\n{\"a\":2}\n",
			wantCode: 0,
			wantOut:  "1\n2\n",
		},
		{
			name:     "positional and expr-file conflict",
			args:     []string{"--jsonl", "-e", exprFile, "a"},
			stdin:    "{\"a\":1}\n",
			wantCode: 1,
			wantOut:  "",
		},
		{
			name:     "expression syntax error",
			args:     []string{"--jsonl", "bax[expre]ssion"},
			stdin:    "{\"a\":1}\n",
			wantCode: 1,
			wantOut:  "",
		},
		{
			name:     "--ast with --jsonl",
			args:     []string{"--jsonl", "--ast", "a"},
			stdin:    "",
			wantCode: 1,
			wantOut:  "",
		},
		{
			name:     "--unquoted with --jsonl",
			args:     []string{"--jsonl", "--unquoted", "a"},
			stdin:    "{\"a\":1}\n",
			wantCode: 1,
			wantOut:  "",
		},
		{
			name:     "--unquoted=false with --jsonl",
			args:     []string{"--jsonl", "--unquoted=false", "a"},
			stdin:    "{\"a\":1}\n",
			wantCode: 0,
			wantOut:  "1\n",
		},
	}

	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			out, _, code := runJP(t, bin, c.stdin, c.args...)
			if code != c.wantCode {
				t.Fatalf("expected exit code %d, got %d", c.wantCode, code)
			}
			if out != c.wantOut {
				t.Fatalf("expected stdout %q, got %q", c.wantOut, out)
			}
		})
	}
}

func TestJSONLSubprocessQueryAlias(t *testing.T) {
	bin := buildJPBin(t)

	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("a"), 0644); err != nil {
		t.Fatal(err)
	}

	cases := []struct {
		name     string
		args     []string
		stdin    string
		wantCode int
		wantOut  string
	}{
		{
			name:     "alias_k037 maps to its JMESPath expression",
			args:     []string{"--jsonl", "--query-alias=alias_k037"},
			stdin:    "{\"record\":{\"payload\":{\"f_7c63307562bc291e9770d2643d3e8dbc\":123}}}\n",
			wantCode: 0,
			wantOut:  "123\n",
		},
		{
			name:     "alias_k081 maps to its JMESPath expression",
			args:     []string{"--jsonl", "--query-alias=alias_k081"},
			stdin:    "{\"record\":{\"payload\":{\"f_c8720bffcec25512f88bd5f401cb0ed0\":\"x\"}}}\n",
			wantCode: 0,
			wantOut:  "\"x\"\n",
		},
		{
			name:     "alias_k109 maps to its JMESPath expression",
			args:     []string{"--jsonl", "--query-alias=alias_k109"},
			stdin:    "{\"record\":{\"payload\":{\"f_969998fa68ffb5e4c030958b7bf68743\":[1,2]}}}\n",
			wantCode: 0,
			wantOut:  "[1,2]\n",
		},
		{
			name:     "unknown alias",
			args:     []string{"--jsonl", "--query-alias=alias_k001"},
			stdin:    "{\"a\":1}\n",
			wantCode: 1,
			wantOut:  "",
		},
		{
			name:     "query-alias with positional expression",
			args:     []string{"--jsonl", "--query-alias=alias_k037", "a"},
			stdin:    "{\"a\":1}\n",
			wantCode: 1,
			wantOut:  "",
		},
		{
			name:     "query-alias with --expr-file",
			args:     []string{"--jsonl", "--query-alias=alias_k037", "-e", exprFile},
			stdin:    "{\"a\":1}\n",
			wantCode: 1,
			wantOut:  "",
		},
		{
			name:     "query-alias in old mode",
			args:     []string{"--query-alias=alias_k037", "a"},
			stdin:    "{\"a\":1}\n",
			wantCode: 1,
			wantOut:  "",
		},
	}

	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			out, _, code := runJP(t, bin, c.stdin, c.args...)
			if code != c.wantCode {
				t.Fatalf("expected exit code %d, got %d", c.wantCode, code)
			}
			if out != c.wantOut {
				t.Fatalf("expected stdout %q, got %q", c.wantOut, out)
			}
		})
	}
}
