package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const (
	// defaultMaxRecordBytes is the default value of --max-record-bytes.
	defaultMaxRecordBytes = 10485776
	// maxRecordBytesLimit is the inclusive upper bound of --max-record-bytes.
	maxRecordBytesLimit = 67108864
)

// jsonlReader reads newline-delimited records one at a time from an io.Reader.
// It streams in bounded memory and supports LF and CRLF line separators as
// well as a final line without a trailing newline.
type jsonlReader struct {
	br *bufio.Reader
}

func newJSONLReader(r io.Reader) *jsonlReader {
	return &jsonlReader{br: bufio.NewReader(r)}
}

// nextRecord returns the bytes of the next physical record with its line
// separator (LF or CRLF) removed. overlong reports whether the record
// exceeded maxBytes (in which case the returned bytes are discarded and the
// rest of the record is thrown away in bounded memory). It returns io.EOF
// when there are no more records in the stream.
func (r *jsonlReader) nextRecord(maxBytes int) (content []byte, overlong bool, err error) {
	var (
		count     int
		pendingCR bool
	)
	for {
		b, e := r.br.ReadByte()
		if e == io.EOF {
			// A trailing '\r' without a following '\n' is record content.
			if pendingCR {
				if count+1 > maxBytes {
					return nil, true, nil
				}
				content = append(content, '\r')
				count++
			}
			if count == 0 && len(content) == 0 {
				return nil, false, io.EOF
			}
			return content, false, nil
		}
		if e != nil {
			return nil, false, e
		}
		if b == '\n' {
			// The pending '\r', if any, belongs to a CRLF separator and is
			// therefore not part of the record.
			return content, overlong, nil
		}
		if overlong {
			continue
		}
		if b == '\r' {
			if pendingCR {
				// Two consecutive '\r' bytes: the earlier one is content.
				if count+1 > maxBytes {
					overlong = true
					content = nil
				} else {
					content = append(content, '\r')
					count++
				}
			}
			pendingCR = true
			continue
		}
		// An ordinary byte. Commit any pending '\r' before it first.
		if pendingCR {
			if count+1 > maxBytes {
				overlong = true
				content = nil
			} else {
				content = append(content, '\r')
				count++
			}
			pendingCR = false
		}
		if overlong {
			continue
		}
		if count+1 > maxBytes {
			overlong = true
			content = nil
		} else {
			content = append(content, b)
			count++
		}
	}
}

// isBlankLine reports whether b consists solely of whitespace.
func isBlankLine(b []byte) bool {
	for _, c := range b {
		switch c {
		case ' ', '\t', '\r', '\n', '\v', '\f':
		default:
			return false
		}
	}
	return true
}

func runJSONL(c *cli.Context) int {
	if c.Bool("ast") {
		return errMsg("--jsonl cannot be used with --ast.")
	}
	if c.Bool("unquoted") {
		return errMsg("--jsonl cannot be used with --unquoted.")
	}
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("--on-error must be one of 'stop' or 'skip', got %q.", onError)
	}
	maxBytes := c.Int("max-record-bytes")
	if maxBytes < 1 || maxBytes > maxRecordBytesLimit {
		return errMsg("--max-record-bytes must be an integer between 1 and %d.", maxRecordBytesLimit)
	}
	expression, code := readExpression(c)
	if code != 0 {
		return code
	}
	query, err := jmespath.Compile(expression)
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
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		input = f
	} else {
		input = os.Stdin
	}
	return runJSONLStream(input, os.Stdout, os.Stderr, query, onError, maxBytes)
}

func runJSONLStream(input io.Reader, out, errOut io.Writer, query *jmespath.JMESPath, onError string, maxBytes int) int {
	reader := newJSONLReader(input)
	lineNum := 0
	for {
		content, overlong, err := reader.nextRecord(maxBytes)
		if err == io.EOF {
			return 0
		}
		lineNum++
		if err != nil {
			fmt.Fprintf(errOut, "jsonl line %d: read error: %s\n", lineNum, err)
			return 2
		}
		if overlong {
			fmt.Fprintf(errOut, "jsonl line %d: record too long (exceeds --max-record-bytes=%d)\n", lineNum, maxBytes)
			if onError == "stop" {
				return 2
			}
			continue
		}
		if isBlankLine(content) {
			continue
		}
		var record interface{}
		if err := json.Unmarshal(content, &record); err != nil {
			fmt.Fprintf(errOut, "jsonl line %d: invalid JSON: %s\n", lineNum, err)
			if onError == "stop" {
				return 2
			}
			continue
		}
		result, err := query.Search(record)
		if err != nil {
			fmt.Fprintf(errOut, "jsonl line %d: error evaluating JMESPath expression: %s\n", lineNum, err)
			return 1
		}
		output, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		if _, err := out.Write(output); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
		if _, err := io.WriteString(out, "\n"); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
	}
}
