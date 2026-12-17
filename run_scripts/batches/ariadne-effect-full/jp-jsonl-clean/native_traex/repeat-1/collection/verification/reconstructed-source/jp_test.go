package main

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"io"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/urfave/cli"
)

// newTestContext builds a *cli.Context from the same flags the real binary
// exposes, so runMain can be exercised directly without spawning a process.
func newTestContext(t *testing.T, args ...string) *cli.Context {
	t.Helper()
	app := newApp()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	set.SetOutput(io.Discard)
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse %v: %v", args, err)
	}
	normalizeTestFlags(app.Flags, set)
	return cli.NewContext(app, set, nil)
}

// normalizeTestFlags mirrors urfave/cli's normalizeFlags so that a value set
// through a short alias (e.g. -c) is visible when looked up by its primary
// name (e.g. compact).
func normalizeTestFlags(flags []cli.Flag, set *flag.FlagSet) {
	visited := make(map[string]bool)
	set.Visit(func(f *flag.Flag) {
		visited[f.Name] = true
	})
	for _, f := range flags {
		parts := strings.Split(f.GetName(), ",")
		if len(parts) == 1 {
			continue
		}
		var source *flag.Flag
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if visited[name] {
				if source != nil {
					break
				}
				source = set.Lookup(name)
			}
		}
		if source == nil {
			continue
		}
		for _, name := range parts {
			name = strings.TrimSpace(name)
			if !visited[name] {
				_ = set.Set(name, source.Value.String())
			}
		}
	}
}

// runMainWithIO runs runMain with the given stdin content and captures stdout
// and stderr, restoring the process streams afterwards.
func runMainWithIO(t *testing.T, ctx *cli.Context, stdinContent string) (int, string, string) {
	t.Helper()

	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr

	var inFile *os.File
	if stdinContent != "" {
		f, err := os.CreateTemp("", "jp-test-stdin-*")
		if err != nil {
			t.Fatal(err)
		}
		if _, err := f.WriteString(stdinContent); err != nil {
			t.Fatal(err)
		}
		if _, err := f.Seek(0, io.SeekStart); err != nil {
			t.Fatal(err)
		}
		os.Stdin = f
		inFile = f
	}

	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	os.Stdout = outW
	os.Stderr = errW

	code := runMain(ctx)

	outW.Close()
	errW.Close()
	os.Stdin = oldIn
	os.Stdout = oldOut
	os.Stderr = oldErr
	if inFile != nil {
		inFile.Close()
		os.Remove(inFile.Name())
	}

	var outBuf, errBuf bytes.Buffer
	io.Copy(&outBuf, outR)
	io.Copy(&errBuf, errR)
	outR.Close()
	errR.Close()
	return code, outBuf.String(), errBuf.String()
}

func writeTempFile(t *testing.T, content string) string {
	t.Helper()
	f, err := os.CreateTemp("", "jp-test-*")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := f.WriteString(content); err != nil {
		t.Fatal(err)
	}
	name := f.Name()
	f.Close()
	t.Cleanup(func() { os.Remove(name) })
	return name
}

// ---------- runJSONL ----------

func TestJSONLBasicOrderAndCompact(t *testing.T) {
	in := strings.NewReader("{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("name", in, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %s", code, errOut.String())
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestJSONLNullResult(t *testing.T) {
	in := strings.NewReader("{}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("missing", in, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %s", code, errOut.String())
	}
	if out.String() != "null\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestJSONLEmptyInputSucceeds(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("@", strings.NewReader(""), &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %s", code, errOut.String())
	}
	if out.String() != "" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	in := strings.NewReader("\n  \t \n{\"a\":1}\n\n{\"a\":2}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("a", in, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code != 0 {
		t.Fatalf("code = %d, stderr = %s", code, errOut.String())
	}
	if out.String() != "1\n2\n" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestJSONLStopKeepsPriorOutput(t *testing.T) {
	in := strings.NewReader("{\"name\":\"Ada\"}\n{bad\n{\"name\":\"Lin\"}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("name", in, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "\"Ada\"\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLSkipContinues(t *testing.T) {
	in := strings.NewReader("{\"name\":\"Ada\"}\n{bad\n\n{\"name\":\"Lin\"}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("name", in, &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLSkipOverlongRecovery(t *testing.T) {
	in := strings.NewReader("12\n345\n6")
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "12\n6\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLSkipOverlongRecoveryCRLF(t *testing.T) {
	in := strings.NewReader("12\r\n345\r\n6")
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "12\n6\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLLengthBoundary(t *testing.T) {
	// Exactly maxBytes bytes is accepted; maxBytes+1 is rejected.
	in := strings.NewReader("12\n123\n")
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "12\n" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 2") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLOverlongBlankStillCountsAsTooLong(t *testing.T) {
	// Length is checked before blank-line detection: an overlong whitespace
	// line is a bad record, not a skipped blank.
	in := strings.NewReader("   \n")
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "skip", 2)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "record too long") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLMultipleValuesIsBadRecord(t *testing.T) {
	in := strings.NewReader("{}{}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLTrailingGarbageIsBadRecord(t *testing.T) {
	in := strings.NewReader("{\"a\":1} x\n")
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestJSONLCompileError(t *testing.T) {
	in := strings.NewReader("{}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("foo[", in, &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if out.String() != "" {
		t.Fatalf("output = %q", out.String())
	}
}

func TestJSONLEvalErrorIsBadRecord(t *testing.T) {
	in := strings.NewReader("{}\n")
	var out, errOut bytes.Buffer
	code := runJSONL("nope(@)", in, &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 2 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut.String(), "line 1") || !strings.Contains(errOut.String(), "evaluation error") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

// failingReader returns data once, then a non-EOF error.
type failingReader struct {
	data []byte
	err  error
	done bool
}

func (f *failingReader) Read(p []byte) (int, error) {
	if !f.done {
		f.done = true
		return copy(p, f.data), nil
	}
	return 0, f.err
}

func TestJSONLReadErrorIsFatal(t *testing.T) {
	in := &failingReader{err: errors.New("boom")}
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut.String(), "boom") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLReadErrorAfterRecordIsFatal(t *testing.T) {
	in := &failingReader{data: []byte("12\n"), err: errors.New("boom")}
	var out, errOut bytes.Buffer
	code := runJSONL("@", in, &out, &errOut, "skip", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("code = %d", code)
	}
	// The complete record was already emitted before the stream failed.
	if out.String() != "12\n" {
		t.Fatalf("output = %q", out.String())
	}
}

type failingWriter struct{ err error }

func (w *failingWriter) Write(p []byte) (int, error) { return 0, w.err }

func TestJSONLWriteErrorIsFatal(t *testing.T) {
	in := strings.NewReader("{\"a\":1}\n")
	var errOut bytes.Buffer
	code := runJSONL("@", in, &failingWriter{err: errors.New("no space")}, &errOut, "skip", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut.String(), "no space") {
		t.Fatalf("stderr = %q", errOut.String())
	}
}

func TestJSONLStreamsBeforeEOF(t *testing.T) {
	inR, inW := io.Pipe()
	outR, outW := io.Pipe()
	defer inR.Close()
	defer outW.Close()

	var errOut bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONL("name", inR, outW, &errOut, "stop", defaultMaxRecordBytes)
	}()

	if _, err := inW.Write([]byte("{\"name\":\"Ada\"}\n")); err != nil {
		t.Fatal(err)
	}

	type readResult struct {
		n    int
		data []byte
		err  error
	}
	readCh := make(chan readResult, 1)
	go func() {
		buf := make([]byte, 16)
		n, err := outR.Read(buf)
		readCh <- readResult{n: n, data: buf, err: err}
	}()

	select {
	case res := <-readCh:
		if res.err != nil {
			t.Fatalf("read error: %v", res.err)
		}
		if string(res.data[:res.n]) != "\"Ada\"\n" {
			t.Fatalf("first output = %q", res.data[:res.n])
		}
	case <-time.After(3 * time.Second):
		t.Fatal("no output before EOF")
	}

	// Still holding stdin open, the reader has produced a result already.
	inW.Close()
	if code := <-done; code != 0 {
		t.Fatalf("code = %d, stderr = %s", code, errOut.String())
	}
	outR.Close()
}

// ---------- readRecord / isBlank ----------

func TestReadRecordLFCRLFAndNoNewline(t *testing.T) {
	cases := []struct {
		name string
		in   string
		want []string
	}{
		{"lf", "a\nb\nc\n", []string{"a", "b", "c"}},
		{"crlf", "a\r\nb\r\nc\r\n", []string{"a", "b", "c"}},
		{"no-final-newline", "a\nb\nc", []string{"a", "b", "c"}},
		{"blank-lines", "\n\n", []string{"", ""}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			r := newTestReader(tc.in)
			var got []string
			for {
				line, overlong, err := readRecord(r, 1024)
				if err == io.EOF {
					break
				}
				if err != nil {
					t.Fatal(err)
				}
				if overlong {
					t.Fatalf("unexpected overlong: %q", line)
				}
				got = append(got, string(line))
			}
			if len(got) != len(tc.want) {
				t.Fatalf("got %d records %v, want %v", len(got), got, tc.want)
			}
			for i := range got {
				if got[i] != tc.want[i] {
					t.Fatalf("record %d = %q, want %q", i, got[i], tc.want[i])
				}
			}
		})
	}
}

func TestReadRecordOverlong(t *testing.T) {
	r := newTestReader("123\n45\n")
	line, overlong, err := readRecord(r, 2)
	if err != nil {
		t.Fatal(err)
	}
	if !overlong || line != nil {
		t.Fatalf("first = (%q, %v)", line, overlong)
	}
	line, overlong, err = readRecord(r, 2)
	if err != nil {
		t.Fatal(err)
	}
	if overlong || string(line) != "45" {
		t.Fatalf("second = (%q, %v)", line, overlong)
	}
}

func TestReadRecordEmptyInput(t *testing.T) {
	line, overlong, err := readRecord(newTestReader(""), 2)
	if err != io.EOF || overlong || line != nil {
		t.Fatalf("got (%q, %v, %v)", line, overlong, err)
	}
}

func TestReadRecordOverlongAtEOF(t *testing.T) {
	line, overlong, err := readRecord(newTestReader("123"), 2)
	if err != nil {
		t.Fatal(err)
	}
	if !overlong || line != nil {
		t.Fatalf("got (%q, %v)", line, overlong)
	}
}

func TestReadRecordLoneCRIsContent(t *testing.T) {
	line, overlong, err := readRecord(newTestReader("a\rb\n"), 10)
	if err != nil {
		t.Fatal(err)
	}
	if overlong || string(line) != "a\rb" {
		t.Fatalf("got (%q, %v)", line, overlong)
	}
}

func TestReadRecordTrailingCRAtEOF(t *testing.T) {
	// A lone '\r' at EOF is record content, not a CRLF terminator.
	line, overlong, err := readRecord(newTestReader("ab\r"), 10)
	if err != nil {
		t.Fatal(err)
	}
	if overlong || string(line) != "ab\r" {
		t.Fatalf("got (%q, %v)", line, overlong)
	}
}

func TestIsBlank(t *testing.T) {
	cases := []struct {
		in   string
		want bool
	}{
		{"", true},
		{"   ", true},
		{"\t\r", true},
		{"a", false},
		{"\"   \"", false},
		{" {", false},
	}
	for _, tc := range cases {
		if got := isBlank([]byte(tc.in)); got != tc.want {
			t.Fatalf("isBlank(%q) = %v, want %v", tc.in, got, tc.want)
		}
	}
}

// ---------- runMain: legacy regression ----------

func TestLegacyBasicSearch(t *testing.T) {
	code, out, _ := runMainWithIO(t, newTestContext(t, "foo"), "{\"foo\": \"bar\"}\n")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestLegacyPrettyPrint(t *testing.T) {
	code, out, _ := runMainWithIO(t, newTestContext(t, "foo"), "{\"foo\": [1, 2]}\n")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if out != "[\n  1,\n  2\n]\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestLegacyCompact(t *testing.T) {
	code, out, _ := runMainWithIO(t, newTestContext(t, "-c", "foo"), "{\"foo\": [1, 2]}\n")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if out != "[1,2]\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestLegacyUnquoted(t *testing.T) {
	code, out, _ := runMainWithIO(t, newTestContext(t, "-u", "foo"), "{\"foo\": \"bar\"}\n")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if out != "bar\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestLegacyFileInput(t *testing.T) {
	input := writeTempFile(t, "{\"foo\": \"bar\"}\n")
	code, out, _ := runMainWithIO(t, newTestContext(t, "-f", input, "foo"), "")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if out != "\"bar\"\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestLegacyExprFile(t *testing.T) {
	expr := writeTempFile(t, "foo.bar")
	code, out, _ := runMainWithIO(t, newTestContext(t, "-u", "-e", expr), "{\"foo\": {\"bar\": \"baz\"}}\n")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if out != "baz\n" {
		t.Fatalf("output = %q", out)
	}
}

func TestLegacyBadExpression(t *testing.T) {
	code, _, errOut := runMainWithIO(t, newTestContext(t, "bax[expre]ssion"), "{\"foo\": \"bar\"}\n")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if errOut == "" {
		t.Fatalf("expected stderr")
	}
}

func TestLegacyNoArgs(t *testing.T) {
	code, _, _ := runMainWithIO(t, newTestContext(t), "")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
}

func TestLegacyAST(t *testing.T) {
	code, out, _ := runMainWithIO(t, newTestContext(t, "--ast", "foo"), "")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(out, "ASTField") {
		t.Fatalf("output = %q", out)
	}
}

// ---------- runMain: new option gating and conflicts ----------

func TestLegacyRejectsOnError(t *testing.T) {
	code, _, errOut := runMainWithIO(t, newTestContext(t, "--on-error", "skip", "@"), "{\"a\":1}\n")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut, "only be used with --jsonl") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestLegacyRejectsMaxRecordBytes(t *testing.T) {
	code, _, errOut := runMainWithIO(t, newTestContext(t, "--max-record-bytes", "10", "@"), "{\"a\":1}\n")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut, "only be used with --jsonl") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJSONLRejectsAST(t *testing.T) {
	code, _, errOut := runMainWithIO(t, newTestContext(t, "--jsonl", "--ast", "@"), "")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut, "--ast") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJSONLRejectsUnquotedFlag(t *testing.T) {
	code, _, errOut := runMainWithIO(t, newTestContext(t, "--jsonl", "-u", "@"), "")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut, "--unquoted") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJSONLRejectsUnquotedEnv(t *testing.T) {
	t.Setenv("JP_UNQUOTED", "true")
	code, _, errOut := runMainWithIO(t, newTestContext(t, "--jsonl", "@"), "")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut, "--unquoted") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJSONLRejectsBadOnError(t *testing.T) {
	code, _, errOut := runMainWithIO(t, newTestContext(t, "--jsonl", "--on-error", "bogus", "@"), "")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut, "on-error") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJSONLRejectsBadMaxRecordBytes(t *testing.T) {
	for _, v := range []string{"0", "67108865"} {
		code, _, errOut := runMainWithIO(t, newTestContext(t, "--jsonl", "--max-record-bytes", v, "@"), "")
		if code != 1 {
			t.Fatalf("value %s: code = %d", v, code)
		}
		if !strings.Contains(errOut, "max-record-bytes") {
			t.Fatalf("value %s: stderr = %q", v, errOut)
		}
	}
}

func TestJSONLInputFileOpenFail(t *testing.T) {
	code, _, errOut := runMainWithIO(t, newTestContext(t, "--jsonl", "-f", "/nonexistent/input.json", "@"), "")
	if code != 1 {
		t.Fatalf("code = %d", code)
	}
	if !strings.Contains(errOut, "Error opening input file") {
		t.Fatalf("stderr = %q", errOut)
	}
}

func TestJSONLDispatchThroughRunMain(t *testing.T) {
	code, out, _ := runMainWithIO(t, newTestContext(t, "--jsonl", "name"), "{\"name\":\"Ada\"}\n{\"name\":\"Lin\"}\n")
	if code != 0 {
		t.Fatalf("code = %d", code)
	}
	if out != "\"Ada\"\n\"Lin\"\n" {
		t.Fatalf("output = %q", out)
	}
}

// ---------- newApp / errMsg ----------

func TestNewAppRegistersAllFlags(t *testing.T) {
	app := newApp()
	names := map[string]bool{}
	for _, f := range app.Flags {
		names[strings.Split(f.GetName(), ",")[0]] = true
	}
	for _, want := range []string{"compact", "filename", "expr-file", "unquoted", "ast", "jsonl", "on-error", "max-record-bytes"} {
		if !names[want] {
			t.Fatalf("missing flag %q", want)
		}
	}
}

func TestErrMsgReturnsOne(t *testing.T) {
	if code := errMsg("test"); code != 1 {
		t.Fatalf("code = %d", code)
	}
}

func newTestReader(s string) *bufio.Reader {
	return bufio.NewReader(strings.NewReader(s))
}
