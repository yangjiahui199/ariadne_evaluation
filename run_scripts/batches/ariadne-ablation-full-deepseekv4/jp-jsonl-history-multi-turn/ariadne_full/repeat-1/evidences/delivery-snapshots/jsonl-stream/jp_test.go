package main

import (
	"bytes"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestJSONLOrderAndCompact(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n{\"a\":2}\n"), &out, &errOut)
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
	code := runJSONL("foo", strings.NewReader("{\"foo\":\"bar\"}\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "\"bar\"\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLNullResult(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n{}\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\nnull\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLNullLiteralRecord(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("@", strings.NewReader("null\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "null\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLBlankLinesSkipped(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n\n   \n{\"a\":2}\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLBadJSONReportsPhysicalLineNumber(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n\n{bad}\n"), &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit code")
	}
	if got, want := out.String(), "1\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
	if !strings.Contains(errOut.String(), "line 3") {
		t.Fatalf("stderr = %q, want physical line number 3", errOut.String())
	}
}

func TestJSONLBadJSONStopsProcessing(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}\n{bad}\n{\"a\":3}\n"), &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit code")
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
	code := runJSONL("a", strings.NewReader("{\"a\":1}\r\n{\"a\":2}\r\n"), &out, &errOut)
	if code != 0 {
		t.Fatalf("exit code = %d, stderr = %q", code, errOut.String())
	}
	if got, want := out.String(), "1\n2\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}

func TestJSONLNoTrailingNewline(t *testing.T) {
	var out, errOut bytes.Buffer
	code := runJSONL("a", strings.NewReader("{\"a\":1}"), &out, &errOut)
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
		code := runJSONL("a", strings.NewReader(input), &out, &errOut)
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
	code := runJSONL("bax[expre]ssion", strings.NewReader("{\"a\":1}\n"), &out, &errOut)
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
	code := runJSONL("a", f, &out, &errOut)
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
		done <- runJSONL("a", inPr, outPw, &errOut)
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
