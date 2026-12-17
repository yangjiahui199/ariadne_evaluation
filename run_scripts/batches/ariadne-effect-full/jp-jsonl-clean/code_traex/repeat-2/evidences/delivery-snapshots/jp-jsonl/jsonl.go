package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strconv"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const (
	jsonlDefaultRecordBytes = 10485776
	jsonlMinRecordBytes     = 1
	jsonlMaxRecordBytes     = 67108864
	jsonlBufferSize         = 64 * 1024
)

// runJSONL implements the streaming --jsonl mode. It reads records (physical
// lines) one at a time, evaluates the already-resolved JMESPath expression
// against each record, and writes one compact JSON result per input line.
func runJSONL(c *cli.Context, expression string) int {
	if c.Bool("ast") {
		return errMsg("Error: --ast cannot be used together with --jsonl.")
	}
	if c.Bool("unquoted") {
		return errMsg("Error: --unquoted (or JP_UNQUOTED) cannot be used together with --jsonl.")
	}

	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Error: invalid --on-error value %q: must be either \"stop\" or \"skip\".", onError)
	}

	maxRecordBytes, err := strconv.Atoi(c.String("max-record-bytes"))
	if err != nil || maxRecordBytes < jsonlMinRecordBytes || maxRecordBytes > jsonlMaxRecordBytes {
		return errMsg("Error: invalid --max-record-bytes value %q: must be an integer between %d and %d.",
			c.String("max-record-bytes"), jsonlMinRecordBytes, jsonlMaxRecordBytes)
	}

	expr, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error compiling JMESPath expression: %s", err)
	}

	var input io.Reader
	if c.String("filename") != "" {
		f, ferr := os.Open(c.String("filename"))
		if ferr != nil {
			return errMsg("Error opening input file: %s", ferr)
		}
		defer f.Close()
		input = f
	} else {
		input = os.Stdin
	}

	return streamJSONL(input, os.Stdout, expr, onError, maxRecordBytes)
}

// streamJSONL reads records from r and writes one compact JSON result per
// record to w. Invalid records are diagnosed on stderr. stop keeps the output
// already produced and returns immediately; skip continues but the final exit
// code is still non-zero. Stream read, serialization and write failures are
// fatal and return exit code 3.
func streamJSONL(r io.Reader, w io.Writer, expr *jmespath.JMESPath, onError string, maxRecordBytes int) int {
	br := bufio.NewReaderSize(r, jsonlBufferSize)

	hadError := false
	lineNo := 0
	for {
		record, tooLong, rerr := readRecord(br, maxRecordBytes)
		if rerr == io.EOF {
			break
		}
		if rerr != nil {
			fmt.Fprintf(os.Stderr, "Error reading input: %s\n", rerr)
			return 3
		}
		lineNo++

		if tooLong {
			hadError = true
			fmt.Fprintf(os.Stderr, "line %d: record too long (exceeds %d bytes)\n", lineNo, maxRecordBytes)
			if onError == "stop" {
				return 2
			}
			continue
		}

		if len(bytes.TrimSpace(record)) == 0 {
			continue
		}

		var value interface{}
		dec := json.NewDecoder(bytes.NewReader(record))
		if derr := dec.Decode(&value); derr != nil {
			hadError = true
			fmt.Fprintf(os.Stderr, "line %d: parse error: %v\n", lineNo, derr)
			if onError == "stop" {
				return 2
			}
			continue
		}
		if derr := dec.Decode(new(interface{})); derr != io.EOF {
			hadError = true
			fmt.Fprintf(os.Stderr, "line %d: parse error: trailing data after JSON value\n", lineNo)
			if onError == "stop" {
				return 2
			}
			continue
		}

		result, serr := expr.Search(value)
		if serr != nil {
			hadError = true
			fmt.Fprintf(os.Stderr, "line %d: evaluation error: %v\n", lineNo, serr)
			if onError == "stop" {
				return 2
			}
			continue
		}

		out, merr := json.Marshal(result)
		if merr != nil {
			fmt.Fprintf(os.Stderr, "Error marshalling result to JSON: %s\n", merr)
			return 3
		}
		if _, werr := w.Write(out); werr != nil {
			fmt.Fprintf(os.Stderr, "Error writing output: %s\n", werr)
			return 3
		}
		if _, werr := w.Write([]byte("\n")); werr != nil {
			fmt.Fprintf(os.Stderr, "Error writing output: %s\n", werr)
			return 3
		}
	}

	if hadError {
		return 2
	}
	return 0
}

// readRecord reads one physical line from br using bounded memory. The
// returned record excludes the trailing newline and an immediately preceding
// carriage return (CRLF). If the record content exceeds maxBytes, tooLong is
// true and record is nil; the remainder of the line is discarded in bounded
// chunks. A clean end of stream with no data remaining returns io.EOF.
func readRecord(br *bufio.Reader, maxBytes int) (record []byte, tooLong bool, err error) {
	var buf []byte
	for {
		frag, rerr := br.ReadSlice('\n')
		switch rerr {
		case nil:
			// frag includes the trailing newline byte.
			frag = frag[:len(frag)-1]
			// Strip a trailing carriage return from a CRLF line ending; the
			// delimiter bytes are not part of the record length.
			if len(frag) > 0 && frag[len(frag)-1] == '\r' {
				frag = frag[:len(frag)-1]
			}
			if !tooLong {
				if len(buf)+len(frag) > maxBytes {
					tooLong = true
					buf = nil
				} else {
					buf = append(buf, frag...)
				}
			}
			return buf, tooLong, nil
		case bufio.ErrBufferFull:
			// The buffer filled before a newline was found; frag has no delimiter.
			if !tooLong && len(buf)+len(frag) > maxBytes {
				tooLong = true
				buf = nil
			} else if !tooLong {
				buf = append(buf, frag...)
			}
		case io.EOF:
			if len(frag) == 0 && len(buf) == 0 {
				return nil, false, io.EOF
			}
			if !tooLong {
				if len(buf)+len(frag) > maxBytes {
					tooLong = true
					buf = nil
				} else {
					buf = append(buf, frag...)
				}
			}
			return buf, tooLong, nil
		default:
			return nil, tooLong, rerr
		}
	}
}
