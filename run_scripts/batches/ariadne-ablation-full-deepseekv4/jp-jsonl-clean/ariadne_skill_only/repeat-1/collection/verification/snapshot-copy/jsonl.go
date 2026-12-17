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
	// defaultMaxRecordBytes is the default maximum size, in raw bytes, of a
	// single JSON Lines record (excluding the LF or CRLF terminator).
	defaultMaxRecordBytes = 10485776
	// maxAllowedRecordBytes is the largest value accepted for
	// --max-record-bytes.
	maxAllowedRecordBytes = 67108864
)

// runJSONL compiles the expression exactly once and streams JSON Lines records
// from stdin or -f/--filename, emitting one compact JSON result per record.
func runJSONL(c *cli.Context, expression string, maxBytes int, onError string) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error compiling JMESPath expression: %s", err)
	}
	var in io.Reader
	var f *os.File
	if filename := c.String("filename"); filename != "" {
		f, err = os.Open(filename)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}
	return streamJSONL(compiled, in, os.Stdout, os.Stderr, maxBytes, onError)
}

// streamJSONL reads newline-delimited JSON records from in and writes one
// compact JSON result per record to out. Diagnostics are written to errOut.
//
// The returned exit code is 0 on success (including empty input), 2 when bad
// records were encountered, and 3 for stream read, result serialization, or
// output write failures.
func streamJSONL(compiled *jmespath.JMESPath, in io.Reader, out, errOut io.Writer, maxBytes int, onError string) int {
	reader := bufio.NewReader(in)
	writer := bufio.NewWriter(out)
	lineNo := 0
	hadBadLine := false
	for {
		line, overLimit, err := readRecordLine(reader, maxBytes)
		if err == io.EOF {
			break
		}
		lineNo++
		if err != nil {
			fmt.Fprintf(errOut, "line %d: stream-read-error: %v\n", lineNo, err)
			return 3
		}
		if overLimit {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: over-length\n", lineNo)
			if onError == "stop" {
				return 2
			}
			continue
		}
		if len(bytes.TrimSpace(line)) == 0 {
			continue
		}
		value, err := decodeExactlyOneJSON(line)
		if err != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: invalid-json: %v\n", lineNo, err)
			if onError == "stop" {
				return 2
			}
			continue
		}
		result, err := compiled.Search(value)
		if err != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: evaluation-error: %v\n", lineNo, err)
			if onError == "stop" {
				return 2
			}
			continue
		}
		encoded, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "line %d: serialization-error: %v\n", lineNo, err)
			return 3
		}
		if _, err := writer.Write(encoded); err != nil {
			return 3
		}
		if err := writer.WriteByte('\n'); err != nil {
			return 3
		}
		if err := writer.Flush(); err != nil {
			return 3
		}
	}
	if err := writer.Flush(); err != nil {
		return 3
	}
	if hadBadLine {
		return 2
	}
	return 0
}

// readRecordLine reads a single JSON Lines record from r and returns its bytes
// without the LF or CRLF terminator. A final line without a newline is also
// returned as a record.
//
// overLimit reports whether the record exceeded maxBytes; in that case line is
// empty and the remainder of the record up to (but not including) the
// terminator has been consumed, keeping memory bounded. An error of io.EOF
// means the stream ended with no partial record remaining.
func readRecordLine(r *bufio.Reader, maxBytes int) (line []byte, overLimit bool, err error) {
	var buf []byte
	var pendingCR bool
	for {
		b, rerr := r.ReadByte()
		if rerr != nil {
			if rerr != io.EOF {
				return nil, overLimit, rerr
			}
			// End of stream. A trailing lone CR is treated as content.
			if pendingCR {
				pendingCR = false
				if !overLimit {
					buf = append(buf, '\r')
					if len(buf) > maxBytes {
						overLimit = true
						buf = buf[:0]
					}
				}
			}
			if len(buf) == 0 && !overLimit {
				return nil, false, io.EOF
			}
			return buf, overLimit, nil
		}
		if pendingCR {
			pendingCR = false
			if b == '\n' {
				// CRLF terminator; the CR does not count as content.
				return buf, overLimit, nil
			}
			// The CR was content, not part of a CRLF pair.
			if !overLimit {
				buf = append(buf, '\r')
				if len(buf) > maxBytes {
					overLimit = true
					buf = buf[:0]
				}
			}
		}
		switch b {
		case '\r':
			pendingCR = true
		case '\n':
			return buf, overLimit, nil
		default:
			if !overLimit {
				buf = append(buf, b)
				if len(buf) > maxBytes {
					overLimit = true
					buf = buf[:0]
				}
			}
		}
	}
}

// decodeExactlyOneJSON parses a single JSON value from line and rejects any
// trailing content, including additional JSON values or trailing garbage.
func decodeExactlyOneJSON(line []byte) (interface{}, error) {
	decoder := json.NewDecoder(bytes.NewReader(line))
	var value interface{}
	if err := decoder.Decode(&value); err != nil {
		return nil, err
	}
	var extra interface{}
	if err := decoder.Decode(&extra); err != io.EOF {
		if err == nil {
			return nil, fmt.Errorf("multiple JSON values on one line")
		}
		return nil, err
	}
	return value, nil
}
