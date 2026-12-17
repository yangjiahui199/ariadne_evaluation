package main

import (
	"bufio"
	"bytes"
	"errors"
	"io"
	"strings"
	"testing"

	"github.com/jmespath/go-jmespath"
)

func runJSONLString(expression, input string) (int, string, string) {
	return runJSONLStringOnErrorMax(expression, input, "stop", defaultMaxRecordBytes)
}

func runJSONLStringOnError(expression, input, onError string) (int, string, string) {
	return runJSONLStringOnErrorMax(expression, input, onError, defaultMaxRecordBytes)
}

func runJSONLStringOnErrorMax(expression, input, onError string, maxBytes int) (int, string, string) {
	var out, errOut bytes.Buffer
	code := runJSONLPipeline(expression, strings.NewReader(input), &out, &errOut, onError, maxBytes)
	return code, out.String(), errOut.String()
}

func readLine(maxBytes int, input string) (string, bool, error) {
	r := bufio.NewReader(strings.NewReader(input))
	content, tooLong, err := readJSONLLine(r, maxBytes)
	return string(content), tooLong, err
}

func TestJSONLReadsLinesInOrder(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":1}\n{\"foo\":2}\n{\"foo\":3}\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n3\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestJSONLOutputsNull(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":1}\n{\"bar\":2}\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if want := "1\nnull\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestJSONLOutputsCompactJSON(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":{\"bar\":\"baz\"}}\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if want := "{\"bar\":\"baz\"}\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestJSONLSkipsBlankLines(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"\n\n{\"foo\":1}\n\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestJSONLBlankLinesCountInPhysicalLineNumbers(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"\n\n{bad}\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2, output = %q, stderr = %q", code, out, errOut)
	}
	if want := "line 3"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty (blank lines produce no output)", out)
	}
}

func TestJSONLHandlesCRLF(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":1}\r\n{\"foo\":2}\r\n")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestJSONLHandlesLastLineWithoutNewline(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":1}\n{\"foo\":2}")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	code, out, errOut := runJSONLString("foo", "")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
}

func TestJSONLBadJSONStopsAtFirstError(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":1}\n{bad}\n{\"foo\":2}\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q (stop after first bad line)", out, want)
	}
	if want := "line 2"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLMultipleJSONValuesOnLine(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":1} {\"foo\":2}\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if want := "multiple JSON values"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
	if want := "line 1"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLTrailingGarbage(t *testing.T) {
	code, out, errOut := runJSONLString("foo",
		"{\"foo\":1} trailing\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if want := "line 1"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLEvalError(t *testing.T) {
	code, out, errOut := runJSONLString("length(@)",
		"{\"foo\":1}\n1\n")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if want := "line 2"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLOnErrorSkipContinuesAndExits2(t *testing.T) {
	code, out, errOut := runJSONLStringOnError("foo",
		"{\"foo\":1}\n{bad}\n{\"foo\":3}\n", "skip")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if want := "1\n3\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if want := "line 2"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLOnErrorSkipNoErrorsExits0(t *testing.T) {
	code, out, errOut := runJSONLStringOnError("foo",
		"{\"foo\":1}\n{\"foo\":2}\n", "skip")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0; stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if errOut != "" {
		t.Fatalf("stderr = %q, want empty", errOut)
	}
}

func TestJSONLOnErrorStopExplicit(t *testing.T) {
	code, out, errOut := runJSONLStringOnError("foo",
		"{\"foo\":1}\n{bad}\n{\"foo\":3}\n", "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if want := "line 2"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLBadExpressionFailsBeforeReading(t *testing.T) {
	code, out, errOut := runJSONLString("bax[expre]ssion", "")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1", code)
	}
	if out != "" {
		t.Fatalf("output = %q, want empty", out)
	}
	if want := "SyntaxError"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLWriteErrorExits3(t *testing.T) {
	compiled, err := jmespath.Compile("foo")
	if err != nil {
		t.Fatalf("compile: %v", err)
	}
	outR, outW := io.Pipe()
	outR.Close()
	var errOut bytes.Buffer
	code := runJSONLReader(compiled, strings.NewReader("{\"foo\":1}\n"), outW, &errOut, "stop", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3; stderr = %q", code, errOut.String())
	}
}

type failingReader struct{}

func (failingReader) Read(p []byte) (int, error) {
	return 0, errors.New("simulated read failure")
}

func TestJSONLReadErrorExits3(t *testing.T) {
	compiled, err := jmespath.Compile("foo")
	if err != nil {
		t.Fatalf("compile: %v", err)
	}
	var out, errOut bytes.Buffer
	code := runJSONLReader(compiled, failingReader{}, &out, &errOut, "stop", defaultMaxRecordBytes)
	if code != 3 {
		t.Fatalf("exit code = %d, want 3; stderr = %q", code, errOut.String())
	}
}

func TestJSONLStreamsBeforeEOF(t *testing.T) {
	compiled, err := jmespath.Compile("foo")
	if err != nil {
		t.Fatalf("compile: %v", err)
	}

	inR, inW := io.Pipe()
	outR, outW := io.Pipe()
	var errOut bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONLReader(compiled, inR, outW, &errOut, "stop", defaultMaxRecordBytes)
	}()

	// Each result must be produced while stdin is still open, i.e. before the
	// reader observes EOF.
	if _, err := inW.Write([]byte("{\"foo\":1}\n")); err != nil {
		t.Fatalf("write first line: %v", err)
	}
	scanner := bufio.NewScanner(outR)
	if !scanner.Scan() {
		t.Fatalf("expected first result before EOF, scan err: %v", scanner.Err())
	}
	if got := scanner.Text(); got != "1" {
		t.Fatalf("first result = %q, want %q", got, "1")
	}

	if _, err := inW.Write([]byte("{\"foo\":2}\n")); err != nil {
		t.Fatalf("write second line: %v", err)
	}
	if !scanner.Scan() {
		t.Fatalf("expected second result before EOF, scan err: %v", scanner.Err())
	}
	if got := scanner.Text(); got != "2" {
		t.Fatalf("second result = %q, want %q", got, "2")
	}

	if err := inW.Close(); err != nil {
		t.Fatalf("close input: %v", err)
	}
	if code := <-done; code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
}

func TestReadJSONLLineLF(t *testing.T) {
	content, tooLong, err := readLine(3, "abc\n")
	if tooLong || err != nil {
		t.Fatalf("content=%q tooLong=%v err=%v", content, tooLong, err)
	}
	if content != "abc" {
		t.Fatalf("content = %q, want %q", content, "abc")
	}
}

func TestReadJSONLLineLFExactBoundary(t *testing.T) {
	content, tooLong, err := readLine(3, "123\n")
	if tooLong || err != nil {
		t.Fatalf("content=%q tooLong=%v err=%v", content, tooLong, err)
	}
	if content != "123" {
		t.Fatalf("content = %q, want %q", content, "123")
	}
}

func TestReadJSONLLineLFOneByteOver(t *testing.T) {
	content, tooLong, err := readLine(3, "1234\n")
	if !tooLong {
		t.Fatalf("expected tooLong, content=%q err=%v", content, err)
	}
	if err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
	if len(content) > 3 {
		t.Fatalf("content length = %d, want <= 3 (bounded)", len(content))
	}
}

func TestReadJSONLLineCRLFNotCounted(t *testing.T) {
	content, tooLong, err := readLine(3, "123\r\n")
	if tooLong || err != nil {
		t.Fatalf("content=%q tooLong=%v err=%v", content, tooLong, err)
	}
	if content != "123" {
		t.Fatalf("content = %q, want %q", content, "123")
	}
}

func TestReadJSONLLineCRLFOneByteOver(t *testing.T) {
	content, tooLong, err := readLine(3, "1234\r\n")
	if !tooLong {
		t.Fatalf("expected tooLong, content=%q err=%v", content, err)
	}
	if err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
}

func TestReadJSONLLineBareCRCountsAsContent(t *testing.T) {
	// A CR not followed by LF is content, so "1\r" is two bytes.
	content, tooLong, err := readLine(1, "1\r")
	if !tooLong {
		t.Fatalf("expected tooLong, content=%q err=%v", content, err)
	}
	if err != io.EOF {
		t.Fatalf("err = %v, want io.EOF", err)
	}
}

func TestReadJSONLLineBlankCRLF(t *testing.T) {
	content, tooLong, err := readLine(3, "\r\n")
	if tooLong || err != nil {
		t.Fatalf("content=%q tooLong=%v err=%v", content, tooLong, err)
	}
	if content != "" {
		t.Fatalf("content = %q, want empty", content)
	}
}

func TestReadJSONLLineEmptyInput(t *testing.T) {
	content, tooLong, err := readLine(3, "")
	if tooLong {
		t.Fatalf("unexpected tooLong, content=%q", content)
	}
	if err != io.EOF {
		t.Fatalf("err = %v, want io.EOF", err)
	}
	if content != "" {
		t.Fatalf("content = %q, want empty", content)
	}
}

func TestReadJSONLLineDoesNotBufferOversizedRecord(t *testing.T) {
	content, tooLong, err := readLine(3, strings.Repeat("x", 1000)+"\n")
	if !tooLong {
		t.Fatalf("expected tooLong, content=%q err=%v", content, err)
	}
	if err != nil {
		t.Fatalf("err = %v, want nil", err)
	}
	if len(content) > 3 {
		t.Fatalf("content length = %d, want <= 3 (bounded)", len(content))
	}
}

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	// Content of exactly maxBytes is allowed.
	code, out, errOut := runJSONLStringOnErrorMax("@", "123\n", "stop", 3)
	if code != 0 {
		t.Fatalf("exit code = %d, want 0; stderr = %q", code, errOut)
	}
	if want := "123\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}

	// Content of maxBytes+1 is a record error in stop mode.
	code, out, errOut = runJSONLStringOnErrorMax("@", "1234\n", "stop", 3)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2", code)
	}
	if want := "line 1"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLMaxRecordBytesBlankLineLengthCheckedFirst(t *testing.T) {
	// A blank line longer than maxBytes is a record error, not silently skipped.
	code, out, errOut := runJSONLStringOnErrorMax("@", "1\n    \n2\n", "skip", 3)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if want := "line 2"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLMaxRecordBytesSkipRecovers(t *testing.T) {
	code, out, errOut := runJSONLStringOnErrorMax("@", "1\n1234\n2\n", "skip", 3)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if want := "1\n2\n"; out != want {
		t.Fatalf("output = %q, want %q (oversized line dropped)", out, want)
	}
	if want := "line 2"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLMaxRecordBytesStopKeepsPriorOutput(t *testing.T) {
	code, out, errOut := runJSONLStringOnErrorMax("@", "1\n1234\n2\n", "stop", 3)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
	if want := "1\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}
	if want := "line 2"; !strings.Contains(errOut, want) {
		t.Fatalf("stderr = %q, want substring %q", errOut, want)
	}
}

func TestJSONLMaxRecordBytesCRLFBoundary(t *testing.T) {
	// Content of exactly maxBytes with a CRLF terminator is allowed.
	code, out, errOut := runJSONLStringOnErrorMax("@", "123\r\n", "stop", 3)
	if code != 0 {
		t.Fatalf("exit code = %d, want 0; stderr = %q", code, errOut)
	}
	if want := "123\n"; out != want {
		t.Fatalf("output = %q, want %q", out, want)
	}

	// One byte over with a CRLF terminator is a record error.
	code, out, errOut = runJSONLStringOnErrorMax("@", "1234\r\n", "stop", 3)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2; stderr = %q", code, errOut)
	}
}
