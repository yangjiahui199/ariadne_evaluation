package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"strings"

	"github.com/jmespath/go-jmespath"
)

const (
	defaultMaxRecordBytes = 10485776
	minMaxRecordBytes     = 1
	maxMaxRecordBytes     = 67108864
)

// Error categories reported for a bad JSON Lines record.
const (
	recordErrorJSON    = "invalid JSON"
	recordErrorTooLong = "record too long"
	recordErrorEval    = "evaluation error"
)

// runJSONL evaluates a single compiled JMESPath expression against each line of
// input, emitting one compact JSON result per line. It streams input and output:
// a result is written as soon as the first complete record is read, without
// buffering the whole input.
//
// onError controls how bad records are handled: "stop" halts at the first bad
// record while "skip" continues past it (still returning a non-zero exit code).
// maxBytes is the per-record byte limit applied before blank-line detection.
func runJSONL(expression string, in io.Reader, out io.Writer, errOut io.Writer, onError string, maxBytes int) int {
	// The expression is compiled exactly once.
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			fmt.Fprintf(errOut, "%s\n%s\n\n", syntaxError, syntaxError.HighlightLocation())
		} else {
			fmt.Fprintf(errOut, "%s\n", err)
		}
		return 1
	}

	reader := bufio.NewReader(in)
	writer := bufio.NewWriter(out)
	lineNum := 0
	hadBadRecord := false

	for {
		line, overlong, err := readRecord(reader, maxBytes)
		if err == io.EOF {
			break
		}
		if err != nil {
			// A stream read failure is fatal and cannot be skipped.
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 3
		}
		lineNum++

		if overlong {
			// The length limit is checked before blank-line detection.
			fmt.Fprintf(errOut, "Error on line %d: %s: record exceeds --max-record-bytes of %d bytes\n",
				lineNum, recordErrorTooLong, maxBytes)
			hadBadRecord = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		if isBlank(line) {
			continue
		}

		var value interface{}
		if err := json.Unmarshal(line, &value); err != nil {
			fmt.Fprintf(errOut, "Error on line %d: %s: %s\n", lineNum, recordErrorJSON, err)
			hadBadRecord = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		result, err := compiled.Search(value)
		if err != nil {
			fmt.Fprintf(errOut, "Error on line %d: %s: %s\n", lineNum, recordErrorEval, err)
			hadBadRecord = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		data, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		data = append(data, '\n')
		if _, err := writer.Write(data); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
		if err := writer.Flush(); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
	}

	if err := writer.Flush(); err != nil {
		fmt.Fprintf(errOut, "Error writing output: %s\n", err)
		return 3
	}

	if hadBadRecord {
		return 2
	}
	return 0
}

// readRecord reads a single physical line from r, stripping a trailing LF or
// CRLF terminator. It returns:
//
//   - data: the raw record bytes (excluding the terminator), or nil when the
//     record was overlong and its remaining bytes were discarded;
//   - overlong: true when the record contained more than maxBytes bytes;
//   - err: io.EOF when the input was exhausted without another record, or a
//     non-EOF read error otherwise.
//
// Overlong lines are discarded in bounded memory: once maxBytes is exceeded,
// the accumulated bytes are released and the remainder of the line is consumed
// byte by byte without being stored.
func readRecord(r *bufio.Reader, maxBytes int) (data []byte, overlong bool, err error) {
	var buf []byte
	overlong = false
	// pendingCR is true when the previous byte was '\r' and we have not yet
	// determined whether it ends a CRLF terminator or is part of the record.
	pendingCR := false

	for {
		b, rerr := r.ReadByte()
		if rerr != nil {
			if rerr == io.EOF {
				// A trailing '\r' at EOF is record content, not a terminator.
				if pendingCR && !overlong {
					buf = append(buf, '\r')
					if len(buf) > maxBytes {
						overlong = true
						buf = nil
					}
				}
				if overlong {
					return nil, true, nil
				}
				if len(buf) == 0 {
					return nil, false, io.EOF
				}
				return buf, false, nil
			}
			return nil, false, rerr
		}

		if pendingCR {
			if b == '\n' {
				// The '\r' was the CR of a CRLF terminator.
				if overlong {
					return nil, true, nil
				}
				return buf, false, nil
			}
			// The '\r' was content; fold it into the record.
			if !overlong {
				buf = append(buf, '\r')
				if len(buf) > maxBytes {
					overlong = true
					buf = nil
				}
			}
			pendingCR = false
		}

		if b == '\r' {
			pendingCR = true
			continue
		}
		if b == '\n' {
			if overlong {
				return nil, true, nil
			}
			return buf, false, nil
		}
		if overlong {
			continue
		}
		buf = append(buf, b)
		if len(buf) > maxBytes {
			overlong = true
			buf = nil
		}
	}
}

// isBlank reports whether a record contains only whitespace.
func isBlank(line []byte) bool {
	return strings.TrimSpace(string(line)) == ""
}
