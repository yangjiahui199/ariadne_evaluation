package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"strconv"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const (
	// defaultMaxRecordBytes is the default --max-record-bytes value.
	defaultMaxRecordBytes = 10485776
	// minMaxRecordBytes and maxMaxRecordBytes bound --max-record-bytes.
	minMaxRecordBytes = 1
	maxMaxRecordBytes = 67108864
	// jsonlBufSize is the internal read buffer size. It bounds the memory
	// used while discarding an over-long record.
	jsonlBufSize = 64 * 1024
)

type jsonlOptions struct {
	onError        string
	maxRecordBytes int
}

// parseJSONLOptions validates --on-error and --max-record-bytes for --jsonl
// mode. A non-zero return value is an exit code; the diagnostic has already
// been written to stderr.
func parseJSONLOptions(c *cli.Context) (jsonlOptions, int) {
	opts := jsonlOptions{
		onError:        c.String("on-error"),
		maxRecordBytes: defaultMaxRecordBytes,
	}
	if opts.onError != "stop" && opts.onError != "skip" {
		return opts, errMsg("Invalid --on-error value %q: must be 'stop' or 'skip'.", opts.onError)
	}
	if v := c.String("max-record-bytes"); v != "" {
		n, err := strconv.Atoi(v)
		if err != nil || n < minMaxRecordBytes || n > maxMaxRecordBytes {
			return opts, errMsg("Invalid --max-record-bytes value %q: must be an integer between %d and %d.", v, minMaxRecordBytes, maxMaxRecordBytes)
		}
		opts.maxRecordBytes = n
	}
	return opts, 0
}

// runJSONL reads JSON Lines input and applies the expression to each record.
func runJSONL(c *cli.Context, expression string, opts jsonlOptions) int {
	// Compile the expression exactly once so a bad expression is rejected
	// before any input is consumed.
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("%s", err)
	}

	var in io.Reader = stdinStream
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	}

	return runJSONLStream(compiled, opts, in, stdoutStream, stderrStream)
}

// runJSONLStream is the streaming core of --jsonl mode. It reads records one
// at a time, never buffering the entire input, and writes each result as soon
// as its record is complete.
func runJSONLStream(compiled *jmespath.JMESPath, opts jsonlOptions, in io.Reader, out, errOut io.Writer) int {
	br := bufio.NewReaderSize(in, jsonlBufSize)

	hadBadRecord := false
	lineNo := 0

	for {
		data, tooLong, eof, err := readPhysicalLine(br, opts.maxRecordBytes)
		if err != nil {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 3
		}
		if eof {
			break
		}
		lineNo++

		if tooLong {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: overlong: record exceeds max-record-bytes (%d)\n", lineNo, opts.maxRecordBytes)
			if opts.onError == "stop" {
				break
			}
			continue
		}
		if isBlankLine(data) {
			continue
		}

		var record interface{}
		if perr := parseSingleJSON(data, &record); perr != nil {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: parse: %s\n", lineNo, perr)
			if opts.onError == "stop" {
				break
			}
			continue
		}

		result, eerr := compiled.Search(record)
		if eerr != nil {
			hadBadRecord = true
			fmt.Fprintf(errOut, "jp: line %d: evaluate: %s\n", lineNo, eerr)
			if opts.onError == "stop" {
				break
			}
			continue
		}

		toJSON, merr := json.Marshal(result)
		if merr != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", merr)
			return 3
		}
		if _, werr := out.Write(toJSON); werr != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", werr)
			return 3
		}
		if _, werr := io.WriteString(out, "\n"); werr != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", werr)
			return 3
		}
	}

	if hadBadRecord {
		return 2
	}
	return 0
}

// readPhysicalLine reads a single physical line from br. It returns the line
// content with the LF terminator and, for CRLF, the preceding CR removed. If
// the record content (excluding the terminator) exceeds maxBytes, tooLong is
// true and the returned data is nil; the remainder of the line is discarded
// using only bounded memory. eof is true when the underlying reader reaches
// end-of-input with no complete line remaining. A non-EOF read error is
// returned in err.
func readPhysicalLine(br *bufio.Reader, maxBytes int) (data []byte, tooLong, eof bool, err error) {
	// Allow up to two extra raw bytes for an LF/CRLF terminator that is not
	// counted toward the record length.
	rawLimit := maxBytes + 2
	var raw []byte
	over := false
	for {
		chunk, rerr := br.ReadSlice('\n')
		terminated := len(chunk) > 0 && chunk[len(chunk)-1] == '\n'

		if !over {
			if len(raw)+len(chunk) > rawLimit {
				over = true
				raw = nil
			} else {
				raw = append(raw, chunk...)
			}
		}

		switch {
		case terminated:
			return finishLine(raw, over, maxBytes)
		case rerr == bufio.ErrBufferFull:
			continue
		case rerr == io.EOF:
			if !over && len(raw) == 0 {
				return nil, false, true, nil
			}
			return finishLine(raw, over, maxBytes)
		default:
			return nil, over, false, rerr
		}
	}
}

// finishLine strips the trailing LF and, for CRLF, the preceding CR, then
// enforces the record length limit.
func finishLine(raw []byte, over bool, maxBytes int) ([]byte, bool, bool, error) {
	if over {
		return nil, true, false, nil
	}
	hadLF := false
	if n := len(raw); n > 0 && raw[n-1] == '\n' {
		raw = raw[:n-1]
		hadLF = true
	}
	if hadLF {
		if n := len(raw); n > 0 && raw[n-1] == '\r' {
			raw = raw[:n-1]
		}
	}
	if len(raw) > maxBytes {
		return nil, true, false, nil
	}
	return raw, false, false, nil
}

// isBlankLine reports whether b consists solely of JSON whitespace.
func isBlankLine(b []byte) bool {
	for _, ch := range b {
		switch ch {
		case ' ', '\t', '\r', '\n', '\v', '\f':
		default:
			return false
		}
	}
	return true
}

// parseSingleJSON decodes exactly one JSON value from data and rejects any
// trailing non-whitespace data.
func parseSingleJSON(data []byte, out *interface{}) error {
	dec := json.NewDecoder(bytes.NewReader(data))
	if err := dec.Decode(out); err != nil {
		return err
	}
	if _, err := dec.Token(); err != io.EOF {
		return errors.New("trailing data after JSON value")
	}
	return nil
}
