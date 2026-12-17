package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/urfave/cli"
	"github.com/jmespath/go-jmespath"
)

const (
	defaultMaxRecordBytes = 10485776
	maxMaxRecordBytes     = 67108864
	jsonlReadBufferSize   = 64 * 1024
)

// runJSONL is the CLI entry point for the --jsonl streaming JSON Lines mode.
// It reads the JMESPath expression once, compiles it once, opens the input
// (stdin or -f/--filename), then streams records through runJSONLStream.
func runJSONL(c *cli.Context) int {
	expression, code := jsonlExpression(c)
	if code != 0 {
		return code
	}
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
		}
		return errMsg("Error compiling JMESPath expression: %s", err)
	}
	var in io.Reader
	if filename := c.String("filename"); filename != "" {
		f, err := os.Open(filename)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}
	return runJSONLStream(compiled, in, os.Stdout, os.Stderr, c.Int("max-record-bytes"), c.String("on-error"))
}

// jsonlExpression returns the JMESPath expression from -e/--expr-file or the
// first positional argument. The returned code is a non-zero exit code after
// a diagnostic has already been written.
func jsonlExpression(c *cli.Context) (string, int) {
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return "", errMsg("Error opening expression file: %s", err)
		}
		return string(byteExpr), 0
	}
	if len(c.Args()) == 0 {
		return "", errMsg("Must provide at least one argument.")
	}
	return c.Args()[0], 0
}

// runJSONLStream processes JSON Lines records from in using a pre-compiled
// JMESPath expression. Each non-blank record is parsed as exactly one JSON
// value, evaluated, and written as one compact JSON value (including null) to
// out, in input order, without waiting for EOF or reading the whole input.
// Diagnostics are written to errOut. It returns the process exit code.
func runJSONLStream(compiled *jmespath.JMESPath, in io.Reader, out io.Writer, errOut io.Writer, maxRecordBytes int, onError string) int {
	br := bufio.NewReaderSize(in, jsonlReadBufferSize)
	hadError := false
	lineNo := 0
	for {
		data, tooLong, done, err := readJSONLLine(br, maxRecordBytes)
		if err != nil {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 1
		}
		if done {
			break
		}
		lineNo++

		if tooLong {
			jsonlDiagnostic(errOut, "record-too-long", lineNo,
				fmt.Sprintf("record length exceeds --max-record-bytes (%d)", maxRecordBytes))
			hadError = true
			if onError == "stop" {
				return 2
			}
			continue
		}
		if isBlankJSONL(data) {
			continue
		}

		var record interface{}
		if err := decodeJSONLRecord(data, &record); err != nil {
			jsonlDiagnostic(errOut, "invalid-json", lineNo, err.Error())
			hadError = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		result, err := compiled.Search(record)
		if err != nil {
			jsonlDiagnostic(errOut, "evaluation-error", lineNo, err.Error())
			hadError = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		encoded, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		if _, err := out.Write(encoded); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 1
		}
		if _, err := out.Write([]byte{'\n'}); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 1
		}
	}
	if hadError {
		return 2
	}
	return 0
}

// readJSONLLine reads a single physical line from br and returns its content
// with the line terminator removed (LF or CRLF; a final line without a
// terminator is returned as-is). done reports that the input is exhausted.
// tooLong reports that the record exceeded maxRecordBytes; in that case the
// remainder of the line is discarded with bounded memory rather than being
// read into an unbounded buffer.
func readJSONLLine(br *bufio.Reader, maxRecordBytes int) (content []byte, tooLong, done bool, err error) {
	var line []byte
	for {
		frag, rerr := br.ReadSlice('\n')
		if rerr == bufio.ErrBufferFull {
			// The buffer filled before a newline was found, so every byte of
			// frag is record content. Stop accumulating once the record is
			// known to be over the limit and discard the rest in chunks.
			if !tooLong {
				line = append(line, frag...)
				if len(line) > maxRecordBytes {
					tooLong = true
					line = nil
				}
			}
			continue
		}
		if rerr != nil && rerr != io.EOF {
			return nil, false, false, rerr
		}
		if rerr == io.EOF && len(frag) == 0 {
			return nil, false, true, nil
		}
		if !tooLong {
			line = append(line, frag...)
			if rerr == nil {
				line = line[:len(line)-1]
				if len(line) > 0 && line[len(line)-1] == '\r' {
					line = line[:len(line)-1]
				}
			}
			// A line shorter than the read buffer never hits ErrBufferFull,
			// so enforce the length limit here as well. This is bounded: line
			// is at most maxRecordBytes plus one read buffer.
			if len(line) > maxRecordBytes {
				return nil, true, false, nil
			}
		}
		return line, tooLong, false, nil
	}
}

// isBlankJSONL reports whether data consists solely of JSON whitespace.
func isBlankJSONL(data []byte) bool {
	for _, b := range data {
		switch b {
		case ' ', '\t', '\n', '\r':
		default:
			return false
		}
	}
	return true
}

// decodeJSONLRecord decodes exactly one JSON value into v and rejects any
// trailing non-whitespace content (a second value or junk).
func decodeJSONLRecord(data []byte, v interface{}) error {
	dec := json.NewDecoder(bytes.NewReader(data))
	if err := dec.Decode(v); err != nil {
		return err
	}
	var extra json.RawMessage
	if err := dec.Decode(&extra); err != io.EOF {
		return errors.New("multiple JSON values in one line")
	}
	return nil
}

// jsonlDiagnostic writes a JSON Lines diagnostic with a 1-based physical line
// number and an error category.
func jsonlDiagnostic(w io.Writer, category string, lineNo int, detail string) {
	if detail == "" {
		fmt.Fprintf(w, "jsonl: line %d: %s\n", lineNo, category)
		return
	}
	fmt.Fprintf(w, "jsonl: line %d: %s: %s\n", lineNo, category, detail)
}
