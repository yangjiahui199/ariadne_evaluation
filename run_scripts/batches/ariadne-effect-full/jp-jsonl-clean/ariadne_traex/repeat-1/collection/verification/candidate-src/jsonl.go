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

// maxRecordTerminatorBytes is the size in bytes of the longest supported line
// terminator ("\r\n"). It is added to the reader buffer so that a record of
// exactly the maximum allowed size followed by a CRLF terminator still fits in
// a single read without being mistaken for an oversized record.
const maxRecordTerminatorBytes = 2

// runJSONL compiles the JMESPath expression once and streams newline-delimited
// JSON records from stdin or -f/--filename, printing one compact JSON result
// per record.
func runJSONL(c *cli.Context, expression string) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("%s", err)
	}

	var in io.Reader = os.Stdin
	if name := c.String("filename"); name != "" {
		f, err := os.Open(name)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	}

	return runJSONLStream(in, os.Stdout, os.Stderr, compiled, c.String("on-error"), c.Int("max-record-bytes"))
}

// runJSONLStream evaluates the already compiled expression against each record
// read from in, writing one compact JSON result per successful record to out.
// It returns 0 on success, 2 when any bad record was encountered, and 3 on a
// stream read, result serialization, or output write failure.
func runJSONLStream(in io.Reader, out, errOut io.Writer, compiled *jmespath.JMESPath, onError string, maxRecordBytes int) int {
	br := bufio.NewReaderSize(in, maxRecordBytes+maxRecordTerminatorBytes)
	lineNum := 0
	hadBadLine := false

	for {
		lineNum++
		content, overflow, err := readRecordLine(br)
		if err == io.EOF {
			break
		}
		if err != nil {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 3
		}

		if overflow {
			// The record exceeded the reader buffer before reaching its
			// terminator. Discard the remainder with bounded memory so that
			// processing can continue with the next record.
			if err := discardRecord(br); err != nil && err != io.EOF {
				fmt.Fprintf(errOut, "Error reading input: %s\n", err)
				return 3
			}
			reportBadLine(errOut, lineNum, "record too long", nil)
			if onError == "stop" {
				return 2
			}
			hadBadLine = true
			continue
		}
		if len(content) > maxRecordBytes {
			reportBadLine(errOut, lineNum, "record too long", nil)
			if onError == "stop" {
				return 2
			}
			hadBadLine = true
			continue
		}
		if isBlankLine(content) {
			continue
		}

		value, err := decodeRecord(content)
		if err != nil {
			reportBadLine(errOut, lineNum, "invalid JSON", err)
			if onError == "stop" {
				return 2
			}
			hadBadLine = true
			continue
		}

		result, err := compiled.Search(value)
		if err != nil {
			reportBadLine(errOut, lineNum, "evaluation error", err)
			if onError == "stop" {
				return 2
			}
			hadBadLine = true
			continue
		}

		line, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		line = append(line, '\n')
		if _, err := out.Write(line); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
	}

	if hadBadLine {
		return 2
	}
	return 0
}

// readRecordLine reads a single record line from br. The returned content has
// any trailing LF or CRLF line terminator removed. It returns:
//
//	content  - the record bytes without the line terminator
//	overflow - true when the record filled the reader buffer before reaching a
//	           line terminator, meaning the record is larger than the buffer
//	err      - io.EOF when the input is exhausted and no bytes remain, or an
//	           underlying read error
func readRecordLine(br *bufio.Reader) (content []byte, overflow bool, err error) {
	line, err := br.ReadSlice('\n')
	switch err {
	case nil:
		return stripLineTerminator(line), false, nil
	case bufio.ErrBufferFull:
		return line, true, nil
	case io.EOF:
		if len(line) == 0 {
			return nil, false, io.EOF
		}
		return line, false, nil
	default:
		return nil, false, err
	}
}

// discardRecord reads and discards the remainder of a record that exceeded the
// reader buffer, using only bounded memory. It returns nil once the record's
// terminating newline has been consumed, io.EOF if the stream ends first, or an
// underlying read error.
func discardRecord(br *bufio.Reader) error {
	for {
		_, err := br.ReadSlice('\n')
		switch err {
		case nil:
			return nil
		case bufio.ErrBufferFull:
			continue
		case io.EOF:
			return io.EOF
		default:
			return err
		}
	}
}

// stripLineTerminator removes a single trailing LF, or a CRLF pair, from line.
func stripLineTerminator(line []byte) []byte {
	if n := len(line); n > 0 && line[n-1] == '\n' {
		line = line[:n-1]
		if len(line) > 0 && line[len(line)-1] == '\r' {
			line = line[:len(line)-1]
		}
	}
	return line
}

// isBlankLine reports whether content consists solely of whitespace.
func isBlankLine(content []byte) bool {
	return len(bytes.TrimSpace(content)) == 0
}

// decodeRecord decodes exactly one JSON value from content. It returns an error
// when the content is not valid JSON, contains more than one JSON value, or has
// trailing data after the value.
func decodeRecord(content []byte) (interface{}, error) {
	dec := json.NewDecoder(bytes.NewReader(content))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		return nil, err
	}
	if err := ensureEndOfJSON(dec); err != nil {
		return nil, err
	}
	return value, nil
}

// ensureEndOfJSON verifies that no additional JSON value or trailing data
// follows the value already decoded from dec.
func ensureEndOfJSON(dec *json.Decoder) error {
	var extra interface{}
	err := dec.Decode(&extra)
	if err == io.EOF {
		return nil
	}
	if err == nil {
		return fmt.Errorf("unexpected extra data after JSON value")
	}
	return err
}

// reportBadLine writes a diagnostic for a bad record to errOut, including the
// 1-based physical line number and the error category.
func reportBadLine(errOut io.Writer, lineNum int, category string, detail error) {
	if detail == nil {
		fmt.Fprintf(errOut, "Error on line %d: %s\n", lineNum, category)
		return
	}
	fmt.Fprintf(errOut, "Error on line %d: %s: %s\n", lineNum, category, detail)
}
