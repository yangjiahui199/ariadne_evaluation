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

// runJP runs the freshly built jp binary with the given stdin and arguments,
// returning its exit code, stdout, and stderr. It enforces a timeout so a
// misbehaving jp cannot hang the test suite.
func runJP(t *testing.T, stdin string, args ...string) (int, string, string) {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, jpBinary, args...)
	cmd.Stdin = strings.NewReader(stdin)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if err := cmd.Run(); err != nil {
		// Non-zero exit is expected in several cases; read it from ProcessState.
		_ = err
	}
	if ctx.Err() != nil {
		t.Fatalf("jp did not exit before timeout: %v", ctx.Err())
	}
	return cmd.ProcessState.ExitCode(), stdout.String(), stderr.String()
}

func TestJSONLExpressionEntryPoints(t *testing.T) {
	// Positional expression.
	code, out, errOut := runJP(t, "{\"foo\":1}\n", "--jsonl", "foo")
	if code != 0 || out != "1\n" || errOut != "" {
		t.Fatalf("positional: code=%d out=%q stderr=%q", code, out, errOut)
	}

	// Expression from -e/--expr-file.
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	code, out, errOut = runJP(t, "{\"foo\":2}\n", "--jsonl", "-e", exprFile)
	if code != 0 || out != "2\n" || errOut != "" {
		t.Fatalf("expr-file: code=%d out=%q stderr=%q", code, out, errOut)
	}
}

func TestJSONLRejectsBothExpressionEntryPoints(t *testing.T) {
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	code, _, errOut := runJP(t, "", "--jsonl", "-e", exprFile, "foo")
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr=%q)", code, errOut)
	}
}

func TestJSONLRejectsAstAndUnquotedCombos(t *testing.T) {
	code, _, errOut := runJP(t, "", "--jsonl", "--ast", "foo")
	if code != 1 {
		t.Fatalf("jsonl+ast code = %d, want 1 (stderr=%q)", code, errOut)
	}

	code, _, errOut = runJP(t, "{\"foo\":\"x\"}\n", "--jsonl", "--unquoted", "foo")
	if code != 1 {
		t.Fatalf("jsonl+unquoted code = %d, want 1 (stderr=%q)", code, errOut)
	}

	// --unquoted=false is not "enabled", so it must be accepted.
	code, out, errOut := runJP(t, "{\"foo\":\"x\"}\n", "--jsonl", "--unquoted=false", "foo")
	if code != 0 || out != "\"x\"\n" || errOut != "" {
		t.Fatalf("jsonl+unquoted=false: code=%d out=%q stderr=%q", code, out, errOut)
	}
}

func TestJSONLExpressionSyntaxErrorExits1(t *testing.T) {
	code, _, errOut := runJP(t, "", "--jsonl", "bad[expr")
	if code != 1 {
		t.Fatalf("code = %d, want 1 (stderr=%q)", code, errOut)
	}
}

func TestOldModeCLIBehaviorUnchanged(t *testing.T) {
	// --unquoted in old mode still prints an unquoted string.
	code, out, errOut := runJP(t, "{\"foo\":\"bar\"}\n", "--unquoted", "foo")
	if code != 0 || out != "bar\n" || errOut != "" {
		t.Fatalf("old unquoted: code=%d out=%q stderr=%q", code, out, errOut)
	}

	// --ast in old mode still prints the parsed AST.
	code, out, _ = runJP(t, "", "--ast", "foo")
	if code != 0 || !strings.Contains(out, "ASTField") {
		t.Fatalf("old ast: code=%d out=%q", code, out)
	}
}

// TestQueryAliasMatchesLiteralExpression verifies each supported --query-alias
// resolves to exactly the JMESPath expression from the session's reference
// table by comparing its output with the literal expression's output.
func TestQueryAliasMatchesLiteralExpression(t *testing.T) {
	cases := []struct {
		alias string
		expr  string
		field string
		value string
	}{
		{"alias_k037", "record.payload.f_7c63307562bc291e9770d2643d3e8dbc", "f_7c63307562bc291e9770d2643d3e8dbc", "37"},
		{"alias_k081", "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0", "f_c8720bffcec25512f88bd5f401cb0ed0", "81"},
		{"alias_k109", "record.payload.f_969998fa68ffb5e4c030958b7bf68743", "f_969998fa68ffb5e4c030958b7bf68743", "109"},
	}
	for _, tc := range cases {
		input := fmt.Sprintf("{\"record\":{\"payload\":{\"%s\":%s}}}\n", tc.field, tc.value)

		codeA, outA, errA := runJP(t, input, "--jsonl", "--query-alias", tc.alias)
		if codeA != 0 || errA != "" {
			t.Fatalf("%s: code=%d stderr=%q", tc.alias, codeA, errA)
		}
		codeL, outL, _ := runJP(t, input, "--jsonl", tc.expr)
		if codeL != 0 {
			t.Fatalf("%s literal: code=%d", tc.alias, codeL)
		}
		if outA != outL {
			t.Fatalf("%s: alias output %q != literal output %q", tc.alias, outA, outL)
		}
		if outA != tc.value+"\n" {
			t.Fatalf("%s: output %q, want %q", tc.alias, outA, tc.value+"\n")
		}
	}
}

func TestQueryAliasUnknown(t *testing.T) {
	// An alias present in the reference table but not in the supported set.
	code, _, errOut := runJP(t, "", "--jsonl", "--query-alias", "alias_k001")
	if code != 1 {
		t.Fatalf("alias_k001: code = %d, want 1 (stderr=%q)", code, errOut)
	}
	// A name that was never an alias.
	code, _, errOut = runJP(t, "", "--jsonl", "--query-alias", "nope")
	if code != 1 {
		t.Fatalf("nope: code = %d, want 1 (stderr=%q)", code, errOut)
	}
}

func TestQueryAliasInvalidCombinations(t *testing.T) {
	// --query-alias with a positional expression.
	code, _, errOut := runJP(t, "", "--jsonl", "--query-alias", "alias_k037", "foo")
	if code != 1 {
		t.Fatalf("alias+positional: code = %d, want 1 (stderr=%q)", code, errOut)
	}

	// --query-alias with -e/--expr-file.
	exprFile := filepath.Join(t.TempDir(), "expr")
	if err := os.WriteFile(exprFile, []byte("foo"), 0644); err != nil {
		t.Fatalf("write expr file: %v", err)
	}
	code, _, errOut = runJP(t, "", "--jsonl", "--query-alias", "alias_k037", "-e", exprFile)
	if code != 1 {
		t.Fatalf("alias+expr-file: code = %d, want 1 (stderr=%q)", code, errOut)
	}

	// --query-alias without --jsonl (old mode).
	code, _, errOut = runJP(t, "", "--query-alias", "alias_k037")
	if code != 1 {
		t.Fatalf("alias without jsonl: code = %d, want 1 (stderr=%q)", code, errOut)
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
