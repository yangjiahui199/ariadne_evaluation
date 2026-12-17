package main

import (
	"bufio"
	"bytes"
	"errors"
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

// runMainWithIO runs runMain through the real cli.App parsing pipeline (so
// short/long flag aliases are normalized exactly as in production) with
// os.Stdin/Stdout/Stderr swapped for in-memory pipes.
func runMainWithIO(t *testing.T, stdin string, args ...string) (code int, stdout, stderr string) {
	t.Helper()
	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr
	inR, inW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}

	os.Stdin, os.Stdout, os.Stderr = inR, outW, errW
	defer func() {
		os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr
	}()

	go func() {
		_, _ = io.WriteString(inW, stdin)
		_ = inW.Close()
	}()

	app := newJPApp()
	app.Writer = outW
	app.ErrWriter = errW
	app.Action = func(c *cli.Context) {
		code = runMain(c)
	}

	_ = app.Run(append([]string{"jp"}, args...))

	_ = outW.Close()
	_ = errW.Close()
	outData, _ := io.ReadAll(outR)
	errData, _ := io.ReadAll(errR)
	return code, string(outData), string(errData)
}

func mustCompileJSONL(t *testing.T, expr string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expr)
	if err != nil {
		t.Fatalf("compile %q: %v", expr, err)
	}
	return compiled
}

type failReader struct{}

func (failReader) Read([]byte) (int, error) { return 0, errors.New("injected read failure") }

type failWriter struct{}

func (failWriter) Write([]byte) (int, error) { return 0, errors.New("injected write failure") }

// syncBuffer is a mutex-guarded bytes.Buffer safe for a single writer and a
// concurrent reader (used to observe streaming output before EOF).
type syncBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *syncBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *syncBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

func (b *syncBuffer) waitFor(sub string, d time.Duration) bool {
	deadline := time.Now().Add(d)
	for time.Now().Before(deadline) {
		if strings.Contains(b.String(), sub) {
			return true
		}
		time.Sleep(time.Millisecond)
	}
	return strings.Contains(b.String(), sub)
}

func TestReadJSONLRecordLF(t *testing.T) {
	r := bufio.NewReaderSize(strings.NewReader("ab\ncd\n"), 1024)

	line, tooLong, err := readJSONLRecord(r, 100)
	if err != nil || tooLong || string(line) != "ab" {
		t.Fatalf("record 1 = %q tooLong=%v err=%v", line, tooLong, err)
	}
	line, tooLong, err = readJSONLRecord(r, 100)
	if err != nil || tooLong || string(line) != "cd" {
		t.Fatalf("record 2 = %q tooLong=%v err=%v", line, tooLong, err)
	}
	if _, _, err := readJSONLRecord(r, 100); err != io.EOF {
		t.Fatalf("expected EOF, got %v", err)
	}
}

func TestReadJSONLRecordCRLF(t *testing.T) {
	r := bufio.NewReaderSize(strings.NewReader("ab\r\ncd\r\n"), 1024)

	line, tooLong, err := readJSONLRecord(r, 100)
	if err != nil || tooLong || string(line) != "ab" {
		t.Fatalf("record 1 = %q tooLong=%v err=%v", line, tooLong, err)
	}
	line, tooLong, err = readJSONLRecord(r, 100)
	if err != nil || tooLong || string(line) != "cd" {
		t.Fatalf("record 2 = %q tooLong=%v err=%v", line, tooLong, err)
	}
}

func TestReadJSONLRecordNoTrailingNewline(t *testing.T) {
	r := bufio.NewReaderSize(strings.NewReader("ab\ncd"), 1024)

	line, tooLong, err := readJSONLRecord(r, 100)
	if err != nil || tooLong || string(line) != "ab" {
		t.Fatalf("record 1 = %q tooLong=%v err=%v", line, tooLong, err)
	}
	line, tooLong, err = readJSONLRecord(r, 100)
	if err != nil || tooLong || string(line) != "cd" {
		t.Fatalf("record 2 = %q tooLong=%v err=%v", line, tooLong, err)
	}
	if _, _, err := readJSONLRecord(r, 100); err != io.EOF {
		t.Fatalf("expected EOF, got %v", err)
	}
}

func TestReadJSONLRecordLengthBoundary(t *testing.T) {
	// Exactly N bytes is allowed; N+1 is too long. CRLF terminator is not
	// counted against the limit.
	r := bufio.NewReaderSize(strings.NewReader("12\n"), 4)
	line, tooLong, err := readJSONLRecord(r, 2)
	if err != nil || tooLong || string(line) != "12" {
		t.Fatalf("N bytes = %q tooLong=%v err=%v", line, tooLong, err)
	}

	r = bufio.NewReaderSize(strings.NewReader("123\n"), 5)
	if _, tooLong, err := readJSONLRecord(r, 2); err != nil || !tooLong {
		t.Fatalf("N+1 bytes tooLong=%v err=%v, want tooLong", tooLong, err)
	}

	r = bufio.NewReaderSize(strings.NewReader("12\r\n"), 4)
	line, tooLong, err = readJSONLRecord(r, 2)
	if err != nil || tooLong || string(line) != "12" {
		t.Fatalf("N bytes CRLF = %q tooLong=%v err=%v", line, tooLong, err)
	}
}

func TestReadJSONLRecordTooLongThenRecover(t *testing.T) {
	r := bufio.NewReaderSize(strings.NewReader("345\n6\n"), 4)

	if _, tooLong, err := readJSONLRecord(r, 2); err != nil || !tooLong {
		t.Fatalf("record 1 tooLong=%v err=%v, want tooLong", tooLong, err)
	}
	line, tooLong, err := readJSONLRecord(r, 2)
	if err != nil || tooLong || string(line) != "6" {
		t.Fatalf("record 2 = %q tooLong=%v err=%v", line, tooLong, err)
	}
}

func TestIsBlankJSONLLine(t *testing.T) {
	for _, s := range []string{"", "   ", "\t", "\t  \t"} {
		if !isBlankJSONLLine([]byte(s)) {
			t.Errorf("%q should be blank", s)
		}
	}
	for _, s := range []string{`{"a":1}`, `" "`, `  {"a":1}  `, "12"} {
		if isBlankJSONLLine([]byte(s)) {
			t.Errorf("%q should not be blank", s)
		}
	}
}

func TestProcessJSONLBasicOrderAndCompact(t *testing.T) {
	compiled := mustCompileJSONL(t, "a")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{\"a\":1}\n{\"a\":2}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 0 {
		t.Fatalf("exit = %d, stderr=%q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLNullOutput(t *testing.T) {
	compiled := mustCompileJSONL(t, "missing")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 0 {
		t.Fatalf("exit = %d, stderr=%q", code, errOut.String())
	}
	if got, want := out.String(), "null\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLBlankLinesSkipped(t *testing.T) {
	compiled := mustCompileJSONL(t, "name")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{\"name\":\"Ada\"}\n\n  \n\t\n{\"name\":\"Lin\"}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 0 {
		t.Fatalf("exit = %d, stderr=%q", code, errOut.String())
	}
	if got, want := out.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLInvalidJSONStop(t *testing.T) {
	compiled := mustCompileJSONL(t, "name")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if got, want := out.String(), "\"Ada\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q, want line number and category", errOut.String())
	}
}

func TestProcessJSONLInvalidJSONSkip(t *testing.T) {
	compiled := mustCompileJSONL(t, "name")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n"), &out, &errOut, compiled, "skip", 1024)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if got, want := out.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut.String())
	}
}

func TestProcessJSONLPhysicalLineNumberWithBlankLines(t *testing.T) {
	compiled := mustCompileJSONL(t, "name")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{\"name\":\"Ada\"}\n\n  \n{bad\n{\"name\":\"Lin\"}\n"), &out, &errOut, compiled, "skip", 1024)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "line 4") {
		t.Fatalf("stderr = %q, want physical line 4", errOut.String())
	}
}

func TestProcessJSONLTooLongStop(t *testing.T) {
	compiled := mustCompileJSONL(t, "@")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("12\n345\n6\n"), &out, &errOut, compiled, "stop", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if got, want := out.String(), "12\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want line number and category", errOut.String())
	}
}

func TestProcessJSONLTooLongSkipRecovers(t *testing.T) {
	compiled := mustCompileJSONL(t, "@")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("12\n345\n6\n"), &out, &errOut, compiled, "skip", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if got, want := out.String(), "12\n6\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut.String())
	}
}

func TestProcessJSONLTooLongWhitespaceLine(t *testing.T) {
	// A whitespace-only line longer than the limit is a too-long record, not a
	// skipped blank line (length is checked before blankness).
	compiled := mustCompileJSONL(t, "@")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("   \n12\n"), &out, &errOut, compiled, "skip", 2)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if got, want := out.String(), "12\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want line 1 too-long diagnostic", errOut.String())
	}
}

func TestProcessJSONLEvaluationErrorStop(t *testing.T) {
	compiled := mustCompileJSONL(t, "length(@)")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("5\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "evaluation error") {
		t.Fatalf("stderr = %q, want line number and category", errOut.String())
	}
}

func TestProcessJSONLEvaluationErrorSkipContinues(t *testing.T) {
	compiled := mustCompileJSONL(t, "length(@)")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("5\n\"ok\"\n"), &out, &errOut, compiled, "skip", 1024)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if got, want := out.String(), "2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestProcessJSONLTrailingGarbageBadLine(t *testing.T) {
	compiled := mustCompileJSONL(t, "@")
	var out, errOut bytes.Buffer
	code := processJSONL(strings.NewReader("{}{}\n"), &out, &errOut, compiled, "stop", 1024)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q, want line 1 parse diagnostic", errOut.String())
	}
}

func TestProcessJSONLReadError(t *testing.T) {
	compiled := mustCompileJSONL(t, "@")
	var out, errOut bytes.Buffer
	code := processJSONL(failReader{}, &out, &errOut, compiled, "skip", 1024)
	if code != 3 {
		t.Fatalf("exit = %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "read error") {
		t.Fatalf("stderr = %q, want read error", errOut.String())
	}
}

func TestProcessJSONLWriteError(t *testing.T) {
	compiled := mustCompileJSONL(t, "@")
	var errOut bytes.Buffer
	code := processJSONL(strings.NewReader("1\n"), failWriter{}, &errOut, compiled, "skip", 1024)
	if code != 3 {
		t.Fatalf("exit = %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "write error") {
		t.Fatalf("stderr = %q, want write error", errOut.String())
	}
}

func TestProcessJSONLEmitsBeforeEOF(t *testing.T) {
	compiled := mustCompileJSONL(t, "name")
	inR, inW := io.Pipe()
	var out, errOut syncBuffer

	done := make(chan int, 1)
	go func() {
		done <- processJSONL(inR, &out, &errOut, compiled, "stop", 1024)
	}()

	// Write the first record and observe its result while the input pipe is
	// still open (i.e., before EOF).
	if _, err := inW.Write([]byte("{\"name\":\"Ada\"}\n")); err != nil {
		t.Fatal(err)
	}
	if !out.waitFor("\"Ada\"\n", 2*time.Second) {
		t.Fatalf("first record not emitted before EOF; output so far %q", out.String())
	}

	if _, err := inW.Write([]byte("{\"name\":\"Lin\"}\n")); err != nil {
		t.Fatal(err)
	}
	if err := inW.Close(); err != nil {
		t.Fatal(err)
	}

	if code := <-done; code != 0 {
		t.Fatalf("exit = %d, stderr=%q", code, errOut.String())
	}
	if got, want := out.String(), "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestRunMainJSONLConflicts(t *testing.T) {
	cases := []struct {
		name string
		args []string
	}{
		{"ast", []string{"--jsonl", "--ast", "@"}},
		{"unquoted flag", []string{"--jsonl", "-u", "@"}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			code, _, stderr := runMainWithIO(t, "", tc.args...)
			if code != 1 {
				t.Fatalf("exit = %d, want 1; stderr=%q", code, stderr)
			}
		})
	}

	t.Run("unquoted env", func(t *testing.T) {
		t.Setenv("JP_UNQUOTED", "true")
		code, _, stderr := runMainWithIO(t, "", "--jsonl", "@")
		if code != 1 {
			t.Fatalf("exit = %d, want 1; stderr=%q", code, stderr)
		}
		if !strings.Contains(stderr, "--unquoted") {
			t.Fatalf("stderr = %q, want conflict message", stderr)
		}
	})
}

func TestRunMainJSONLInvalidOptions(t *testing.T) {
	cases := []struct {
		name string
		args []string
	}{
		{"bad on-error", []string{"--jsonl", "--on-error=bogus", "@"}},
		{"max-record-bytes zero", []string{"--jsonl", "--max-record-bytes=0", "@"}},
		{"max-record-bytes too high", []string{"--jsonl", "--max-record-bytes=67108865", "@"}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			code, _, _ := runMainWithIO(t, "", tc.args...)
			if code != 1 {
				t.Fatalf("exit = %d, want 1", code)
			}
		})
	}
}

func TestRunMainJSONLViaFile(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(input, []byte("{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n"), 0644); err != nil {
		t.Fatal(err)
	}

	code, stdout, stderr := runMainWithIO(t, "", "--jsonl", "--on-error=skip", "-f", input, "name")
	if code != 2 {
		t.Fatalf("exit = %d, want 2; stderr=%q", code, stderr)
	}
	if got, want := stdout, "\"Ada\"\n\"Lin\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("stderr = %q, want line 2", stderr)
	}
}

func TestRunMainJSONLViaExprFile(t *testing.T) {
	dir := t.TempDir()
	expr := filepath.Join(dir, "expr")
	if err := os.WriteFile(expr, []byte("name"), 0644); err != nil {
		t.Fatal(err)
	}

	code, stdout, _ := runMainWithIO(t, "{\"name\":\"Ada\"}\n", "--jsonl", "-e", expr)
	if code != 0 {
		t.Fatalf("exit = %d, want 0", code)
	}
	if got, want := stdout, "\"Ada\"\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestRunMainJSONLBadExpression(t *testing.T) {
	code, _, _ := runMainWithIO(t, "", "--jsonl", "bax[expre]ssion")
	if code != 1 {
		t.Fatalf("exit = %d, want 1", code)
	}
}

func TestRunMainNewOptionsWithoutJSONL(t *testing.T) {
	cases := []struct {
		name string
		args []string
	}{
		{"on-error", []string{"--on-error=skip", "@"}},
		{"max-record-bytes", []string{"--max-record-bytes=5", "@"}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			code, _, stderr := runMainWithIO(t, "1\n", tc.args...)
			if code != 1 {
				t.Fatalf("exit = %d, want 1; stderr=%q", code, stderr)
			}
		})
	}
}

func TestRunMainLegacyRegression(t *testing.T) {
	dir := t.TempDir()
	input := filepath.Join(dir, "input.json")
	if err := os.WriteFile(input, []byte(`{"foo": "bar"}`), 0644); err != nil {
		t.Fatal(err)
	}

	t.Run("basic search", func(t *testing.T) {
		code, stdout, stderr := runMainWithIO(t, "", "-f", input, "foo")
		if code != 0 {
			t.Fatalf("exit = %d, stderr=%q", code, stderr)
		}
		if got, want := stdout, "\"bar\"\n"; got != want {
			t.Fatalf("stdout = %q, want %q", got, want)
		}
	})

	t.Run("unquoted", func(t *testing.T) {
		code, stdout, _ := runMainWithIO(t, "", "-u", "-f", input, "foo")
		if code != 0 {
			t.Fatalf("exit = %d", code)
		}
		if got, want := stdout, "bar\n"; got != want {
			t.Fatalf("stdout = %q, want %q", got, want)
		}
	})

	t.Run("ast", func(t *testing.T) {
		code, stdout, _ := runMainWithIO(t, "", "--ast", "foo")
		if code != 0 {
			t.Fatalf("exit = %d", code)
		}
		if !strings.Contains(stdout, "ASTField") {
			t.Fatalf("stdout = %q, want AST output", stdout)
		}
	})

	t.Run("bad expression", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "", "-f", input, "bax[expre]ssion")
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
	})

	t.Run("bad input json", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "{bad\n", "foo")
		if code != 2 {
			t.Fatalf("exit = %d, want 2", code)
		}
	})

	t.Run("missing argument", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "")
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
	})

	t.Run("missing input file", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "", "-f", filepath.Join(dir, "nope.json"), "foo")
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
	})

	t.Run("expr file", func(t *testing.T) {
		expr := filepath.Join(dir, "expr")
		if err := os.WriteFile(expr, []byte("foo"), 0644); err != nil {
			t.Fatal(err)
		}
		code, stdout, stderr := runMainWithIO(t, "", "-f", input, "-e", expr)
		if code != 0 {
			t.Fatalf("exit = %d, stderr=%q", code, stderr)
		}
		if got, want := stdout, "\"bar\"\n"; got != want {
			t.Fatalf("stdout = %q, want %q", got, want)
		}
	})

	t.Run("missing expr file", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "", "-e", filepath.Join(dir, "nope"))
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
	})

	t.Run("ast syntax error", func(t *testing.T) {
		code, _, stderr := runMainWithIO(t, "", "--ast", "bax[expre]ssion")
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
		if !strings.Contains(stderr, "SyntaxError") {
			t.Fatalf("stderr = %q, want syntax highlight", stderr)
		}
	})

	t.Run("compact", func(t *testing.T) {
		nested := filepath.Join(dir, "nested.json")
		if err := os.WriteFile(nested, []byte(`{"foo":{"bar":"baz"}}`), 0644); err != nil {
			t.Fatal(err)
		}
		code, stdout, _ := runMainWithIO(t, "", "-c", "-f", nested, "foo")
		if code != 0 {
			t.Fatalf("exit = %d", code)
		}
		if got, want := stdout, "{\"bar\":\"baz\"}\n"; got != want {
			t.Fatalf("stdout = %q, want %q", got, want)
		}
	})

	t.Run("evaluation error", func(t *testing.T) {
		numInput := filepath.Join(dir, "num.json")
		if err := os.WriteFile(numInput, []byte("5"), 0644); err != nil {
			t.Fatal(err)
		}
		code, _, stderr := runMainWithIO(t, "", "-f", numInput, "length(@)")
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
		if !strings.Contains(stderr, "Error evaluating JMESPath expression") {
			t.Fatalf("stderr = %q", stderr)
		}
	})
}

func TestNewJPApp(t *testing.T) {
	app := newJPApp()
	if app.Name != "jp" {
		t.Fatalf("name = %q", app.Name)
	}
	if app.Action == nil {
		t.Fatal("action not set")
	}
	if len(app.Flags) != 8 {
		t.Fatalf("flags = %d, want 8", len(app.Flags))
	}
}

func TestRunMainJSONLExpressionErrors(t *testing.T) {
	dir := t.TempDir()

	t.Run("missing expr file", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "", "--jsonl", "-e", filepath.Join(dir, "nope"))
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
	})

	t.Run("missing argument", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "", "--jsonl")
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
	})

	t.Run("missing input file", func(t *testing.T) {
		code, _, _ := runMainWithIO(t, "", "--jsonl", "-f", filepath.Join(dir, "nope.jsonl"), "@")
		if code != 1 {
			t.Fatalf("exit = %d, want 1", code)
		}
	})
}

func TestRunMainJSONLCompactCompatible(t *testing.T) {
	code, stdout, _ := runMainWithIO(t, "{\"a\":1}\n", "--jsonl", "-c", "a")
	if code != 0 {
		t.Fatalf("exit = %d, want 0", code)
	}
	if got, want := stdout, "1\n"; got != want {
		t.Fatalf("stdout = %q, want %q", got, want)
	}
}

func TestReadJSONLRecordTooLongAcrossBuffer(t *testing.T) {
	// A record spanning multiple buffer fills: the discard loop keeps reading
	// until the terminating newline is found.
	r := bufio.NewReaderSize(strings.NewReader("abcdefghijklmnopqrstuvwxyz0123456789abcd\nx\n"), 16)
	if _, tooLong, err := readJSONLRecord(r, 2); err != nil || !tooLong {
		t.Fatalf("first record tooLong=%v err=%v, want tooLong", tooLong, err)
	}
	line, tooLong, err := readJSONLRecord(r, 2)
	if err != nil || tooLong || string(line) != "x" {
		t.Fatalf("second record = %q tooLong=%v err=%v", line, tooLong, err)
	}
}

func TestReadJSONLRecordTooLongLastLineNoNewline(t *testing.T) {
	// A final too-long record without a trailing newline terminates the
	// discard loop at EOF.
	r := bufio.NewReaderSize(strings.NewReader("abcdefghijklmnopq"), 16)
	if _, tooLong, err := readJSONLRecord(r, 2); err != nil || !tooLong {
		t.Fatalf("tooLong=%v err=%v, want tooLong and nil err", tooLong, err)
	}
}
