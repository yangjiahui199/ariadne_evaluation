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

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// newTestContext builds a cli.Context from the same flags as the real app so
// that runMain and its helpers can be exercised directly.
func newTestContext(t *testing.T, args ...string) *cli.Context {
	t.Helper()
	app := newApp()
	set := flag.NewFlagSet("jp", flag.ContinueOnError)
	for _, f := range app.Flags {
		f.Apply(set)
	}
	if err := set.Parse(args); err != nil {
		t.Fatalf("parse flags %v: %v", args, err)
	}
	return cli.NewContext(app, set, nil)
}

// runMainWithStdio runs runMain with os.Stdin/os.Stdout/os.Stderr redirected to
// pipes so that the full CLI dispatch paths can be tested in-process.
func runMainWithStdio(t *testing.T, stdin string, args ...string) (code int, stdout, stderr string) {
	t.Helper()
	oldIn, oldOut, oldErr := os.Stdin, os.Stdout, os.Stderr
	inR, inW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stdin pipe: %v", err)
	}
	outR, outW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stdout pipe: %v", err)
	}
	errR, errW, err := os.Pipe()
	if err != nil {
		t.Fatalf("stderr pipe: %v", err)
	}
	os.Stdin, os.Stdout, os.Stderr = inR, outW, errW
	defer func() {
		os.Stdin, os.Stdout, os.Stderr = oldIn, oldOut, oldErr
	}()

	go func() {
		_, _ = io.WriteString(inW, stdin)
		_ = inW.Close()
	}()

	ctx := newTestContext(t, args...)
	code = runMain(ctx)

	_ = outW.Close()
	_ = errW.Close()

	var outBuf, errBuf bytes.Buffer
	_, _ = io.Copy(&outBuf, outR)
	_, _ = io.Copy(&errBuf, errR)
	return code, outBuf.String(), errBuf.String()
}

func mustCompile(t *testing.T, expression string) *jmespath.JMESPath {
	t.Helper()
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		t.Fatalf("compile %q: %v", expression, err)
	}
	return compiled
}

type record struct {
	line      string
	overLimit bool
	eof       bool
}

func readAllRecords(t *testing.T, input string, maxBytes int) []record {
	t.Helper()
	r := bufio.NewReader(strings.NewReader(input))
	var records []record
	for {
		line, overLimit, err := readRecordLine(r, maxBytes)
		if err == io.EOF {
			break
		}
		if err != nil {
			t.Fatalf("readRecordLine: %v", err)
		}
		records = append(records, record{line: string(line), overLimit: overLimit})
	}
	return records
}

func TestReadRecordLine(t *testing.T) {
	cases := []struct {
		name     string
		input    string
		maxBytes int
		want     []record
	}{
		{name: "lf", input: "abc\n", maxBytes: 100, want: []record{{line: "abc"}}},
		{name: "crlf", input: "abc\r\n", maxBytes: 100, want: []record{{line: "abc"}}},
		{name: "final without newline", input: "abc", maxBytes: 100, want: []record{{line: "abc"}}},
		{name: "empty", input: "", maxBytes: 100, want: nil},
		{name: "blank line", input: "\n", maxBytes: 100, want: []record{{line: ""}}},
		{name: "crlf blank", input: "\r\n", maxBytes: 100, want: []record{{line: ""}}},
		{name: "multiple lines", input: "abc\nxyz\n", maxBytes: 100, want: []record{{line: "abc"}, {line: "xyz"}}},
		{name: "exactly N bytes allowed", input: "abcde\n", maxBytes: 5, want: []record{{line: "abcde"}}},
		{name: "N plus one is over limit", input: "abcdef\n", maxBytes: 5, want: []record{{line: "", overLimit: true}}},
		{name: "crlf does not count separator", input: "abcde\r\n", maxBytes: 5, want: []record{{line: "abcde"}}},
		{name: "bare cr is content", input: "a\rb\n", maxBytes: 100, want: []record{{line: "a\rb"}}},
		{name: "trailing bare cr is content", input: "ab\r", maxBytes: 100, want: []record{{line: "ab\r"}}},
		{name: "over limit discards then recovers", input: "1234567\nab\n", maxBytes: 5, want: []record{{line: "", overLimit: true}, {line: "ab"}}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := readAllRecords(t, tc.input, tc.maxBytes)
			if len(got) != len(tc.want) {
				t.Fatalf("got %d records (%v), want %d (%v)", len(got), got, len(tc.want), tc.want)
			}
			for i := range got {
				if got[i] != tc.want[i] {
					t.Fatalf("record %d = %+v, want %+v", i, got[i], tc.want[i])
				}
			}
		})
	}
}

func TestDecodeExactlyOneJSON(t *testing.T) {
	cases := []struct {
		name    string
		line    string
		wantErr bool
	}{
		{name: "object", line: `{"a":1}`},
		{name: "array", line: `[1,2,3]`},
		{name: "string", line: `"hi"`},
		{name: "number", line: `123`},
		{name: "bool", line: `true`},
		{name: "null", line: `null`},
		{name: "leading and trailing whitespace", line: `  {"a":1}  `},
		{name: "multiple values", line: `{"a":1} {"b":2}`, wantErr: true},
		{name: "trailing garbage", line: `{"a":1} xyz`, wantErr: true},
		{name: "number then garbage", line: `123abc`, wantErr: true},
		{name: "empty", line: ``, wantErr: true},
		{name: "invalid json", line: `not json`, wantErr: true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			_, err := decodeExactlyOneJSON([]byte(tc.line))
			if (err != nil) != tc.wantErr {
				t.Fatalf("decodeExactlyOneJSON(%q) err = %v, wantErr %v", tc.line, err, tc.wantErr)
			}
		})
	}
}

func TestStreamJSONL(t *testing.T) {
	cases := []struct {
		name       string
		input      string
		expression string
		maxBytes   int
		onError    string
		wantCode   int
		wantStdout string
		wantStderr []string
	}{
		{
			name:       "empty input succeeds",
			input:      "",
			expression: "foo",
			maxBytes:   1024,
			onError:    "stop",
			wantCode:   0,
			wantStdout: "",
		},
		{
			name:       "basic order preserved",
			input:      "{\"foo\":\"a\"}\n{\"foo\":\"b\"}\n",
			expression: "foo",
			maxBytes:   1024,
			onError:    "stop",
			wantCode:   0,
			wantStdout: "\"a\"\n\"b\"\n",
		},
		{
			name:       "null result emitted",
			input:      "{\"a\":1}\n",
			expression: "missing",
			maxBytes:   1024,
			onError:    "stop",
			wantCode:   0,
			wantStdout: "null\n",
		},
		{
			name:       "crlf and final line without newline",
			input:      "{\"foo\":\"a\"}\r\n{\"foo\":\"b\"}",
			expression: "foo",
			maxBytes:   1024,
			onError:    "stop",
			wantCode:   0,
			wantStdout: "\"a\"\n\"b\"\n",
		},
		{
			name:       "blank lines skipped",
			input:      "{\"foo\":\"a\"}\n\n   \n{\"foo\":\"b\"}\n",
			expression: "foo",
			maxBytes:   1024,
			onError:    "stop",
			wantCode:   0,
			wantStdout: "\"a\"\n\"b\"\n",
		},
		{
			name:       "stop on invalid json keeps prior output",
			input:      "{\"foo\":\"a\"}\nnot json\n{\"foo\":\"c\"}\n",
			expression: "foo",
			maxBytes:   1024,
			onError:    "stop",
			wantCode:   2,
			wantStdout: "\"a\"\n",
			wantStderr: []string{"line 2: invalid-json"},
		},
		{
			name:       "skip on invalid json continues",
			input:      "{\"foo\":\"a\"}\nnot json\n{\"foo\":\"c\"}\n",
			expression: "foo",
			maxBytes:   1024,
			onError:    "skip",
			wantCode:   2,
			wantStdout: "\"a\"\n\"c\"\n",
			wantStderr: []string{"line 2: invalid-json"},
		},
		{
			name:       "multi value bad line empty stdout",
			input:      "{\"foo\":\"a\"} {\"foo\":\"b\"}\n",
			expression: "foo",
			maxBytes:   1024,
			onError:    "stop",
			wantCode:   2,
			wantStdout: "",
			wantStderr: []string{"line 1: invalid-json"},
		},
		{
			name:       "stop on over length",
			input:      "{\"foo\":\"a\"}\n123456789012\n{\"foo\":\"c\"}\n",
			expression: "foo",
			maxBytes:   11,
			onError:    "stop",
			wantCode:   2,
			wantStdout: "\"a\"\n",
			wantStderr: []string{"line 2: over-length"},
		},
		{
			name:       "skip over length recovers",
			input:      "{\"foo\":\"a\"}\n123456789012\n{\"foo\":\"c\"}\n",
			expression: "foo",
			maxBytes:   11,
			onError:    "skip",
			wantCode:   2,
			wantStdout: "\"a\"\n\"c\"\n",
			wantStderr: []string{"line 2: over-length"},
		},
		{
			name:       "evaluation error counts as bad line",
			input:      "{\"foo\":5}\n{\"foo\":\"abc\"}\n",
			expression: "length(foo)",
			maxBytes:   1024,
			onError:    "skip",
			wantCode:   2,
			wantStdout: "3\n",
			wantStderr: []string{"line 1: evaluation-error"},
		},
		{
			name:       "exactly N bytes is allowed",
			input:      "{\"foo\":\"a\"}\n",
			expression: "foo",
			maxBytes:   11,
			onError:    "stop",
			wantCode:   0,
			wantStdout: "\"a\"\n",
		},
		{
			name:       "N plus one bytes errors",
			input:      "{\"foo\":\"a\"}\n",
			expression: "foo",
			maxBytes:   10,
			onError:    "skip",
			wantCode:   2,
			wantStdout: "",
			wantStderr: []string{"line 1: over-length"},
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			compiled := mustCompile(t, tc.expression)
			var outBuf, errBuf bytes.Buffer
			code := streamJSONL(compiled, strings.NewReader(tc.input), &outBuf, &errBuf, tc.maxBytes, tc.onError)
			if code != tc.wantCode {
				t.Fatalf("code = %d, want %d (stderr: %q)", code, tc.wantCode, errBuf.String())
			}
			if outBuf.String() != tc.wantStdout {
				t.Fatalf("stdout = %q, want %q", outBuf.String(), tc.wantStdout)
			}
			for _, want := range tc.wantStderr {
				if !strings.Contains(errBuf.String(), want) {
					t.Fatalf("stderr = %q, want substring %q", errBuf.String(), want)
				}
			}
		})
	}
}

type errReader struct{}

func (errReader) Read(p []byte) (int, error) { return 0, errors.New("read boom") }

type errWriter struct{}

func (errWriter) Write(p []byte) (int, error) { return 0, errors.New("write boom") }

func TestStreamJSONLReadFailure(t *testing.T) {
	compiled := mustCompile(t, "foo")
	code := streamJSONL(compiled, errReader{}, io.Discard, io.Discard, 1024, "skip")
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

func TestStreamJSONLWriteFailure(t *testing.T) {
	compiled := mustCompile(t, "foo")
	code := streamJSONL(compiled, strings.NewReader("{\"foo\":\"a\"}\n"), errWriter{}, io.Discard, 1024, "stop")
	if code != 3 {
		t.Fatalf("code = %d, want 3", code)
	}
}

func TestStreamJSONLEmitsBeforeEOF(t *testing.T) {
	compiled := mustCompile(t, "foo")
	inR, inW := io.Pipe()
	outR, outW := io.Pipe()
	done := make(chan int, 1)
	go func() {
		done <- streamJSONL(compiled, inR, outW, io.Discard, 1024, "stop")
		_ = outW.Close()
	}()

	// Write the first complete record but keep the input pipe open. The result
	// must be produced before any EOF is signaled on the input.
	if _, err := inW.Write([]byte("{\"foo\":\"bar\"}\n")); err != nil {
		t.Fatalf("write first record: %v", err)
	}
	buf := make([]byte, 64)
	n, err := outR.Read(buf)
	if err != nil {
		t.Fatalf("read first result before EOF: %v", err)
	}
	if got := string(buf[:n]); got != "\"bar\"\n" {
		t.Fatalf("first result = %q, want %q", got, "\"bar\"\n")
	}

	// Now close the input to finish the stream.
	_ = inW.Close()
	if code := <-done; code != 0 {
		t.Fatalf("final code = %d, want 0", code)
	}
}

func TestSearchSingleLegacy(t *testing.T) {
	cases := []struct {
		name       string
		input      string
		expression string
		compact    bool
		unquoted   bool
		wantCode   int
		wantOut    string
	}{
		{name: "basic", input: `{"foo":"bar"}`, expression: "foo", wantCode: 0, wantOut: "\"bar\"\n"},
		{name: "compact", input: `{"foo":{"bar":["a","b"]}}`, expression: "foo", compact: true, wantCode: 0, wantOut: "{\"bar\":[\"a\",\"b\"]}\n"},
		{name: "indented", input: `{"foo":{"bar":["a","b"]}}`, expression: "foo", wantCode: 0, wantOut: "{\n  \"bar\": [\n    \"a\",\n    \"b\"\n  ]\n}\n"},
		{name: "unquoted", input: `{"foo":"bar"}`, expression: "foo", unquoted: true, wantCode: 0, wantOut: "bar\n"},
		{name: "unquoted non string ignored", input: `{"foo":[1]}`, expression: "foo", unquoted: true, wantCode: 0, wantOut: "[\n  1\n]\n"},
		{name: "parse error", input: `not json`, expression: "foo", wantCode: 2, wantOut: ""},
		{name: "bad expression", input: `{"foo":"bar"}`, expression: "bax[expre]ssion", wantCode: 1, wantOut: ""},
		{name: "null result", input: `{}`, expression: "foo", wantCode: 0, wantOut: "null\n"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var out bytes.Buffer
			code := searchSingle(tc.expression, strings.NewReader(tc.input), &out, tc.compact, tc.unquoted)
			if code != tc.wantCode {
				t.Fatalf("code = %d, want %d (out: %q)", code, tc.wantCode, out.String())
			}
			if out.String() != tc.wantOut {
				t.Fatalf("out = %q, want %q", out.String(), tc.wantOut)
			}
		})
	}
}

func TestValidateJSONLOptions(t *testing.T) {
	cases := []struct {
		name     string
		args     []string
		wantCode int
		wantMax  int
		wantErr  string
	}{
		{name: "legacy no jsonl flags", args: []string{"foo"}, wantCode: 0},
		{name: "on-error without jsonl", args: []string{"--on-error", "skip", "foo"}, wantCode: 1, wantErr: "--on-error requires --jsonl"},
		{name: "max-record-bytes without jsonl", args: []string{"--max-record-bytes", "100", "foo"}, wantCode: 1, wantErr: "--max-record-bytes requires --jsonl"},
		{name: "jsonl with ast", args: []string{"--jsonl", "--ast", "foo"}, wantCode: 1, wantErr: "--jsonl cannot be combined with --ast"},
		{name: "jsonl with unquoted", args: []string{"--jsonl", "--unquoted", "foo"}, wantCode: 1, wantErr: "--jsonl cannot be combined with -u/--unquoted"},
		{name: "jsonl invalid on-error", args: []string{"--jsonl", "--on-error", "bogus", "foo"}, wantCode: 1, wantErr: "--on-error must be either"},
		{name: "jsonl max too small", args: []string{"--jsonl", "--max-record-bytes", "0", "foo"}, wantCode: 1, wantErr: "--max-record-bytes must be between"},
		{name: "jsonl max too large", args: []string{"--jsonl", "--max-record-bytes", "67108865", "foo"}, wantCode: 1, wantErr: "--max-record-bytes must be between"},
		{name: "jsonl defaults", args: []string{"--jsonl", "foo"}, wantCode: 0, wantMax: defaultMaxRecordBytes},
		{name: "jsonl explicit max", args: []string{"--jsonl", "--max-record-bytes", "42", "foo"}, wantCode: 0, wantMax: 42},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			ctx := newTestContext(t, tc.args...)
			maxBytes, _, code := validateJSONLOptions(ctx)
			if code != tc.wantCode {
				t.Fatalf("code = %d, want %d", code, tc.wantCode)
			}
			if tc.wantMax != 0 && maxBytes != tc.wantMax {
				t.Fatalf("maxBytes = %d, want %d", maxBytes, tc.wantMax)
			}
		})
	}
}

func TestReadExpression(t *testing.T) {
	t.Run("missing argument", func(t *testing.T) {
		ctx := newTestContext(t)
		_, code := readExpression(ctx)
		if code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
	t.Run("positional", func(t *testing.T) {
		ctx := newTestContext(t, "foo.bar")
		expr, code := readExpression(ctx)
		if code != 0 || expr != "foo.bar" {
			t.Fatalf("expr=%q code=%d, want foo.bar/0", expr, code)
		}
	})
	t.Run("from file", func(t *testing.T) {
		f, err := os.CreateTemp(t.TempDir(), "expr-*.txt")
		if err != nil {
			t.Fatal(err)
		}
		if _, err := f.WriteString("foo.bar"); err != nil {
			t.Fatal(err)
		}
		_ = f.Close()
		ctx := newTestContext(t, "--expr-file", f.Name())
		expr, code := readExpression(ctx)
		if code != 0 || expr != "foo.bar" {
			t.Fatalf("expr=%q code=%d, want foo.bar/0", expr, code)
		}
	})
	t.Run("missing file", func(t *testing.T) {
		ctx := newTestContext(t, "--expr-file", "/nonexistent/expr.txt")
		_, code := readExpression(ctx)
		if code != 1 {
			t.Fatalf("code = %d, want 1", code)
		}
	})
}

func TestRunMainDispatch(t *testing.T) {
	t.Run("legacy", func(t *testing.T) {
		code, stdout, _ := runMainWithStdio(t, `{"foo":"bar"}`, "foo")
		if code != 0 || stdout != "\"bar\"\n" {
			t.Fatalf("code=%d stdout=%q", code, stdout)
		}
	})
	t.Run("legacy unquoted", func(t *testing.T) {
		code, stdout, _ := runMainWithStdio(t, `{"foo":"bar"}`, "--unquoted", "foo")
		if code != 0 || stdout != "bar\n" {
			t.Fatalf("code=%d stdout=%q", code, stdout)
		}
	})
	t.Run("ast", func(t *testing.T) {
		code, stdout, _ := runMainWithStdio(t, "", "--ast", "foo")
		if code != 0 || !strings.Contains(stdout, "ASTField") {
			t.Fatalf("code=%d stdout=%q", code, stdout)
		}
	})
	t.Run("jsonl streaming", func(t *testing.T) {
		code, stdout, _ := runMainWithStdio(t, "{\"foo\":\"a\"}\n{\"foo\":\"b\"}\n", "--jsonl", "foo")
		if code != 0 || stdout != "\"a\"\n\"b\"\n" {
			t.Fatalf("code=%d stdout=%q", code, stdout)
		}
	})
	t.Run("jsonl compile error", func(t *testing.T) {
		code, _, stderr := runMainWithStdio(t, "", "--jsonl", "foo[")
		if code != 1 || !strings.Contains(stderr, "SyntaxError") {
			t.Fatalf("code=%d stderr=%q", code, stderr)
		}
	})
	t.Run("jsonl missing input file", func(t *testing.T) {
		code, _, stderr := runMainWithStdio(t, "", "--jsonl", "--filename", "/nonexistent/input.json", "foo")
		if code != 1 || !strings.Contains(stderr, "Error opening input file") {
			t.Fatalf("code=%d stderr=%q", code, stderr)
		}
	})
}
