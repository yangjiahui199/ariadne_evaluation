package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"io/ioutil"
	"os"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

func mustCompile(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("compile %q: %v", expression, err)
	}
	return compiled
}

func runStream(t *testing.T, in io.Reader, out, errOut io.Writer, expr, onError string, maxRecordBytes int) int {
	t.Helper()
	return runJSONLStream(in, out, errOut, mustCompile(t, expr), onError, maxRecordBytes)
}

// runMainWithStdio parses args through the real cli.App flag machinery (so
// short and long flag aliases resolve exactly as they do in production), then
// invokes runMain with the process standard streams swapped for pipes.
func runMainWithStdio(t *testing.T, args []string, stdin string) (code int, stdout, stderr string) {
	t.Helper()
	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr
	defer func() {
		os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr
	}()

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
	defer inR.Close()
	defer outR.Close()
	defer errR.Close()

	os.Stdin, os.Stdout, os.Stderr = inR, outW, errW

	go func() {
		io.WriteString(inW, stdin)
		inW.Close()
	}()

	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Flags = appFlags
	app.Action = func(c *cli.Context) error {
		code = runMain(c)
		return nil
	}
	_ = app.Run(append([]string{"jp"}, args...))

	outW.Close()
	errW.Close()
	outBytes, _ := ioutil.ReadAll(outR)
	errBytes, _ := ioutil.ReadAll(errR)
	return code, string(outBytes), string(errBytes)
}

// syncBuffer is a mutex-guarded bytes.Buffer usable across goroutines.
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

// failingReader returns a fixed amount of data and then a given error.
type failingReader struct {
	data []byte
	err  error
}

func (r *failingReader) Read(p []byte) (int, error) {
	if len(r.data) == 0 {
		return 0, r.err
	}
	n := copy(p, r.data)
	r.data = r.data[n:]
	return n, nil
}

// failingWriter fails every write.
type failingWriter struct{}

func (w *failingWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write failed")
}

// fillThenErrorReader fills the reader buffer with data before returning an
// error on the following read.
type fillThenErrorReader struct {
	remain int
	err    error
}

func (r *fillThenErrorReader) Read(p []byte) (int, error) {
	if r.remain <= 0 {
		return 0, r.err
	}
	n := len(p)
	if n > r.remain {
		n = r.remain
	}
	for i := 0; i < n; i++ {
		p[i] = 'a'
	}
	r.remain -= n
	return n, nil
}

func TestRunJSONLStreamBasic(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n"), &out, &errOut, "name", "stop", 10485776)
	if code != 0 {
		t.Fatalf("code = %d, want 0 (stderr: %s)", code, errOut.String())
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q", out.String())
	}
	if errOut.String() != "" {
		t.Fatalf("stderr = %q, want empty", errOut.String())
	}
}

func TestRunJSONLStreamNullResult(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{}\n"), &out, &errOut, "missing", "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "null\n" {
		t.Fatalf("output = %q, want %q", out.String(), "null\n")
	}
}

func TestRunJSONLStreamEmptyInput(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader(""), &out, &errOut, "@", "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q, want empty", out.String())
	}
}

func TestRunJSONLStreamStopOnBadLine(t *testing.T) {
	var out, errOut bytes.Buffer
	input := "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n"
	code := runStream(t, strings.NewReader(input), &out, &errOut, "name", "stop", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "\"Ada\"\n" {
		t.Fatalf("output = %q, want %q", out.String(), "\"Ada\"\n")
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q, want line 2 and invalid JSON", errOut.String())
	}
}

func TestRunJSONLStreamSkipBadLine(t *testing.T) {
	var out, errOut bytes.Buffer
	input := "{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n"
	code := runStream(t, strings.NewReader(input), &out, &errOut, "name", "skip", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q, want %q", out.String(), "\"Ada\"\n\"Lin\"\n")
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q, want line 2 and invalid JSON", errOut.String())
	}
}

func TestRunJSONLStreamBlankLinesSkipped(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("\n  \n{\"a\":1}\n\t\n{\"a\":2}\n"), &out, &errOut, "a", "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0 (stderr: %s)", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("output = %q, want %q", out.String(), "1\n2\n")
	}
}

func TestRunJSONLStreamCRLFAndNoTrailingNewline(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{\"a\":1}\r\n{\"a\":2}\r\n{\"a\":3}"), &out, &errOut, "a", "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0 (stderr: %s)", code, errOut.String())
	}
	if out.String() != "1\n2\n3\n" {
		t.Fatalf("output = %q, want %q", out.String(), "1\n2\n3\n")
	}
}

func TestRunJSONLStreamMultipleValuesOnLine(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{}{}\n"), &out, &errOut, "@", "stop", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q, want line 1 and invalid JSON", errOut.String())
	}
}

func TestRunJSONLStreamTrailingGarbage(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{\"a\":1} trailing\n"), &out, &errOut, "@", "stop", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q, want invalid JSON", errOut.String())
	}
}

func TestRunJSONLStreamTrailingWhitespaceAllowed(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{\"a\":1}   \n"), &out, &errOut, "a", "stop", 1024)
	if code != 0 {
		t.Fatalf("code = %d, want 0 (stderr: %s)", code, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("output = %q, want %q", out.String(), "1\n")
	}
}

func TestRunJSONLStreamTooLongStop(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("12\n345\n"), &out, &errOut, "@", "stop", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "12\n" {
		t.Fatalf("output = %q, want %q", out.String(), "12\n")
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want line 2 and record too long", errOut.String())
	}
}

func TestRunJSONLStreamTooLongSkipRecovers(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("12\n345\n6\n"), &out, &errOut, "@", "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "12\n6\n" {
		t.Fatalf("output = %q, want %q", out.String(), "12\n6\n")
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want line 2 and record too long", errOut.String())
	}
}

func TestRunJSONLStreamTooLongSkipCRLF(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("12\r\n345\r\n6"), &out, &errOut, "@", "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "12\n6\n" {
		t.Fatalf("output = %q, want %q", out.String(), "12\n6\n")
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want line 2 and record too long", errOut.String())
	}
}

func TestRunJSONLStreamExactMaxAllowed(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("12\n12\r\n"), &out, &errOut, "@", "stop", 2)
	if code != 0 {
		t.Fatalf("code = %d, want 0 (stderr: %s)", code, errOut.String())
	}
	if out.String() != "12\n12\n" {
		t.Fatalf("output = %q, want %q", out.String(), "12\n12\n")
	}
}

func TestRunJSONLStreamMaxPlusOneTooLong(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("123\n"), &out, &errOut, "@", "stop", 2)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want record too long", errOut.String())
	}
}

func TestRunJSONLStreamEvaluationError(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{\"a\":1}\n{\"a\":2}\n"), &out, &errOut, "sort(@)", "skip", 1024)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "evaluation error") {
		t.Fatalf("stderr = %q, want line 1 and evaluation error", errOut.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut.String())
	}
}

func TestRunJSONLStreamReadError(t *testing.T) {
	var out, errOut bytes.Buffer
	in := &failingReader{data: []byte("{\"a\":1}\n"), err: errors.New("read boom")}
	code := runStream(t, in, &out, &errOut, "a", "stop", 1024)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if out.String() != "1\n" {
		t.Fatalf("output = %q, want %q", out.String(), "1\n")
	}
	if !strings.Contains(errOut.String(), "read boom") {
		t.Fatalf("stderr = %q, want read boom", errOut.String())
	}
}

func TestRunJSONLStreamWriteError(t *testing.T) {
	var errOut bytes.Buffer
	code := runStream(t, strings.NewReader("{\"a\":1}\n"), &failingWriter{}, &errOut, "a", "stop", 1024)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "Error writing output") {
		t.Fatalf("stderr = %q, want write error", errOut.String())
	}
}

func TestRunJSONLStreamDiscardEOF(t *testing.T) {
	var out, errOut bytes.Buffer
	in := &fillThenErrorReader{remain: 20, err: io.EOF}
	code := runStream(t, in, &out, &errOut, "@", "skip", 4)
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q, want line 1 and record too long", errOut.String())
	}
}

func TestRunJSONLStreamDiscardError(t *testing.T) {
	var out, errOut bytes.Buffer
	in := &fillThenErrorReader{remain: 20, err: errors.New("read boom")}
	code := runStream(t, in, &out, &errOut, "@", "skip", 4)
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
	if !strings.Contains(errOut.String(), "read boom") {
		t.Fatalf("stderr = %q, want read boom", errOut.String())
	}
}

func TestRunJSONLStreamOutputBeforeEOF(t *testing.T) {
	pr, pw := io.Pipe()
	var out syncBuffer
	var errOut bytes.Buffer
	compiled := mustCompile(t, "foo")

	resultCh := make(chan int, 1)
	go func() {
		resultCh <- runJSONLStream(pr, &out, &errOut, compiled, "stop", 1024)
	}()

	if _, err := pw.Write([]byte("{\"foo\":\"bar\"}\n")); err != nil {
		t.Fatal(err)
	}

	deadline := time.Now().Add(2 * time.Second)
	for !strings.Contains(out.String(), "\"bar\"") {
		if time.Now().After(deadline) {
			t.Fatal("first record result was not produced before EOF")
		}
		time.Sleep(time.Millisecond)
	}

	pw.Close()
	if code := <-resultCh; code != 0 {
		t.Fatalf("code = %d, want 0 (stderr: %s)", code, errOut.String())
	}
	if !strings.HasSuffix(out.String(), "\"bar\"\n") {
		t.Fatalf("output = %q, want trailing %q", out.String(), "\"bar\"\n")
	}
}

func TestReadRecordLine(t *testing.T) {
	tests := []struct {
		name         string
		input        string
		max          int
		wantContent  string
		wantOverflow bool
		wantErr      error
	}{
		{"lf", "hello\n", 100, "hello", false, nil},
		{"crlf", "hello\r\n", 100, "hello", false, nil},
		{"no trailing newline", "hello", 100, "hello", false, nil},
		{"clean eof", "", 100, "", false, io.EOF},
		{"trailing newline only", "\n", 100, "", false, nil},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			br := bufio.NewReaderSize(strings.NewReader(tt.input), tt.max+maxRecordTerminatorBytes)
			content, overflow, err := readRecordLine(br)
			if overflow != tt.wantOverflow {
				t.Fatalf("overflow = %v, want %v", overflow, tt.wantOverflow)
			}
			if err != tt.wantErr {
				t.Fatalf("err = %v, want %v", err, tt.wantErr)
			}
			if string(content) != tt.wantContent {
				t.Fatalf("content = %q, want %q", content, tt.wantContent)
			}
		})
	}
}

func TestReadRecordLineOverflow(t *testing.T) {
	br := bufio.NewReaderSize(&fillThenErrorReader{remain: 20, err: io.EOF}, 4+maxRecordTerminatorBytes)
	content, overflow, err := readRecordLine(br)
	if !overflow {
		t.Fatalf("overflow = false, want true")
	}
	if err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
	if len(content) == 0 {
		t.Fatalf("content empty")
	}
}

func TestStripLineTerminator(t *testing.T) {
	tests := []struct {
		in   string
		want string
	}{
		{"a\n", "a"},
		{"a\r\n", "a"},
		{"a", "a"},
		{"a\r", "a\r"},
		{"\n", ""},
		{"\r\n", ""},
		{"", ""},
	}
	for _, tt := range tests {
		if got := string(stripLineTerminator([]byte(tt.in))); got != tt.want {
			t.Errorf("stripLineTerminator(%q) = %q, want %q", tt.in, got, tt.want)
		}
	}
}

func TestIsBlankLine(t *testing.T) {
	tests := []struct {
		in   string
		want bool
	}{
		{"", true},
		{"   ", true},
		{"\t\t", true},
		{" \t ", true},
		{"{}", false},
		{" a", false},
	}
	for _, tt := range tests {
		if got := isBlankLine([]byte(tt.in)); got != tt.want {
			t.Errorf("isBlankLine(%q) = %v, want %v", tt.in, got, tt.want)
		}
	}
}

func TestDecodeRecord(t *testing.T) {
	if v, err := decodeRecord([]byte("{\"a\":1}")); err != nil {
		t.Fatalf("decode valid: %v", err)
	} else if m, ok := v.(map[string]interface{}); !ok || m["a"] != float64(1) {
		t.Fatalf("decode valid result = %#v", v)
	}
	if _, err := decodeRecord([]byte("{\"a\":1}   ")); err != nil {
		t.Fatalf("decode with trailing whitespace: %v", err)
	}
	if _, err := decodeRecord([]byte("{}{}")); err == nil {
		t.Fatalf("decode multiple values: expected error")
	}
	if _, err := decodeRecord([]byte("{\"a\":1} x")); err == nil {
		t.Fatalf("decode trailing garbage: expected error")
	}
	if _, err := decodeRecord([]byte("{bad")); err == nil {
		t.Fatalf("decode invalid: expected error")
	}
}

func TestEnsureEndOfJSON(t *testing.T) {
	if err := ensureEndOfJSON(json.NewDecoder(bytes.NewReader([]byte("")))); err != nil {
		t.Fatalf("clean end: %v", err)
	}
	if err := ensureEndOfJSON(json.NewDecoder(bytes.NewReader([]byte("{}")))); err == nil {
		t.Fatalf("extra value: expected error")
	}
	if err := ensureEndOfJSON(json.NewDecoder(bytes.NewReader([]byte("x")))); err == nil {
		t.Fatalf("garbage: expected error")
	}
}

func TestReportBadLine(t *testing.T) {
	var buf bytes.Buffer
	reportBadLine(&buf, 3, "record too long", nil)
	if buf.String() != "Error on line 3: record too long\n" {
		t.Fatalf("output = %q", buf.String())
	}
	buf.Reset()
	reportBadLine(&buf, 2, "invalid JSON", errors.New("boom"))
	if buf.String() != "Error on line 2: invalid JSON: boom\n" {
		t.Fatalf("output = %q", buf.String())
	}
}

func TestRunMainNoArgs(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Must provide at least one argument") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainJSONLOnErrorInvalid(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"--jsonl", "--on-error=bad", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Invalid value for --on-error") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainJSONLMaxRecordBytesInvalid(t *testing.T) {
	for _, v := range []string{"0", "67108865", "-1"} {
		code, _, stderr := runMainWithStdio(t, []string{"--jsonl", "--max-record-bytes=" + v, "foo"}, "")
		if code != 1 {
			t.Fatalf("max-record-bytes=%s code = %d, want 1", v, code)
		}
		if !strings.Contains(stderr, "Invalid value for --max-record-bytes") {
			t.Fatalf("max-record-bytes=%s stderr = %q", v, stderr)
		}
	}
}

func TestRunMainJSONLAstConflict(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"--jsonl", "--ast", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "--ast") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainJSONLUnquotedConflict(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"--jsonl", "-u", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "--unquoted") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainJSONLUnquotedEnvConflict(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	code, _, stderr := runMainWithStdio(t, []string{"--jsonl", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "--unquoted") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainOnErrorWithoutJSONL(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"--on-error=skip", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "--jsonl") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainMaxRecordBytesWithoutJSONL(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"--max-record-bytes=5", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "--jsonl") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainJSONLCompileError(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"--jsonl", "bax[expre]ssion"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainJSONLFile(t *testing.T) {
	dir := t.TempDir()
	input := dir + "/input.jsonl"
	if err := ioutil.WriteFile(input, []byte("{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n"), 0644); err != nil {
		t.Fatal(err)
	}
	code, stdout, _ := runMainWithStdio(t, []string{"--jsonl", "-f", input, "name"}, "")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainJSONLStdin(t *testing.T) {
	code, stdout, _ := runMainWithStdio(t, []string{"--jsonl", "name"}, "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainJSONLFileOpenError(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"--jsonl", "-f", "/nonexistent/input.jsonl", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Error opening input file") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainLegacyBasic(t *testing.T) {
	code, stdout, _ := runMainWithStdio(t, []string{"foo"}, "{\"foo\":\"bar\"}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "\"bar\"\n" {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainLegacyCompact(t *testing.T) {
	code, stdout, _ := runMainWithStdio(t, []string{"-c", "foo"}, "{\"foo\": {\"bar\": 1}}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "{\"bar\":1}\n" {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainLegacyUnquoted(t *testing.T) {
	code, stdout, _ := runMainWithStdio(t, []string{"-u", "foo"}, "{\"foo\":\"bar\"}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "bar\n" {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainLegacyUnquotedNonString(t *testing.T) {
	code, stdout, _ := runMainWithStdio(t, []string{"-u", "foo"}, "{\"foo\":[1,2]}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "[\n  1,\n  2\n]\n" {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainLegacyAst(t *testing.T) {
	code, stdout, _ := runMainWithStdio(t, []string{"--ast", "foo"}, "")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if !strings.Contains(stdout, "ASTField") || !strings.Contains(stdout, "foo") {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainLegacyExprFile(t *testing.T) {
	dir := t.TempDir()
	expr := dir + "/expr"
	if err := ioutil.WriteFile(expr, []byte("foo.bar"), 0644); err != nil {
		t.Fatal(err)
	}
	code, stdout, _ := runMainWithStdio(t, []string{"-u", "-e", expr}, "{\"foo\":{\"bar\":\"baz\"}}\n")
	if code != 0 {
		t.Fatalf("code = %d, want 0", code)
	}
	if stdout != "baz\n" {
		t.Fatalf("stdout = %q", stdout)
	}
}

func TestRunMainLegacyExprFileError(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"-e", "/nonexistent/expr"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Error opening expression file") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainLegacyFileOpenError(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"-f", "/nonexistent/input.json", "foo"}, "")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Error opening input file") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainLegacyBadJSON(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"foo"}, "{bad\n")
	if code != 2 {
		t.Fatalf("code = %d, want 2", code)
	}
	if !strings.Contains(stderr, "Error parsing input json") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainLegacyBadExpression(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"bax[expre]ssion"}, "{\"foo\":\"bar\"}\n")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("stderr = %q", stderr)
	}
}

func TestRunMainLegacyRuntimeError(t *testing.T) {
	code, _, stderr := runMainWithStdio(t, []string{"sort(@)"}, "{\"a\":1}\n")
	if code != 1 {
		t.Fatalf("code = %d, want 1", code)
	}
	if !strings.Contains(stderr, "Error evaluating JMESPath expression") {
		t.Fatalf("stderr = %q", stderr)
	}
}
