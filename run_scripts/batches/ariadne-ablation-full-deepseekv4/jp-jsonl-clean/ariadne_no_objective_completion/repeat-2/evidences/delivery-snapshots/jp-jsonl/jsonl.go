package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const (
	defaultMaxRecordBytes    = 10485776
	maxRecordBytesUpperBound = 67108864
)

// runJSONL executes jp in streaming JSON Lines mode: the same JMESPath
// expression is evaluated against every record on stdin (or --filename),
// with one compact JSON result written per record as soon as the record is
// fully read. It returns a process exit code (0/1/2/3).
func runJSONL(c *cli.Context) int {
	// Options that do not make sense together with --jsonl.
	if c.Bool("ast") {
		return errMsg("--jsonl cannot be used with --ast")
	}
	if c.Bool("unquoted") {
		return errMsg("--jsonl cannot be used with --unquoted")
	}

	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg(`Invalid --on-error value %q: must be "stop" or "skip"`, onError)
	}

	maxBytes := c.Int("max-record-bytes")
	if maxBytes < 1 || maxBytes > maxRecordBytesUpperBound {
		return errMsg("Invalid --max-record-bytes value %d: must be between 1 and %d", maxBytes, maxRecordBytesUpperBound)
	}

	expression, err := jsonlReadExpression(c)
	if err != nil {
		return errMsg("%s", err)
	}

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
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}

	return processJSONL(in, os.Stdout, os.Stderr, compiled, onError, maxBytes)
}

// jsonlReadExpression returns the JMESPath expression from either the
// --expr-file flag or the first positional argument, mirroring the legacy
// single-value mode.
func jsonlReadExpression(c *cli.Context) (string, error) {
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return "", fmt.Errorf("Error opening expression file: %s", err)
		}
		return string(byteExpr), nil
	}
	if len(c.Args()) == 0 {
		return "", fmt.Errorf("Must provide at least one argument.")
	}
	return c.Args()[0], nil
}

// processJSONL reads newline-delimited JSON records from in and writes one
// compact JSON result per record to out. Diagnostics are written to errOut.
// It returns 0 on success, 2 when one or more bad records were seen, and 3 on
// a stream read, marshalling, or write failure.
func processJSONL(in io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, onError string, maxBytes int) int {
	// The buffer is sized maxBytes+2 so that a record whose content is at most
	// maxBytes always fits (the extra two bytes cover the LF or CRLF
	// terminator). Reaching bufio.ErrBufferFull therefore implies the record
	// exceeded maxBytes, and only then do we discard the remainder with
	// bounded memory.
	reader := bufio.NewReaderSize(in, maxBytes+2)

	lineNo := 0
	hadBadRecord := false
	for {
		lineNo++
		line, tooLong, err := readJSONLRecord(reader, maxBytes)
		if err == io.EOF {
			break
		}
		if err != nil {
			fmt.Fprintf(errOut, "jp: read error: %s\n", err)
			return 3
		}
		if tooLong {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: record too long: exceeds %d bytes\n", lineNo, maxBytes)
			if onError == "stop" {
				return 2
			}
			continue
		}
		if isBlankJSONLLine(line) {
			continue
		}

		var value interface{}
		if err := json.Unmarshal(line, &value); err != nil {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: invalid JSON: %s\n", lineNo, err)
			if onError == "stop" {
				return 2
			}
			continue
		}

		result, err := compiled.Search(value)
		if err != nil {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: evaluation error: %s\n", lineNo, err)
			if onError == "stop" {
				return 2
			}
			continue
		}

		record, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "jp: error marshalling result to JSON: %s\n", err)
			return 3
		}
		record = append(record, '\n')
		if _, err := out.Write(record); err != nil {
			fmt.Fprintf(errOut, "jp: write error: %s\n", err)
			return 3
		}
	}

	if hadBadRecord {
		return 2
	}
	return 0
}

// readJSONLRecord reads one physical line and strips its trailing LF or CRLF.
// It returns (line, tooLong, err). err is io.EOF only when the input is
// exhausted and no data was read for the current line. A record longer than
// maxBytes is discarded in bounded memory and reported as tooLong.
func readJSONLRecord(r *bufio.Reader, maxBytes int) (line []byte, tooLong bool, err error) {
	chunk, rerr := r.ReadSlice('\n')
	if rerr == bufio.ErrBufferFull {
		// The buffer filled before a newline was found, so the record is
		// longer than maxBytes. Discard the rest of the line without
		// buffering more than the reader already holds.
		for {
			_, derr := r.ReadSlice('\n')
			switch derr {
			case bufio.ErrBufferFull:
				continue
			case io.EOF, nil:
				return nil, true, nil
			default:
				return nil, false, derr
			}
		}
	}
	if rerr == io.EOF {
		if len(chunk) == 0 {
			return nil, false, io.EOF
		}
		// Last record without a trailing newline; fall through to strip.
	} else if rerr != nil {
		return nil, false, rerr
	}

	line = chunk
	if n := len(line); n > 0 && line[n-1] == '\n' {
		line = line[:n-1]
	}
	if n := len(line); n > 0 && line[n-1] == '\r' {
		line = line[:n-1]
	}

	// Length check happens before the blank-line check: the raw byte count
	// includes in-line whitespace but excludes the LF/CRLF terminator.
	if len(line) > maxBytes {
		return nil, true, nil
	}
	return line, false, nil
}

// isBlankJSONLLine reports whether a record is composed entirely of
// whitespace and should therefore be skipped without producing output.
func isBlankJSONLLine(line []byte) bool {
	return len(bytes.TrimSpace(line)) == 0
}
