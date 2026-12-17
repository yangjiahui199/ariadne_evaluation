package main

import (
	"bufio"
	"bytes"
	"context"
	"errors"
	"io"
	"os"
	"os/exec"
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

func TestMaxRecordBytesFlagDefaultsTo1MiB(t *testing.T) {
	app := newApp()
	app.Action = func(c *cli.Context) error {
		if got := c.String("max-record-bytes"); got != "1048576" {
			t.Errorf("default --max-record-bytes = %q, want %q", got, "1048576")
		}
		return nil
	}
	if err := app.Run([]string{"jp", "@"}); err != nil {
		t.Fatalf("app.Run: %v", err)
	}
}

func TestValidateMaxRecordBytes(t *testing.T) {
	tests := []struct {
		value     string
		wantLimit int
		wantCode  int
	}{
		{"1", 1, 0},
		{"1048576", 1048576, 0},
		{"67108864", 67108864, 0},
		{"0", 0, 1},
		{"-1", 0, 1},
		{"67108865", 0, 1},
		{"abc", 0, 1},
		{"", 0, 1},
		{"1.5", 0, 1},
	}
	for _, tc := range tests {
		var errOut bytes.Buffer
		limit, code := validateMaxRecordBytes(tc.value, &errOut)
		if code != tc.wantCode {
			t.Errorf("validateMaxRecordBytes(%q) = code %d, want %d (stderr=%q)", tc.value, code, tc.wantCode, errOut.String())
		}
		if tc.wantCode == 0 && limit != tc.wantLimit {
			t.Errorf("validateMaxRecordBytes(%q) = limit %d, want %d", tc.value, limit, tc.wantLimit)
		}
		if tc.wantCode == 1 && !strings.Contains(errOut.String(), "Invalid --max-record-bytes value") {
			t.Errorf("validateMaxRecordBytes(%q) stderr = %q, want invalid-value message", tc.value, errOut.String())
		}
		if tc.wantCode == 0 && errOut.Len() != 0 {
			t.Errorf("validateMaxRecordBytes(%q) wrote unexpected stderr: %q", tc.value, errOut.String())
		}
	}
}

// TestRunMainUsageErrors covers the two usage-error classes: JSONL-only options
// passed explicitly in legacy mode, and invalid --on-error/--max-record-bytes
// values in JSONL mode. Each must exit 1 without reading stdin.
func TestRunMainUsageErrors(t *testing.T) {
	tests := []struct {
		name string
		args []string
	}{
		{"legacy on-error", []string{"jp", "--on-error=skip", "@"}},
		{"legacy max-record-bytes", []string{"jp", "--max-record-bytes=10", "@"}},
		{"jsonl max-record-bytes non-numeric", []string{"jp", "--jsonl", "--max-record-bytes=abc", "@"}},
		{"jsonl max-record-bytes below range", []string{"jp", "--jsonl", "--max-record-bytes=0", "@"}},
		{"jsonl max-record-bytes above range", []string{"jp", "--jsonl", "--max-record-bytes=67108865", "@"}},
		{"jsonl on-error invalid", []string{"jp", "--jsonl", "--on-error=foo", "@"}},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			app := newApp()
			var code int
			app.Action = func(c *cli.Context) error {
				code = runMain(c)
				return nil
			}
			if err := app.Run(tc.args); err != nil {
				t.Fatalf("app.Run: %v", err)
			}
			if code != 1 {
				t.Fatalf("exit code = %d, want 1", code)
			}
		})
	}
}

func TestJSONLMaxRecordBytesBoundary(t *testing.T) {
	record := `{"a":1}` // 7 bytes
	n := len(record)
	tests := []struct {
		name           string
		maxRecordBytes int
		wantCode       int
		wantOut        string
		wantErr        bool
	}{
		{"length N allowed", n, 0, "1\n", false},
		{"length N+1 is a record error", n - 1, 2, "", true},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			var out, errOut bytes.Buffer
			code := runJSONLWithLimit("a", strings.NewReader(record+"\n"), &out, &errOut, "stop", tc.maxRecordBytes)
			if code != tc.wantCode {
				t.Fatalf("exit code = %d, want %d (stderr=%q)", code, tc.wantCode, errOut.String())
			}
			if out.String() != tc.wantOut {
				t.Fatalf("output = %q, want %q", out.String(), tc.wantOut)
			}
			if tc.wantErr && !strings.Contains(errOut.String(), "line 1") {
				t.Fatalf("stderr = %q, want line 1", errOut.String())
			}
			if !tc.wantErr && errOut.Len() != 0 {
				t.Fatalf("unexpected stderr: %q", errOut.String())
			}
		})
	}
}

func TestJSONLMaxRecordBytesNoTrailingNewline(t *testing.T) {
	record := `{"a":1}`
	n := len(record)
	var out, errOut bytes.Buffer
	if code := runJSONLWithLimit("a", strings.NewReader(record), &out, &errOut, "stop", n); code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("output = %q, want %q", out.String(), "1\n")
	}
	out.Reset()
	errOut.Reset()
	if code := runJSONLWithLimit("a", strings.NewReader(record), &out, &errOut, "stop", n-1); code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("stderr = %q, want line 1", errOut.String())
	}
}

func TestJSONLMaxRecordBytesCRLF(t *testing.T) {
	record := `{"a":1}` // 7-byte content
	n := len(record)
	var out, errOut bytes.Buffer
	// The CRLF line ending must not count toward the limit: 7-byte content with
	// a CRLF ending is allowed at N=7 even though the raw line is 9 bytes.
	if code := runJSONLWithLimit("a", strings.NewReader(record+"\r\n"), &out, &errOut, "stop", n); code != 0 {
		t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("output = %q, want %q", out.String(), "1\n")
	}
	out.Reset()
	errOut.Reset()
	// N+1 content with a CRLF ending is still a record error.
	if code := runJSONLWithLimit("a", strings.NewReader(record+"\r\n"), &out, &errOut, "stop", n-1); code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("output = %q, want empty", out.String())
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("stderr = %q, want line 1", errOut.String())
	}
}

func TestJSONLMaxRecordBytesChecksBlankLines(t *testing.T) {
	// "null" is 4 bytes; a whitespace-only line of 5 spaces is 5 bytes. With a
	// limit of 4 the blank line must be length-checked (and rejected) before it
	// is skipped.
	blank := strings.Repeat(" ", 5)
	input := "null\n" + blank + "\nnull\n"
	for _, onError := range []string{"stop", "skip"} {
		t.Run(onError, func(t *testing.T) {
			var out, errOut bytes.Buffer
			code := runJSONLWithLimit("@", strings.NewReader(input), &out, &errOut, onError, 4)
			if code != 2 {
				t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
			}
			wantOut := "null\n"
			if onError == "skip" {
				wantOut = "null\nnull\n"
			}
			if out.String() != wantOut {
				t.Fatalf("output = %q, want %q", out.String(), wantOut)
			}
			if !strings.Contains(errOut.String(), "line 2") {
				t.Fatalf("stderr = %q, want line 2", errOut.String())
			}
			if !strings.Contains(errOut.String(), "max-record-bytes") {
				t.Fatalf("stderr = %q, want max-record-bytes error", errOut.String())
			}
		})
	}
}

func TestJSONLMaxRecordBytesStopKeepsOutput(t *testing.T) {
	limit := len(`{"a":1}`) // 7
	oversized := `{"a":"` + strings.Repeat("x", limit+10) + `"}`
	input := "{\"a\":1}\n" + oversized + "\n{\"a\":3}\n"
	var out, errOut bytes.Buffer
	code := runJSONLWithLimit("a", strings.NewReader(input), &out, &errOut, "stop", limit)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
	}
	if out.String() != "1\n" {
		t.Fatalf("output = %q, want %q (must stop at oversized record)", out.String(), "1\n")
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut.String())
	}
}

func TestJSONLMaxRecordBytesSkipDiscardsAndContinues(t *testing.T) {
	limit := len(`{"a":1}`) // 7
	oversized := `{"a":"` + strings.Repeat("x", limit+10) + `"}`
	input := "{\"a\":1}\n" + oversized + "\n{\"a\":3}\n"
	var out, errOut bytes.Buffer
	code := runJSONLWithLimit("a", strings.NewReader(input), &out, &errOut, "skip", limit)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
	}
	if out.String() != "1\n3\n" {
		t.Fatalf("output = %q, want %q (must skip oversized record and continue)", out.String(), "1\n3\n")
	}
	if !strings.Contains(errOut.String(), "line 2") {
		t.Fatalf("stderr = %q, want line 2", errOut.String())
	}
}

// TestJSONLMaxRecordBytesDiscardsLargeLineBounded exercises the discard path
// with a line far larger than the limit and confirms only the surrounding
// records are emitted (i.e. the oversized line was consumed and discarded).
func TestJSONLMaxRecordBytesDiscardsLargeLineBounded(t *testing.T) {
	oversized := `{"a":"` + strings.Repeat("x", 1<<20) + `"}`
	input := oversized + "\n{\"a\":2}\n"
	var out, errOut bytes.Buffer
	code := runJSONLWithLimit("a", strings.NewReader(input), &out, &errOut, "skip", 16)
	if code != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", code, errOut.String())
	}
	if out.String() != "2\n" {
		t.Fatalf("output = %q, want %q", out.String(), "2\n")
	}
	if !strings.Contains(errOut.String(), "line 1") {
		t.Fatalf("stderr = %q, want line 1", errOut.String())
	}
}

// buildJPBinary builds the jp executable into a fresh temporary directory and
// returns its path. Building the program under test is part of test setup (not
// a CI compile stage); each test builds its own copy and the temp dir is
// removed by t.TempDir cleanup.
func buildJPBinary(t *testing.T) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "jp")
	if out, err := exec.Command("go", "build", "-o", bin, ".").CombinedOutput(); err != nil {
		t.Fatalf("go build -o %s . failed: %v\n%s", bin, err, out)
	}
	return bin
}

// writeWithTimeout writes p to w and returns an error if the write does not
// complete within timeout. A write to a pipe blocks until the reader consumes
// the bytes, so the write runs in a goroutine guarded by the timeout to avoid
// deadlocking the test.
func writeWithTimeout(w io.Writer, p []byte, timeout time.Duration) error {
	done := make(chan error, 1)
	go func() {
		_, err := w.Write(p)
		done <- err
	}()
	select {
	case err := <-done:
		return err
	case <-time.After(timeout):
		return errors.New("timed out writing to subprocess stdin")
	}
}

// TestJPSubprocessStreamsFirstRecord launches a real jp subprocess and asserts
// that the first complete record written to stdin is flushed to stdout while
// stdin is still open (before EOF), proving streaming output end to end. Reads
// and writes are guarded by timeouts so a regression that waits for EOF fails
// the test instead of deadlocking, and the subprocess is reaped on every path.
func TestJPSubprocessStreamsFirstRecord(t *testing.T) {
	bin := buildJPBinary(t)
	cmd := exec.Command(bin, "--jsonl", "a")

	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	var errOut bytes.Buffer
	cmd.Stderr = &errOut
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}

	// Track whether Wait has been called so cleanup never double-waits; on a
	// failure path cleanup kills the process and reaps it, otherwise it only
	// releases the pipes.
	reaped := false
	t.Cleanup(func() {
		stdin.Close()
		stdout.Close()
		if !reaped {
			cmd.Process.Kill()
			cmd.Wait()
			reaped = true
		}
	})

	timeout := 10 * time.Second

	// Drain stdout line by line in a goroutine so the parent always consumes
	// output; each line is delivered on lineCh as soon as it is written.
	lineCh := make(chan string)
	drainDone := make(chan error, 1)
	go func() {
		sc := bufio.NewScanner(stdout)
		for sc.Scan() {
			lineCh <- sc.Text()
		}
		drainDone <- sc.Err()
		close(lineCh)
	}()

	// Write the first complete record while keeping stdin open (no Close yet).
	if err := writeWithTimeout(stdin, []byte("{\"a\":1}\n"), timeout); err != nil {
		t.Fatalf("writing first record: %v", err)
	}

	// The first result must be readable from stdout before stdin is closed.
	var first string
	select {
	case first = <-lineCh:
	case <-time.After(timeout):
		t.Fatalf("timed out waiting for first streamed record (stdin still open)")
	}
	if got, want := first, "1"; got != want {
		t.Fatalf("first streamed output = %q, want %q", got, want)
	}

	// Write the second record and only then close stdin.
	if err := writeWithTimeout(stdin, []byte("{\"a\":2}\n"), timeout); err != nil {
		t.Fatalf("writing second record: %v", err)
	}
	if err := stdin.Close(); err != nil {
		t.Fatalf("closing stdin: %v", err)
	}

	var second string
	select {
	case second = <-lineCh:
	case <-time.After(timeout):
		t.Fatalf("timed out waiting for second streamed record")
	}
	if got, want := second, "2"; got != want {
		t.Fatalf("second streamed output = %q, want %q", got, want)
	}

	// EOF on stdout means the subprocess has exited (it only closes stdout on
	// exit), so once the drain completes the exit code can be read safely.
	select {
	case drainErr := <-drainDone:
		if drainErr != nil {
			t.Fatalf("reading subprocess stdout: %v", drainErr)
		}
	case <-time.After(timeout):
		t.Fatalf("timed out draining subprocess stdout")
	}

	waitErr := cmd.Wait()
	reaped = true
	if waitErr != nil {
		t.Fatalf("subprocess error: %v (stderr=%q)", waitErr, errOut.String())
	}
	if errOut.Len() != 0 {
		t.Fatalf("unexpected stderr: %q", errOut.String())
	}
}

// TestJPSubprocessSkipOversizeRecovery launches a real jp subprocess in skip
// mode and verifies that an oversized line is bounded-discarded, the next
// normal record is still processed, physical line numbers keep counting past
// the discarded line, and the process exits 2.
func TestJPSubprocessSkipOversizeRecovery(t *testing.T) {
	bin := buildJPBinary(t)

	// Line 1 is far larger than the 16-byte limit, line 2 is a normal record,
	// and line 3 is bad JSON so we can verify line counting continues past the
	// discarded oversized line.
	oversized := `{"a":"` + strings.Repeat("x", 1<<20) + `"}`
	input := oversized + "\n" + `{"a":2}` + "\n" + "{bad}\n"
	inputPath := filepath.Join(t.TempDir(), "input.jsonl")
	if err := os.WriteFile(inputPath, []byte(input), 0o644); err != nil {
		t.Fatal(err)
	}

	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, bin, "--jsonl", "--on-error=skip", "--max-record-bytes=16", "--filename", inputPath, "a")
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	exitCode := 0
	if err := cmd.Run(); err != nil {
		if ctx.Err() != nil {
			t.Fatalf("subprocess timed out: %v", err)
		}
		if ee, ok := err.(*exec.ExitError); ok {
			exitCode = ee.ExitCode()
		} else {
			t.Fatalf("running jp subprocess: %v", err)
		}
	}

	if exitCode != 2 {
		t.Fatalf("exit code = %d, want 2 (stderr=%q)", exitCode, stderr.String())
	}
	if got, want := stdout.String(), "2\n"; got != want {
		t.Fatalf("stdout = %q, want %q (oversized line must be discarded, normal record processed)", got, want)
	}
	if !strings.Contains(stderr.String(), "line 1") {
		t.Fatalf("stderr = %q, want oversized-line physical line number 1", stderr.String())
	}
	if !strings.Contains(stderr.String(), "line 3") {
		t.Fatalf("stderr = %q, want bad-JSON physical line number 3 (counting continues past discarded line)", stderr.String())
	}
	if !strings.Contains(stderr.String(), "max-record-bytes") {
		t.Fatalf("stderr = %q, want max-record-bytes error", stderr.String())
	}
}

// runMainWithIO runs the CLI wiring (runMain) for the given args, feeding stdin
// and capturing stdout, stderr and the exit code. The process standard streams
// are redirected through temp files; tests in this package do not run in
// parallel, so this is safe.
func runMainWithIO(t *testing.T, args []string, stdin string) (code int, stdout, stderr string) {
	t.Helper()
	dir := t.TempDir()

	stdinPath := filepath.Join(dir, "stdin")
	if err := os.WriteFile(stdinPath, []byte(stdin), 0o644); err != nil {
		t.Fatal(err)
	}
	in, err := os.Open(stdinPath)
	if err != nil {
		t.Fatal(err)
	}
	stdoutPath := filepath.Join(dir, "stdout")
	stderrPath := filepath.Join(dir, "stderr")
	out, err := os.Create(stdoutPath)
	if err != nil {
		t.Fatal(err)
	}
	errFile, err := os.Create(stderrPath)
	if err != nil {
		t.Fatal(err)
	}

	oldStdin, oldStdout, oldStderr := os.Stdin, os.Stdout, os.Stderr
	os.Stdin, os.Stdout, os.Stderr = in, out, errFile
	defer func() {
		os.Stdin, os.Stdout, os.Stderr = oldStdin, oldStdout, oldStderr
		_ = in.Close()
		_ = out.Close()
		_ = errFile.Close()
	}()

	app := newApp()
	app.Action = func(c *cli.Context) error {
		code = runMain(c)
		return nil
	}
	if err := app.Run(args); err != nil {
		t.Fatalf("app.Run: %v", err)
	}

	if err := out.Close(); err != nil {
		t.Fatal(err)
	}
	if err := errFile.Close(); err != nil {
		t.Fatal(err)
	}
	stdoutBytes, err := os.ReadFile(stdoutPath)
	if err != nil {
		t.Fatal(err)
	}
	stderrBytes, err := os.ReadFile(stderrPath)
	if err != nil {
		t.Fatal(err)
	}
	return code, string(stdoutBytes), string(stderrBytes)
}

// TestRunMainJSONLExpressionEntries verifies that the positional expression and
// -e/--expr-file entries are each usable in JSONL mode and produce identical
// output (semantic consistency): both resolve to the same expression and enter
// the same compile-once, per-record path.
func TestRunMainJSONLExpressionEntries(t *testing.T) {
	dir := t.TempDir()
	inputPath := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(inputPath, []byte("{\"a\":1}\n{\"a\":2}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	exprPath := filepath.Join(dir, "expr.txt")
	if err := os.WriteFile(exprPath, []byte("a"), 0o644); err != nil {
		t.Fatal(err)
	}

	tests := []struct {
		name string
		args []string
	}{
		{"positional", []string{"jp", "--jsonl", "-f", inputPath, "a"}},
		{"expr-file short", []string{"jp", "--jsonl", "-f", inputPath, "-e", exprPath}},
		{"expr-file long", []string{"jp", "--jsonl", "-f", inputPath, "--expr-file", exprPath}},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			code, stdout, stderr := runMainWithIO(t, tc.args, "")
			if code != 0 {
				t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
			}
			if got, want := stdout, "1\n2\n"; got != want {
				t.Fatalf("stdout = %q, want %q", got, want)
			}
			if stderr != "" {
				t.Fatalf("unexpected stderr: %q", stderr)
			}
		})
	}
}

// TestRunMainJSONLExprEntryConflict verifies that providing both a positional
// expression and -e/--expr-file in JSONL mode is a usage error (exit 1)
// reported before any input is read.
func TestRunMainJSONLExprEntryConflict(t *testing.T) {
	dir := t.TempDir()
	exprPath := filepath.Join(dir, "expr.txt")
	if err := os.WriteFile(exprPath, []byte("a"), 0o644); err != nil {
		t.Fatal(err)
	}
	inputPath := filepath.Join(dir, "input.jsonl")
	if err := os.WriteFile(inputPath, []byte("{\"a\":1}\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	for _, args := range [][]string{
		{"jp", "--jsonl", "-f", inputPath, "-e", exprPath, "a"},
		{"jp", "--jsonl", "-f", inputPath, "--expr-file", exprPath, "a"},
	} {
		code, stdout, stderr := runMainWithIO(t, args, "")
		if code != 1 {
			t.Fatalf("args %v: exit code = %d, want 1 (stderr=%q)", args, code, stderr)
		}
		if stdout != "" {
			t.Fatalf("args %v: stdout = %q, want empty (must fail before reading input)", args, stdout)
		}
		if !strings.Contains(stderr, "expr-file") {
			t.Fatalf("args %v: stderr = %q, want conflict message", args, stderr)
		}
	}
}

// TestRunMainJSONLNoExpressionEntry verifies that JSONL mode without either
// expression entry is a usage error (exit 1).
func TestRunMainJSONLNoExpressionEntry(t *testing.T) {
	code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl"}, "")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty", stdout)
	}
	if !strings.Contains(stderr, "Must provide at least one argument.") {
		t.Fatalf("stderr = %q, want missing-argument message", stderr)
	}
}

// TestRunMainJSONLExprSyntaxError verifies that a JMESPath syntax/compile error
// in JSONL mode is a usage/expression error (exit 1) reported before any input
// is read.
func TestRunMainJSONLExprSyntaxError(t *testing.T) {
	inputPath := filepath.Join(t.TempDir(), "input.jsonl")
	if err := os.WriteFile(inputPath, []byte("{\"a\":1}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "-f", inputPath, "bax[expre]ssion"}, "")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty (must fail before reading input)", stdout)
	}
	if !strings.Contains(stderr, "SyntaxError") {
		t.Fatalf("stderr = %q, want a syntax error", stderr)
	}
}

// TestRunMainJSONLModeGuard verifies that --ast or an actually-enabled
// --unquoted (including via JP_UNQUOTED) combined with --jsonl is a usage error
// (exit 1) reported before any input is read.
func TestRunMainJSONLModeGuard(t *testing.T) {
	inputPath := filepath.Join(t.TempDir(), "input.jsonl")
	if err := os.WriteFile(inputPath, []byte("{\"a\":1}\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	tests := []struct {
		name string
		args []string
		want string
	}{
		{"ast", []string{"jp", "--jsonl", "--ast", "-f", inputPath, "a"}, "--ast"},
		{"unquoted", []string{"jp", "--jsonl", "--unquoted", "-f", inputPath, "a"}, "--unquoted"},
		{"unquoted short", []string{"jp", "--jsonl", "-u", "-f", inputPath, "a"}, "--unquoted"},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			code, stdout, stderr := runMainWithIO(t, tc.args, "")
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty (must fail before reading input)", stdout)
			}
			if !strings.Contains(stderr, tc.want) {
				t.Fatalf("stderr = %q, want %q", stderr, tc.want)
			}
		})
	}

	// JP_UNQUOTED=true makes --unquoted actually enabled even without the flag.
	t.Run("unquoted via env", func(t *testing.T) {
		t.Setenv("JP_UNQUOTED", "true")
		code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "-f", inputPath, "a"}, "")
		if code != 1 {
			t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
		}
		if stdout != "" {
			t.Fatalf("stdout = %q, want empty (must fail before reading input)", stdout)
		}
		if !strings.Contains(stderr, "--unquoted") {
			t.Fatalf("stderr = %q, want --unquoted", stderr)
		}
	})
}

// TestRunMainJSONLUnquotedFalseNotEnabled verifies that --unquoted=false is not
// treated as an enabled --unquoted (including when JP_UNQUOTED=true is set), so
// JSONL mode processes normally.
func TestRunMainJSONLUnquotedFalseNotEnabled(t *testing.T) {
	inputPath := filepath.Join(t.TempDir(), "input.jsonl")
	if err := os.WriteFile(inputPath, []byte("{\"a\":1}\n{\"a\":2}\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	t.Run("explicit false", func(t *testing.T) {
		code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "--unquoted=false", "-f", inputPath, "a"}, "")
		if code != 0 {
			t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
		}
		if got, want := stdout, "1\n2\n"; got != want {
			t.Fatalf("stdout = %q, want %q", got, want)
		}
		if stderr != "" {
			t.Fatalf("unexpected stderr: %q", stderr)
		}
	})

	// JP_UNQUOTED=true is overridden by an explicit --unquoted=false.
	t.Run("false overrides env", func(t *testing.T) {
		t.Setenv("JP_UNQUOTED", "true")
		code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "--unquoted=false", "-f", inputPath, "a"}, "")
		if code != 0 {
			t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
		}
		if got, want := stdout, "1\n2\n"; got != want {
			t.Fatalf("stdout = %q, want %q", got, want)
		}
		if stderr != "" {
			t.Fatalf("unexpected stderr: %q", stderr)
		}
	})
}

// TestRunMainJSONLExitCodes exercises the full CLI wiring for the success (0),
// usage/expression (1) and record (2) exit codes in JSONL mode. Stream (3)
// errors are covered by the injected-reader/writer unit tests.
func TestRunMainJSONLExitCodes(t *testing.T) {
	dir := t.TempDir()
	good := filepath.Join(dir, "good.jsonl")
	if err := os.WriteFile(good, []byte("{\"a\":1}\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	bad := filepath.Join(dir, "bad.jsonl")
	if err := os.WriteFile(bad, []byte("{\"a\":1}\n{bad}\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	if code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "-f", good, "a"}, ""); code != 0 {
		t.Fatalf("success: exit code = %d, want 0 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if code, _, _ := runMainWithIO(t, []string{"jp", "--jsonl", "--ast", "-f", good, "a"}, ""); code != 1 {
		t.Fatalf("usage: exit code = %d, want 1", code)
	}
	code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "-f", bad, "a"}, "")
	if code != 2 {
		t.Fatalf("record: exit code = %d, want 2 (stdout=%q stderr=%q)", code, stdout, stderr)
	}
	if got, want := stdout, "1\n"; got != want {
		t.Fatalf("record: stdout = %q, want %q", got, want)
	}
	if !strings.Contains(stderr, "line 2") {
		t.Fatalf("record: stderr = %q, want line 2", stderr)
	}
}

// TestQueryAliasMappingConstants locks the exact JMESPath expression behind each
// supported --query-alias name, so a drift in the mapping is caught even if the
// end-to-end output happens to stay correct for a given fixture.
func TestQueryAliasMappingConstants(t *testing.T) {
	want := map[string]string{
		"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
		"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
		"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
	}
	if len(queryAliases) != len(want) {
		t.Fatalf("queryAliases has %d entries, want %d", len(queryAliases), len(want))
	}
	for alias, expr := range want {
		if got := queryAliases[alias]; got != expr {
			t.Errorf("queryAliases[%q] = %q, want %q", alias, got, expr)
		}
	}
}

// TestRunMainQueryAliasMappings verifies each supported alias resolves to the
// expected expression in JSONL mode and produces the same result as passing that
// expression explicitly as a positional argument.
func TestRunMainQueryAliasMappings(t *testing.T) {
	input := `{"record":{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":42,"f_c8720bffcec25512f88bd5f401cb0ed0":"x","f_969998fa68ffb5e4c030958b7bf68743":true}}}` + "\n"
	tests := []struct {
		alias    string
		explicit string
		wantOut  string
	}{
		{"alias_k037", "record.payload.f_7c63307562bc291e9770d2643d3e8dbc", "42\n"},
		{"alias_k081", "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0", "\"x\"\n"},
		{"alias_k109", "record.payload.f_969998fa68ffb5e4c030958b7bf68743", "true\n"},
	}
	for _, tc := range tests {
		t.Run(tc.alias, func(t *testing.T) {
			code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "--query-alias=" + tc.alias}, input)
			if code != 0 {
				t.Fatalf("exit code = %d, want 0 (stderr=%q)", code, stderr)
			}
			if stdout != tc.wantOut {
				t.Fatalf("stdout = %q, want %q", stdout, tc.wantOut)
			}
			if stderr != "" {
				t.Fatalf("unexpected stderr: %q", stderr)
			}

			code, stdout, stderr = runMainWithIO(t, []string{"jp", "--jsonl", tc.explicit}, input)
			if code != 0 {
				t.Fatalf("explicit expression: exit code = %d, want 0 (stderr=%q)", code, stderr)
			}
			if stdout != tc.wantOut {
				t.Fatalf("explicit expression stdout = %q, want %q", stdout, tc.wantOut)
			}
			if stderr != "" {
				t.Fatalf("explicit expression unexpected stderr: %q", stderr)
			}
		})
	}
}

// TestRunMainQueryAliasUnknown verifies that an unsupported alias — including
// one that exists in the original legacy table — is a usage error (exit 1)
// reported before any input is read.
func TestRunMainQueryAliasUnknown(t *testing.T) {
	for _, alias := range []string{"alias_k001", "alias_k999", "bogus", ""} {
		t.Run(alias, func(t *testing.T) {
			code, stdout, stderr := runMainWithIO(t, []string{"jp", "--jsonl", "--query-alias=" + alias}, "")
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty (must fail before reading input)", stdout)
			}
			if !strings.Contains(stderr, "Unknown --query-alias") {
				t.Fatalf("stderr = %q, want unknown-alias message", stderr)
			}
		})
	}
}

// TestRunMainQueryAliasConflicts verifies that --query-alias is mutually
// exclusive with a positional expression and with -e/--expr-file (exit 1)
// before any input is read.
func TestRunMainQueryAliasConflicts(t *testing.T) {
	dir := t.TempDir()
	exprPath := filepath.Join(dir, "expr.txt")
	if err := os.WriteFile(exprPath, []byte("a"), 0o644); err != nil {
		t.Fatal(err)
	}

	tests := []struct {
		name string
		args []string
	}{
		{"with positional", []string{"jp", "--jsonl", "--query-alias=alias_k037", "a"}},
		{"with expr-file short", []string{"jp", "--jsonl", "--query-alias=alias_k037", "-e", exprPath}},
		{"with expr-file long", []string{"jp", "--jsonl", "--query-alias=alias_k037", "--expr-file", exprPath}},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			code, stdout, stderr := runMainWithIO(t, tc.args, "")
			if code != 1 {
				t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
			}
			if stdout != "" {
				t.Fatalf("stdout = %q, want empty (must fail before reading input)", stdout)
			}
			if !strings.Contains(stderr, "--query-alias") {
				t.Fatalf("stderr = %q, want --query-alias conflict message", stderr)
			}
		})
	}
}

// TestRunMainQueryAliasLegacyOnly verifies that --query-alias is rejected in
// legacy (non---jsonl) mode as a usage error (exit 1).
func TestRunMainQueryAliasLegacyOnly(t *testing.T) {
	code, stdout, stderr := runMainWithIO(t, []string{"jp", "--query-alias=alias_k037", "@"}, "")
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stderr=%q)", code, stderr)
	}
	if stdout != "" {
		t.Fatalf("stdout = %q, want empty (must fail before reading input)", stdout)
	}
	if !strings.Contains(stderr, "--query-alias is only valid with --jsonl") {
		t.Fatalf("stderr = %q, want legacy-mode guard message", stderr)
	}
}

// TestRunMainLegacyPreserved verifies that the pre-JSONL expression resolution
// is unchanged: -e/--expr-file still takes priority over a positional
// expression without reporting a conflict, and --ast/--unquoted still work.
func TestRunMainLegacyPreserved(t *testing.T) {
	dir := t.TempDir()
	exprA := filepath.Join(dir, "expr-a.txt")
	if err := os.WriteFile(exprA, []byte("a"), 0o644); err != nil {
		t.Fatal(err)
	}
	exprB := filepath.Join(dir, "expr-b.txt")
	if err := os.WriteFile(exprB, []byte("b"), 0o644); err != nil {
		t.Fatal(err)
	}
	inputPath := filepath.Join(dir, "input.json")
	if err := os.WriteFile(inputPath, []byte("{\"a\":1,\"b\":\"x\"}"), 0o644); err != nil {
		t.Fatal(err)
	}

	// -e wins over the positional expression "b": result is a (1), not b ("x").
	code, stdout, stderr := runMainWithIO(t, []string{"jp", "-f", inputPath, "-e", exprA, "b"}, "")
	if code != 0 {
		t.Fatalf("expr-file priority: exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "1\n"; got != want {
		t.Fatalf("expr-file priority: stdout = %q, want %q", got, want)
	}
	if stderr != "" {
		t.Fatalf("expr-file priority: unexpected stderr: %q", stderr)
	}

	// --ast still works in legacy mode.
	code, stdout, stderr = runMainWithIO(t, []string{"jp", "--ast", "-e", exprA}, "")
	if code != 0 {
		t.Fatalf("--ast: exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if stdout == "" {
		t.Fatalf("--ast produced no stdout")
	}
	if stderr != "" {
		t.Fatalf("--ast unexpected stderr: %q", stderr)
	}

	// --unquoted still works in legacy mode.
	code, stdout, stderr = runMainWithIO(t, []string{"jp", "-f", inputPath, "--unquoted", "-e", exprB}, "")
	if code != 0 {
		t.Fatalf("--unquoted: exit code = %d, want 0 (stderr=%q)", code, stderr)
	}
	if got, want := stdout, "x\n"; got != want {
		t.Fatalf("--unquoted: stdout = %q, want %q", got, want)
	}
	if stderr != "" {
		t.Fatalf("--unquoted unexpected stderr: %q", stderr)
	}
}
