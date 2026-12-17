package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const (
	defaultMaxRecordBytes = 10485776
	minMaxRecordBytes     = 1
	maxMaxRecordBytes     = 67108864
)

// jsonlOptions holds the validated settings for --jsonl mode.
type jsonlOptions struct {
	onError        string
	maxRecordBytes int
}

func runJsonl(c *cli.Context, expression string) int {
	if c.Bool("unquoted") {
		return errMsg("--jsonl cannot be combined with --unquoted.")
	}

	opts, err := parseJsonlOptions(c)
	if err != nil {
		return errMsg("%s", err)
	}

	var in io.Reader
	if c.String("filename") != "" {
		f, openErr := os.Open(c.String("filename"))
		if openErr != nil {
			return errMsg("Error opening input file: %s", openErr)
		}
		defer f.Close()
		in = f
	} else {
		in = stdin
	}

	return runJsonlStream(expression, in, stdout, stderr, opts)
}

func parseJsonlOptions(c *cli.Context) (jsonlOptions, error) {
	opts := jsonlOptions{
		onError:        c.String("on-error"),
		maxRecordBytes: c.Int("max-record-bytes"),
	}
	if opts.onError != "stop" && opts.onError != "skip" {
		return opts, fmt.Errorf("invalid value for --on-error: %q (must be \"stop\" or \"skip\")", opts.onError)
	}
	if opts.maxRecordBytes < minMaxRecordBytes || opts.maxRecordBytes > maxMaxRecordBytes {
		return opts, fmt.Errorf("invalid value for --max-record-bytes: %d (must be between %d and %d)",
			opts.maxRecordBytes, minMaxRecordBytes, maxMaxRecordBytes)
	}
	return opts, nil
}

func runJsonlStream(expression string, in io.Reader, out, errOut io.Writer, opts jsonlOptions) int {
	jp, err := jmespath.Compile(expression)
	if err != nil {
		return writeCompileError(errOut, err)
	}

	reader := &recordReader{r: bufio.NewReader(in), maxBytes: opts.maxRecordBytes}
	hadBadLine := false
	for {
		line, overlong, lineNum, readErr := reader.next()
		if readErr == io.EOF {
			break
		}
		if readErr != nil {
			fmt.Fprintf(errOut, "Error reading input: %s\n", readErr)
			return 3
		}

		if overlong {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: record-too-long: record exceeds %d bytes\n", lineNum, opts.maxRecordBytes)
			if opts.onError == "stop" {
				break
			}
			continue
		}

		if isBlankLine(line) {
			continue
		}

		value, err := decodeJSONLValue(line)
		if err != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: invalid-json: %s\n", lineNum, err)
			if opts.onError == "stop" {
				break
			}
			continue
		}

		result, err := jp.Search(value)
		if err != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: eval-error: %s\n", lineNum, err)
			if opts.onError == "stop" {
				break
			}
			continue
		}

		encoded, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		encoded = append(encoded, '\n')
		if _, err := out.Write(encoded); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
	}

	if hadBadLine {
		return 2
	}
	return 0
}

func writeCompileError(w io.Writer, err error) int {
	if syntaxError, ok := err.(jmespath.SyntaxError); ok {
		fmt.Fprintf(w, "%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
		return 1
	}
	fmt.Fprintf(w, "Error compiling JMESPath expression: %s\n", err)
	return 1
}

// decodeJSONLValue decodes exactly one JSON value from a non-blank line. Any
// remaining non-whitespace content (a second value or trailing garbage) makes
// the line invalid.
func decodeJSONLValue(line []byte) (interface{}, error) {
	dec := json.NewDecoder(bytes.NewReader(line))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		return nil, err
	}
	var extra interface{}
	if err := dec.Decode(&extra); err != io.EOF {
		if err == nil {
			return nil, fmt.Errorf("multiple JSON values on one line")
		}
		return nil, fmt.Errorf("trailing content after JSON value: %s", err)
	}
	return value, nil
}

// isBlankLine reports whether a line consists entirely of whitespace.
func isBlankLine(line []byte) bool {
	for _, b := range line {
		switch b {
		case ' ', '\t', '\r', '\n', '\v', '\f':
		default:
			return false
		}
	}
	return true
}

// recordReader reads input one record (line) at a time without buffering the
// whole stream. It handles LF, CRLF and a final line without a trailing
// newline, tracks 1-based physical line numbers, and enforces a per-record
// byte limit while discarding overlong records in bounded memory.
type recordReader struct {
	r        *bufio.Reader
	maxBytes int
	lineNum  int
}

// next returns the next record's content (excluding LF or CRLF terminators),
// whether it exceeded maxBytes, its 1-based physical line number, and any
// read error. A return of io.EOF means no more records are available.
func (rr *recordReader) next() (line []byte, overlong bool, lineNum int, err error) {
	rr.lineNum++
	lineNum = rr.lineNum
	content := make([]byte, 0, 256)
	contentLen := 0
	for {
		b, readErr := rr.r.ReadByte()
		if readErr != nil {
			if readErr == io.EOF {
				if contentLen == 0 {
					return nil, false, 0, io.EOF
				}
				return content, overlong, lineNum, nil
			}
			return content, overlong, lineNum, readErr
		}

		if b == '\n' {
			return content, overlong, lineNum, nil
		}

		// A CR is only a terminator when followed by LF (CRLF); a lone CR is
		// content. Peeking avoids counting the CR of a CRLF as a record byte.
		if b == '\r' {
			if next, peekErr := rr.r.Peek(1); peekErr == nil && next[0] == '\n' {
				continue
			}
		}

		if overlong {
			continue
		}
		if contentLen >= rr.maxBytes {
			overlong = true
			continue
		}
		content = append(content, b)
		contentLen++
	}
}
