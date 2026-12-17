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
	// defaultMaxRecordBytes is the default --max-record-bytes value: the
	// maximum record length in bytes for --jsonl mode when the flag is absent.
	defaultMaxRecordBytes = 1048576
	// maxRecordBytesLimit is the inclusive upper bound for --max-record-bytes.
	maxRecordBytesLimit = 67108864
	// jsonlReadBufferSize is the internal buffer size used while reading a
	// record. It keeps the amount of data retained while discarding an
	// overlong record bounded to a fixed chunk.
	jsonlReadBufferSize = 64 * 1024
)

// runJSONL implements the --jsonl mode: read one JSON document per line from
// stdin or -f/--filename, evaluate a single compiled JMESPath expression
// against every document, and emit one compact JSON result per line in input
// order. It is the JSONL counterpart of runMain's single-document path.
//
// The --on-error flag controls how a bad record (malformed JSON, more than one
// JSON value on a line, trailing garbage, an evaluation error, or a record
// longer than --max-record-bytes) is handled: "stop" (the default) keeps
// already-written output and stops at the first bad record; "skip" reports the
// error and continues with the next line.
func runJSONL(c *cli.Context, expression string) int {
	onError, code := resolveOnError(c.String("on-error"))
	if code != 0 {
		return errMsg("Invalid value for --on-error: %q (expected stop or skip)", c.String("on-error"))
	}
	maxRecordBytes, code := resolveMaxRecordBytes(c.Int("max-record-bytes"))
	if code != 0 {
		return errMsg("Invalid value for --max-record-bytes: %d (expected 1..%d)", c.Int("max-record-bytes"), maxRecordBytesLimit)
	}

	// Compile the JMESPath expression exactly once and reuse it for every
	// input line.
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("%s", err)
	}

	var in io.Reader
	if name := c.String("filename"); name != "" {
		f, err := os.Open(name)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}

	return processJSONL(compiled, in, os.Stdout, os.Stderr, onError, maxRecordBytes)
}

// resolveOnError normalizes the raw --on-error value, returning the resolved
// mode and a non-zero exit code when the value is invalid. An empty value
// (flag absent or set to "") falls back to the stop default.
func resolveOnError(raw string) (string, int) {
	if raw == "" {
		raw = "stop"
	}
	if raw != "stop" && raw != "skip" {
		return "", 1
	}
	return raw, 0
}

// resolveMaxRecordBytes validates the raw --max-record-bytes value, returning
// the resolved limit and a non-zero exit code when the value is outside the
// inclusive range 1..maxRecordBytesLimit.
func resolveMaxRecordBytes(n int) (int, int) {
	if n < 1 || n > maxRecordBytesLimit {
		return 0, 1
	}
	return n, 0
}

// errMsgTo writes a formatted error message to w. It mirrors errMsg but lets
// callers direct the message to a specific writer so that the line processing
// logic stays testable.
func errMsgTo(w io.Writer, msg string, a ...interface{}) {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
}

// processJSONL consumes JSON Lines from in and writes one compact JSON result
// per line to out. Blank lines are skipped but still advance the physical line
// counter. LF, CRLF and a final line without a newline are all supported. An
// empty input produces no output. Each result is written immediately so that
// output is visible while stdin is still open.
//
// Each non-blank line must contain exactly one JSON value. A record error
// (malformed JSON, multiple JSON values, trailing garbage, an evaluation
// error, or a record longer than maxRecordBytes) is reported to errOut with its
// physical line number. Record length is counted in raw bytes excluding the LF
// or CRLF terminator: a record of exactly maxRecordBytes bytes is accepted and
// one of maxRecordBytes+1 bytes is a record error. Blank lines are
// length-checked before being skipped. With onError set to "stop", processing
// stops at the first record error after keeping already written output; with
// "skip", the bad record is skipped and later lines keep being processed, but
// the final exit code is still 2 if any record error occurred. Stream
// read/write errors always stop with exit code 3.
func processJSONL(compiled *jmespath.JMESPath, in io.Reader, out io.Writer, errOut io.Writer, onError string, maxRecordBytes int) int {
	reader := bufio.NewReaderSize(in, jsonlReadBufferSize)
	lineNo := 0
	hadRecordError := false
	for {
		content, overlong, readErr := readJSONLRecord(reader, maxRecordBytes)
		if readErr == io.EOF {
			break
		}
		if readErr != nil {
			errMsgTo(errOut, "Error reading input: %s", readErr)
			return 3
		}
		lineNo++
		if overlong {
			errMsgTo(errOut, "Error parsing input json on line %d: record exceeds --max-record-bytes=%d", lineNo, maxRecordBytes)
			if onError == "stop" {
				return 2
			}
			hadRecordError = true
			continue
		}
		if len(bytes.TrimSpace(content)) == 0 {
			// Blank line: skip parsing and output.
		} else {
			var data interface{}
			if err := json.Unmarshal(content, &data); err != nil {
				errMsgTo(errOut, "Error parsing input json on line %d: %s", lineNo, err)
				if onError == "stop" {
					return 2
				}
				hadRecordError = true
			} else if result, err := compiled.Search(data); err != nil {
				errMsgTo(errOut, "Error evaluating JMESPath expression on line %d: %s", lineNo, err)
				if onError == "stop" {
					return 2
				}
				hadRecordError = true
			} else {
				toJSON, err := json.Marshal(result)
				if err != nil {
					errMsgTo(errOut, "Error marshalling result to JSON on line %d: %s", lineNo, err)
					if onError == "stop" {
						return 2
					}
					hadRecordError = true
				} else {
					if _, err := out.Write(toJSON); err != nil {
						errMsgTo(errOut, "Error writing output: %s", err)
						return 3
					}
					if _, err := out.Write([]byte("\n")); err != nil {
						errMsgTo(errOut, "Error writing output: %s", err)
						return 3
					}
				}
			}
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}

// readJSONLRecord reads one record (line) from r. It returns the record content
// with the trailing LF or CRLF terminator removed, whether the content exceeded
// maxRecordBytes bytes, and the read error. The returned error is io.EOF only
// when the reader was already exhausted and no record data was available; a
// final record without a newline is returned with a nil error, and the next
// call reports io.EOF.
//
// Memory use is bounded: at most maxRecordBytes+2 raw bytes are retained (enough
// to tell a record of exactly maxRecordBytes content bytes from one of
// maxRecordBytes+1 content bytes even with a CRLF terminator), and anything
// beyond that is streamed and discarded so an arbitrarily long record is never
// accumulated in memory.
func readJSONLRecord(r *bufio.Reader, maxRecordBytes int) (content []byte, overlong bool, err error) {
	limit := maxRecordBytes + 2
	var raw []byte
	discarding := false
	var readErr error

	for {
		chunk, rerr := r.ReadSlice('\n')
		if rerr == bufio.ErrBufferFull {
			// The internal buffer filled before a newline was found; the line
			// keeps going. Keep only the first limit bytes and discard the rest.
			if !discarding {
				need := limit - len(raw)
				if len(chunk) > need {
					raw = append(raw, chunk[:need]...)
					overlong = true
					discarding = true
				} else {
					raw = append(raw, chunk...)
				}
			}
			continue
		}
		readErr = rerr
		if rerr != nil && rerr != io.EOF {
			return nil, false, rerr
		}
		if !discarding {
			need := limit - len(raw)
			if len(chunk) > need {
				raw = append(raw, chunk[:need]...)
				overlong = true
			} else {
				raw = append(raw, chunk...)
			}
		}
		break
	}

	if len(raw) == 0 && readErr == io.EOF {
		return nil, false, io.EOF
	}

	// Strip the line terminator (a single LF, or a CRLF pair).
	raw = bytes.TrimSuffix(raw, []byte("\n"))
	raw = bytes.TrimSuffix(raw, []byte("\r"))

	if len(raw) > maxRecordBytes {
		overlong = true
	}

	return raw, overlong, nil
}
