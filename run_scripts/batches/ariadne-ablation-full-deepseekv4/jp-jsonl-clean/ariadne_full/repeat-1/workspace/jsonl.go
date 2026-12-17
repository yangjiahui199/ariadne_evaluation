package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"os"

	"github.com/jmespath/go-jmespath"
)

// runJSONL applies the expression to a stream of newline-delimited JSON
// records. The expression is compiled once and reused for every record, and
// each successful result is written to stdout as one line of compact JSON as
// soon as its record has been read.
func runJSONL(filename, expression, onError string, maxBytes int) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error compiling JMESPath expression: %s", err)
	}

	var reader io.Reader = os.Stdin
	if filename != "" {
		f, err := os.Open(filename)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		reader = f
	}

	return runJSONLStream(reader, compiled, onError, maxBytes, os.Stdout, os.Stderr)
}

// runJSONLStream drives the streaming loop over reader, writing results to out
// and diagnostics to errOut. It is separated from runJSONL so the streaming
// behavior can be exercised in tests with in-memory readers and writers.
func runJSONLStream(reader io.Reader, compiled *jmespath.JMESPath, onError string, maxBytes int, out io.Writer, errOut io.Writer) int {
	br := bufio.NewReader(reader)
	hadBadRecord := false
	lineNo := 0
	for {
		line, overlong, ok, err := readJSONLRecord(br, maxBytes)
		if err != nil {
			fmt.Fprintf(errOut, "Error reading input stream: %s\n", err)
			return 3
		}
		if !ok {
			break
		}
		lineNo++

		if overlong {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: record too long (exceeds %d bytes)\n", lineNo, maxBytes)
			if onError == "stop" {
				return 2
			}
			continue
		}
		if isBlankLine(line) {
			continue
		}

		var record interface{}
		if err := decodeJSONLRecord(line, &record); err != nil {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: invalid JSON: %s\n", lineNo, err)
			if onError == "stop" {
				return 2
			}
			continue
		}

		result, err := compiled.Search(record)
		if err != nil {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: evaluation error: %s\n", lineNo, err)
			if onError == "stop" {
				return 2
			}
			continue
		}

		if err := writeJSONLResult(out, result); err != nil {
			fmt.Fprintf(errOut, "Error writing result: %s\n", err)
			return 3
		}
	}
	if hadBadRecord {
		return 2
	}
	return 0
}

// readJSONLRecord reads one record from r, returning its content without the
// LF or CRLF line terminator. It never buffers more than maxBytes of content:
// once a record exceeds the limit the remainder of the line is discarded in
// bounded memory and overlong is returned. ok is false only on a clean EOF
// with no remaining record. err reports an underlying stream read failure.
func readJSONLRecord(r *bufio.Reader, maxBytes int) (line []byte, overlong bool, ok bool, err error) {
	var buf []byte
	pendingCR := false
	started := false
	for {
		b, rerr := r.ReadByte()
		if rerr != nil {
			if rerr == io.EOF {
				if !started {
					return nil, false, false, nil
				}
				// A CR at end of input with no following LF is content,
				// not part of a CRLF terminator.
				if pendingCR {
					buf, overlong = appendBounded(buf, '\r', maxBytes, overlong)
				}
				return buf, overlong, true, nil
			}
			return nil, false, false, rerr
		}
		started = true

		switch b {
		case '\n':
			// A pending CR is part of a CRLF terminator and is not counted.
			return buf, overlong, true, nil
		case '\r':
			if pendingCR {
				// The previous CR was not followed by LF, so it is content.
				buf, overlong = appendBounded(buf, '\r', maxBytes, overlong)
			}
			pendingCR = true
		default:
			if pendingCR {
				buf, overlong = appendBounded(buf, '\r', maxBytes, overlong)
				pendingCR = false
			}
			buf, overlong = appendBounded(buf, b, maxBytes, overlong)
		}
	}
}

// appendBounded appends b to buf unless the record has already exceeded
// maxBytes. Once the limit is crossed it returns a nil buffer and keeps
// overlong set so the rest of the line is discarded without unbounded growth.
func appendBounded(buf []byte, b byte, maxBytes int, overlong bool) ([]byte, bool) {
	if overlong {
		return nil, true
	}
	if len(buf) < maxBytes {
		return append(buf, b), false
	}
	return nil, true
}

// isBlankLine reports whether line contains only whitespace.
func isBlankLine(line []byte) bool {
	return len(bytes.TrimSpace(line)) == 0
}

// decodeJSONLRecord decodes exactly one JSON value from line, rejecting any
// trailing content after the value (multiple values or trailing garbage).
func decodeJSONLRecord(line []byte, v *interface{}) error {
	decoder := json.NewDecoder(bytes.NewReader(line))
	if err := decoder.Decode(v); err != nil {
		return err
	}
	var extra interface{}
	if err := decoder.Decode(&extra); err != io.EOF {
		if err == nil {
			return fmt.Errorf("multiple JSON values on one line")
		}
		return fmt.Errorf("trailing data after JSON value: %v", err)
	}
	return nil
}

// writeJSONLResult marshals result as compact JSON and writes it followed by a
// newline. A nil result is serialized as the JSON literal null.
func writeJSONLResult(w io.Writer, result interface{}) error {
	encoded, err := json.Marshal(result)
	if err != nil {
		return err
	}
	if _, err := w.Write(encoded); err != nil {
		return err
	}
	_, err = w.Write([]byte{'\n'})
	return err
}
