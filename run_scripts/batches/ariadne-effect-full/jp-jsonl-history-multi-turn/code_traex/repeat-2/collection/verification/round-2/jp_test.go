package main

import (
	"bufio"
	"bytes"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
)

// processJSONL unit tests exercise the JSONL core directly with in-memory
// readers/writers so error output (including physical line numbers) can be
// asserted precisely.

func runJSONLInProc(expr, input string) (stdout, stderr string, code int) {
	compiled := jmespath.MustCompile(expr)
	var out, errOut bytes.Buffer
	code = processJSONL(compiled, strings.NewReader(input), &out, &errOut)
	return out.String(), errOut.String(), code
}

func TestProcessJSONLMultipleRecordsInOrder(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":\"a\"}\n{\"foo\":\"b\"}\n{\"foo\":\"c\"}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"a\"\n\"b\"\n\"c\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLNullResult(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n{\"bar\":2}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\nnull\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n\n   \n{\"foo\":2}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLBlankLinesCountedForErrors(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n\nnot-json\n{\"foo\":3}\n")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q (processing should stop at the bad line)", out, want)
	}
	if !strings.Contains(errOut, "(line 3)") {
		t.Fatalf("stderr = %q, want it to reference physical line 3 (blank line counted)", errOut)
	}
}

func TestProcessJSONLCRLF(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\r\n{\"foo\":2}\r\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLNoTrailingNewline(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\":1}\n{\"foo\":2}")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestProcessJSONLEmptyInput(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
}

func TestProcessJSONLLongLine(t *testing.T) {
	// A record longer than bufio.MaxScanTokenSize (64KiB) must not be truncated.
	long := strings.Repeat("x", 100000)
	input := "{\"foo\":\"" + long + "\"}\n"
	out, errOut, code := runJSONLInProc("foo", input)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	want := "\"" + long + "\"\n"
	if out != want {
		t.Fatalf("long line output truncated: got %d bytes, want %d", len(out), len(want))
	}
}

func TestProcessJSONLWhitespaceInsideRecordIsNotBlank(t *testing.T) {
	out, errOut, code := runJSONLInProc("foo", "{\"foo\": \"a b\"}\n")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"a b\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

// CLI-level tests build the jp binary once and exercise flag wiring, stdin/file
// input, exit codes and old-mode regression.

var (
	buildOnce sync.Once
	binPath   string
	buildErr  error
)

func jpBinary(t *testing.T) string {
	t.Helper()
	buildOnce.Do(func() {
		dir, err := os.MkdirTemp("", "jp-test-bin")
		if err != nil {
			buildErr = err
			return
		}
		binPath = filepath.Join(dir, "jp")
		cmd := exec.Command("go", "build", "-o", binPath, ".")
		if out, err := cmd.CombinedOutput(); err != nil {
			buildErr = fmt.Errorf("go build: %v\n%s", err, out)
		}
	})
	if buildErr != nil {
		t.Fatalf("building jp: %v", buildErr)
	}
	return binPath
}

func runJP(t *testing.T, stdin string, args ...string) (stdout, stderr string, code int) {
	t.Helper()
	cmd := exec.Command(jpBinary(t), args...)
	cmd.Stdin = strings.NewReader(stdin)
	var outBuf, errBuf bytes.Buffer
	cmd.Stdout = &outBuf
	cmd.Stderr = &errBuf
	err := cmd.Run()
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			code = ee.ExitCode()
		} else {
			t.Fatalf("running jp: %v", err)
		}
	}
	return outBuf.String(), errBuf.String(), code
}

func TestCLIJSONLFromStdin(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n{\"foo\":\"baz\"}\n", "--jsonl", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n\"baz\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLFromFile(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"foo\":\"x\"}\n{\"foo\":\"y\"}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "", "--jsonl", "-f", input, "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"x\"\n\"y\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIJSONLBadJSONStopsWithLineNumber(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n\n{oops}\n{\"foo\":3}\n", "--jsonl", "foo")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if !strings.Contains(errOut, "(line 3)") {
		t.Fatalf("stderr = %q, want physical line 3", errOut)
	}
}

func TestCLIJSONLEmptyInput(t *testing.T) {
	out, errOut, code := runJP(t, "", "--jsonl", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
}

func TestCLIJSONLBadExpressionFailsBeforeReading(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":1}\n", "--jsonl", "foo[")
	if code == 0 {
		t.Fatal("expected non-zero exit code for bad expression")
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (expression must fail before any record)", out)
	}
	if errOut == "" {
		t.Fatal("expected error output on stderr")
	}
}

func TestCLIJSONLStreamsFromStdin(t *testing.T) {
	cmd := exec.Command(jpBinary(t), "--jsonl", "foo")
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

	// The first complete record must be emitted while stdin is still open.
	if _, err := io.WriteString(stdin, "{\"foo\":\"first\"}\n"); err != nil {
		t.Fatal(err)
	}
	type readResult struct {
		line string
		err  error
	}
	ch := make(chan readResult, 1)
	go func() {
		line, err := bufio.NewReader(stdout).ReadString('\n')
		ch <- readResult{line, err}
	}()
	select {
	case r := <-ch:
		if r.err != nil {
			t.Fatalf("reading streamed line: %v", r.err)
		}
		if r.line != "\"first\"\n" {
			t.Fatalf("streamed line = %q, want %q", r.line, "\"first\"\n")
		}
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for output while stdin still open (not streaming)")
	}

	if _, err := io.WriteString(stdin, "{\"foo\":\"second\"}\n"); err != nil {
		t.Fatal(err)
	}
	stdin.Close()
	rest, err := io.ReadAll(stdout)
	if err != nil {
		t.Fatal(err)
	}
	if string(rest) != "\"second\"\n" {
		t.Fatalf("remaining output = %q, want %q", rest, "\"second\"\n")
	}
	if err := cmd.Wait(); err != nil {
		t.Fatalf("jp exited with error: %v (stderr: %s)", err, stderr.String())
	}
}

// Old-mode (non --jsonl) regression tests.

func TestCLIOldModeStdin(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeUnquoted(t *testing.T) {
	out, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "-u", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "bar\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeFile(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.json")
	if err := os.WriteFile(input, []byte("{\"foo\":\"bar\"}"), 0o644); err != nil {
		t.Fatal(err)
	}
	out, errOut, code := runJP(t, "", "-f", input, "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if want := "\"bar\"\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestCLIOldModeAst(t *testing.T) {
	out, errOut, code := runJP(t, "", "--ast", "foo")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if !strings.Contains(out, "ASTField") {
		t.Fatalf("output = %q, want it to contain ASTField", out)
	}
}

func TestCLIOldModeBadExpression(t *testing.T) {
	_, errOut, code := runJP(t, "{\"foo\":\"bar\"}\n", "bax[expre]ssion")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if errOut == "" {
		t.Fatal("expected error output on stderr")
	}
}

func TestCLIOldModeNoArgs(t *testing.T) {
	_, errOut, code := runJP(t, "")
	if code == 0 {
		t.Fatal("expected non-zero exit code")
	}
	if !strings.Contains(errOut, "Must provide at least one argument.") {
		t.Fatalf("stderr = %q, want usage error", errOut)
	}
}

func TestCLIHelpShowsJSONL(t *testing.T) {
	out, errOut, code := runJP(t, "", "--help")
	if code != 0 {
		t.Fatalf("code = %d, stderr = %q", code, errOut)
	}
	if !strings.Contains(out, "--jsonl") {
		t.Fatalf("help output missing --jsonl:\n%s", out)
	}
	if !strings.Contains(out, "--filename") {
		t.Fatalf("help output missing --filename:\n%s", out)
	}
}

func TestCLIVersion(t *testing.T) {
	_, _, code := runJP(t, "", "--version")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
}
