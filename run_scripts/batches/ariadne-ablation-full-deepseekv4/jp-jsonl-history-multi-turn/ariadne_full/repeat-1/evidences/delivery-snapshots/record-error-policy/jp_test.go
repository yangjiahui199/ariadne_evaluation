package main

import (
	"bytes"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/urfave/cli"
)

func TestJSONLOrderAndCompact(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n{\"a\":2}\n"), &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if errOut.Len() != 0 {
		t.Fatalf("unexpected stderr: %q", errOut.String())
	}
}

func TestJSONLStringResultStaysQuoted(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("foo", strings.NewReader("{\"foo\":\"bar\"}\n"), &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "\"bar\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLNullResult(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n{}\n"), &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\nnull\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLNullLiteralRecord(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("@", strings.NewReader("null\n"), &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "null\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n\n   \n{\"a\":2}\n"), &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n\n{bad}\n"), &out, &errOut, "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr = %q)", code, errOut.String())
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 3") {
		t.Fatalf("stderr = %q, want physical line number 3", errOut.String())
	}
	if !strings.Contains(errOut.String(), "invalid JSON") {
		t.Fatalf("stderr = %q, want bad JSON classification", errOut.String())
	}
}

func TestJSONLBadJSONStopsProcessing(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n{bad}\n{\"a\":3}\n"), &out, &errOut, "stop")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr = %q)", code, errOut.String())
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q (must stop at bad record)", got, want)
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q, want physical line number 2", errOut.String())
	}
}

func TestJSONLCRLFLineEndings(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\r\n{\"a\":2}\r\n"), &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLNoTrailingNewline(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}"), &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLEmptyInput(t *testing.T) {
	for _, input := range []string{"", "\n", "  \n", "\r\n", "\n\r\n  \n"} {
		var out, errOut bytes.Buffer
		code := runJSONL("a", strings.NewReader(input), &out, &errOut, "stop")
		if code != 0 {
			t.Fatalf("input %q: exit code = %d, stderr = %q", input, code, errOut.String())
		}
		if out.Len() != 0 {
			t.Fatalf("input %q: output = %q, want empty", input, out.String())
		}
	}
}

func TestJSONLCompileOnceFailsBeforeInput(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("bax[expre]ssion", strings.NewReader("{\"a\":1}\n"), &out, &errOut, "stop")
	if code == 0 {
		t.Fatalf("expected non-zero exit code for invalid expression")
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty (expression must fail before consuming input)", out.String())
	}
	if !strings.Contains(errOut.String(), "SyntaxError") {
		t.Fatalf("stderr = %q, want a syntax error", errOut.String())
	}
}

func TestJSONLFileInput(t *testing.T) {
	path := filepath.Join(t.TempDir(), "input.jsonl")
	if err := os.WriteFile(path, []byte("{\"a\":1}\n{\"a\":2}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	f, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	var out, errOut bytes.Buffer
	code := runJSONL("a", f, &out, &errOut, "stop")
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLStreamsEachCompleteRecord(t *testing.T) {
	inPr, inPw := io.Pipe()
	outPr, outPw := io.Pipe()
	var errOut bytes.Buffer
	done := make(chan int, 1)
	go func() {
		done <- runJSONL("a", inPr, outPw, &errOut, "stop")
	}()

	// Write the first complete record while keeping stdin open (no Close yet).
	if _, err := inPw.Write([]byte("{\"a\":1}\n")); err != nil {
		t.Fatal(err)
	}

	// The first complete record must be readable from stdout before stdin is
	// closed (i.e. before EOF is signalled). io.Pipe has no read deadline, so
	// read in a goroutine and fail if nothing arrives within the timeout.
	firstCh := make(chan string, 1)
	go func() {
		buf := make([]byte, 1024)
		n, err := outPr.Read(buf)
		if err != nil {
			firstCh <- "READ_ERR:" + err.Error()
			return
		}
		firstCh <- string(buf[:n])
	}()

	select {
	case got := <-firstCh:
		if got, want := got, "1\n"; got != want {
			t.Fatalf("first streamed output = %q, want %q", got, want)
		}
	case <-time.After(2 * time.Second):
		t.Fatalf("first record was not streamed before EOF (timed out waiting)")
	}

	// Write the second record and only then close stdin.
	if _, err := inPw.Write([]byte("{\"a\":2}\n")); err != nil {
		t.Fatal(err)
	}
	if err := inPw.Close(); err != nil {
		t.Fatal(err)
	}

	restCh := make(chan string, 1)
	go func() {
		b, _ := io.ReadAll(outPr)
		restCh <- string(b)
	}()

	code := <-done
	if err := outPw.Close(); err != nil {
		t.Fatal(err)
	}
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := <-restCh, "2\n"; got != want {
		t.Fatalf("remaining output = %q, want %q", got, want)
	}
}

func TestOnErrorFlagDefaultsToStop(t *testing.T) {
	app := newApp()
	app.Action = func(c *cli.Context) error {
		if got := c.String("on-error"); got != "stop" {
			t.Errorf("default --on-error = %q, want %q", got, "stop")
		}
		return nil
	}
	if err := app.Run([]string{"jp", "@"}); err != nil {
		t.Fatalf("app.Run: %v", err)
	}
}

func TestValidateOnError(t *testing.T) {
	tests := []struct {
		value string
		code  int
	}{
		{"stop", 0},
		{"skip", 0},
		{"foo", 1},
		{"", 1},
		{"STOP", 1},
		{"Skip", 1},
	}
	for _, tc := range tests {
		var errOut bytes.Buffer
		if code := validateOnError(tc.value, &errOut); code != tc.code {
			t.Errorf("validateOnError(%q) = %d, want %d (stderr=%q)", tc.value, code, tc.code, errOut.String())
		}
		if tc.code == 1 && !strings.Contains(errOut.String(), "Invalid --on-error value") {
			t.Errorf("validateOnError(%q) stderr = %q, want invalid-value message", tc.value, errOut.String())
		}
		if tc.code == 0 && errOut.Len() != 0 {
			t.Errorf("validateOnError(%q) wrote unexpected stderr: %q", tc.value, errOut.String())
		}
	}
}

// TestJSONLStopOnRecordErrors covers the four record-level error categories in
// stop mode: each must report the physical line number, keep any previously
// written output and exit 2 without processing later records.
func TestJSONLStopOnRecordErrors(t *testing.T) {
	tests := []struct {
		name        string
		expr        string
		input       string
		wantOut     string
		wantLine    string
		wantErrKind string
	}{
		{"bad json", "a", "{\"a\":1}\n{bad}\n{\"a\":3}\n", "1\n", "line 2", "invalid JSON"},
		{"multiple values", "a", "{\"a\":1}\n{\"a\":2} {\"a\":3}\n{\"a\":4}\n", "1\n", "line 2", "multiple JSON values"},
		{"trailing garbage", "a", "{\"a\":1}\n{\"a\":2} xyz\n{\"a\":4}\n", "1\n", "line 2", "trailing garbage"},
		{"eval error", "length(@)", "{\"a\":1}\n42\n{\"a\":2}\n", "1\n", "line 2", "Error evaluating JMESPath expression"},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			var out, errOut bytes.Buffer
			code := runJSONL(tc.expr, strings.NewReader(tc.input), &out, &errOut, "stop")
			if code != 2 {
				t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
			}
			if out.String() != tc.wantOut {
				t.Fatalf("output = %q, want %q", out.String(), tc.wantOut)
			}
			if !strings.Contains(errOut.String(), tc.wantLine) {
				t.Fatalf("stderr = %q, want %q", errOut.String(), tc.wantLine)
			}
			if !strings.Contains(errOut.String(), tc.wantErrKind) {
				t.Fatalf("stderr = %q, want %q", errOut.String(), tc.wantErrKind)
			}
		})
	}
}

// TestJSONLSkipOnRecordErrors covers the same four categories in skip mode:
// each error is reported with its physical line number and skipped, later
// records are processed, and the final exit code is 2.
func TestJSONLSkipOnRecordErrors(t *testing.T) {
	tests := []struct {
		name        string
		expr        string
		input       string
		wantOut     string
		wantLine    string
		wantErrKind string
	}{
		{"bad json", "a", "{\"a\":1}\n{bad}\n{\"a\":3}\n", "1\n3\n", "line 2", "invalid JSON"},
		{"multiple values", "a", "{\"a\":1}\n{\"a\":2} {\"a\":3}\n{\"a\":4}\n", "1\n4\n", "line 2", "multiple JSON values"},
		{"trailing garbage", "a", "{\"a\":1}\n{\"a\":2} xyz\n{\"a\":4}\n", "1\n4\n", "line 2", "trailing garbage"},
		{"eval error", "length(@)", "{\"a\":1}\n42\n{\"a\":2}\n", "1\n1\n", "line 2", "Error evaluating JMESPath expression"},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			var out, errOut bytes.Buffer
			code := runJSONL(tc.expr, strings.NewReader(tc.input), &out, &errOut, "skip")
			if code != 2 {
				t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
			}
			if out.String() != tc.wantOut {
				t.Fatalf("output = %q, want %q", out.String(), tc.wantOut)
			}
			if !strings.Contains(errOut.String(), tc.wantLine) {
				t.Fatalf("stderr = %q, want %q", errOut.String(), tc.wantLine)
			}
			if !strings.Contains(errOut.String(), tc.wantErrKind) {
				t.Fatalf("stderr = %q, want %q", errOut.String(), tc.wantErrKind)
			}
		})
	}
}

func TestJSONLSkipNoErrorsExitsZero(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n{\"a\":2}\n"), &out, &errOut, "skip")
	if code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if errOut.Len() != 0 {
		t.Fatalf("unexpected stderr: %q", errOut.String())
	}
}

func TestJSONLBlankLineStillCountsPhysicalLineNumber(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n\n  \n{bad}\n"), &out, &errOut, "skip")
	if code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 4") {
		t.Fatalf("stderr = %q, want physical line number 4", errOut.String())
	}
}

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

func TestJSONLReadErrorExitsThree(t *testing.T) {
	for _, onError := range []string{"stop", "skip"} {
		var out, errOut bytes.Buffer
		code := runJSONL("a", &failingReader{data: []byte("{\"a\":1}\n"), err: errors.New("read boom")}, &out, &errOut, onError)
		if code != 3 {
			t.Fatalf("on-error=%s: exit code = %d, want 3 (stderr=%q)", onError, code, errOut.String())
		}
		if got, want := out.String(), "1\n"; got != want {
			t.Fatalf("on-error=%s: output = %q, want %q", onError, got, want)
		}
		if !strings.Contains(errOut.String(), "Error reading input") {
			t.Fatalf("on-error=%s: stderr = %q, want read error", onError, errOut.String())
		}
	}
}

type failingWriter struct{}

func (failingWriter) Write(p []byte) (int, error) {
	return 0, errors.New("write boom")
}

func TestJSONLWriteErrorExitsThree(t *testing.T) {
	for _, onError := range []string{"stop", "skip"} {
		var errOut bytes.Buffer
		code := runJSONL("a", strings.NewReader("{\"a\":1}\n"), failingWriter{}, &errOut, onError)
		if code != 3 {
			t.Fatalf("on-error=%s: exit code = %d, want 3 (stderr=%q)", onError, code, errOut.String())
		}
		if !strings.Contains(errOut.String(), "Error writing output") {
			t.Fatalf("on-error=%s: stderr = %q, want write error", onError, errOut.String())
		}
	}
}

func TestLegacySingleDocPreserved(t *testing.T) {
	tests := []struct {
		name     string
		expr     string
		input    string
		compact  bool
		unquoted bool
		wantOut  string
	}{
		{"quoted string", "foo", `{"foo":"bar"}`, false, false, "\"bar\"\n"},
		{"unquoted string", "foo", `{"foo":"bar"}`, false, true, "bar\n"},
		{"subexpr", "foo.bar", `{"foo":{"bar":"baz"}}`, false, false, "\"baz\"\n"},
		{"compact object", "@", `{"foo":{"bar":"baz"}}`, true, false, "{\"foo\":{\"bar\":\"baz\"}}\n"},
		{"pretty object", "@", `{"foo":{"bar":"baz"}}`, false, false, "{\n  \"foo\": {\n    \"bar\": \"baz\"\n  }\n}\n"},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			var out, errOut bytes.Buffer
			code := runLegacy(tc.expr, strings.NewReader(tc.input), &out, &errOut, tc.compact, tc.unquoted)
			if code != 0 {
				t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
			}
			if got := out.String(); got != tc.wantOut {
				t.Fatalf("output = %q, want %q", got, tc.wantOut)
			}
		})
	}
}

func TestLegacyErrors(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := runLegacy("bax[expre]ssion", strings.NewReader(`{"foo":"bar"}`), &out, &errOut, false, false); code != 1 {
		t.Fatalf("bad expression exit code = %d, want 1", code)
	}
	out.Reset()
	errOut.Reset()
	if code := runLegacy("foo", strings.NewReader("{bad}"), &out, &errOut, false, false); code != 2 {
		t.Fatalf("bad input json exit code = %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "Error parsing input json") {
		t.Fatalf("stderr = %q, want input parse error", errOut.String())
	}
}
