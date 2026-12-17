package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const (
	maxRecordBytesDefault = 10485776
	maxRecordBytesLimit   = 67108864
)

// errRecordTooLong reports that a single JSON Lines record exceeded the
// configured --max-record-bytes limit.
var errRecordTooLong = errors.New("record exceeds byte limit")

func runJSONL(c *cli.Context) int {
	if c.Bool("ast") {
		return errMsg("Error: --ast cannot be used with --jsonl.")
	}
	if c.Bool("unquoted") {
		return errMsg("Error: --unquoted cannot be used with --jsonl.")
	}

	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Error: --on-error must be 'stop' or 'skip'.")
	}

	maxBytes := c.Int("max-record-bytes")
	if maxBytes < 1 || maxBytes > maxRecordBytesLimit {
		return errMsg("Error: --max-record-bytes must be an integer between 1 and %d.", maxRecordBytesLimit)
	}

	var expression string
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		expression = string(byteExpr)
		if err != nil {
			return errMsg("Error opening expression file: %s", err)
		}
	} else {
		if len(c.Args()) == 0 {
			return errMsg("Must provide at least one argument.")
		}
		expression = c.Args()[0]
	}

	// Compile the expression exactly once and reuse it for every record.
	compiled, err := jmespath.Compile(expression)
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

	return streamJSONL(input, os.Stdout, os.Stderr, compiled, onError == "skip", maxBytes)
}

// streamJSONL evaluates compiled against each JSON Lines record read from in,
// writing one compact JSON result per input record to out. Diagnostics are
// written to diag. When skip is true bad records are discarded and processing
// continues; otherwise processing stops at the first bad record.
func streamJSONL(in io.Reader, out, diag io.Writer, compiled *jmespath.JMESPath, skip bool, maxBytes int) int {
	reader := bufio.NewReaderSize(in, 64*1024)
	lineNo := 0
	hadBadRecord := false

	writeResult := func(result interface{}) int {
		data, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(diag, "jsonl: error marshalling result: %s\n", err)
			return 3
		}
		data = append(data, '\n')
		if _, err := out.Write(data); err != nil {
			fmt.Fprintf(diag, "jsonl: error writing output: %s\n", err)
			return 3
		}
		return 0
	}

	for {
		data, err := readRecord(reader, maxBytes, skip)
		if err == io.EOF {
			break
		}
		lineNo++
		if err == errRecordTooLong {
			fmt.Fprintf(diag, "jsonl: line %d: record too long: exceeds %d bytes\n", lineNo, maxBytes)
			hadBadRecord = true
			if skip {
				continue
			}
			return 2
		}
		if err != nil {
			fmt.Fprintf(diag, "jsonl: line %d: input error: %s\n", lineNo, err)
			return 3
		}

		// Length is enforced above; only now can a record be treated as a
		// blank line to skip.
		if len(bytes.TrimSpace(data)) == 0 {
			continue
		}

		var value interface{}
		if err := decodeOneJSON(data, &value); err != nil {
			fmt.Fprintf(diag, "jsonl: line %d: parse error: %s\n", lineNo, err)
			hadBadRecord = true
			if skip {
				continue
			}
			return 2
		}

		result, err := compiled.Search(value)
		if err != nil {
			fmt.Fprintf(diag, "jsonl: line %d: evaluation error: %s\n", lineNo, err)
			hadBadRecord = true
			if skip {
				continue
			}
			return 2
		}

		if rc := writeResult(result); rc != 0 {
			return rc
		}
	}

	if hadBadRecord {
		return 2
	}
	return 0
}

// decodeOneJSON decodes exactly one JSON value from data. A second value or
// trailing non-whitespace data is reported as an error.
func decodeOneJSON(data []byte, value interface{}) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	if err := decoder.Decode(value); err != nil {
		return err
	}
	var extra interface{}
	if err := decoder.Decode(&extra); err != io.EOF {
		return errors.New("multiple JSON values or trailing data")
	}
	return nil
}

// readRecord reads a single physical line from r and returns its content with
// the terminating LF (and the CR of a CRLF terminator) removed. If the record
// exceeds maxBytes it returns errRecordTooLong. When consume is true and the
// record is overlong, the remainder of the line is discarded using a bounded
// buffer so the next call reads the following line.
func readRecord(r *bufio.Reader, maxBytes int, consume bool) ([]byte, error) {
	line := make([]byte, 0, 1024)
	for {
		b, err := r.ReadByte()
		if err != nil {
			if err == io.EOF {
				if len(line) == 0 {
					return nil, io.EOF
				}
				if len(line) > maxBytes {
					return nil, errRecordTooLong
				}
				return line, nil
			}
			return nil, err
		}

		switch b {
		case '\n':
			if len(line) > maxBytes {
				return nil, errRecordTooLong
			}
			return line, nil
		case '\r':
			// Look ahead for LF so a CRLF terminator is never counted as
			// record content.
			if next, perr := r.Peek(1); perr == nil && next[0] == '\n' {
				_, _ = r.ReadByte()
				if len(line) > maxBytes {
					return nil, errRecordTooLong
				}
				return line, nil
			}
			line = append(line, b)
		default:
			line = append(line, b)
		}

		if len(line) > maxBytes {
			if consume {
				discardUntilLF(r)
			}
			return nil, errRecordTooLong
		}
	}
}

// discardUntilLF consumes the remainder of the current line using only the
// fixed-size buffer owned by r.
func discardUntilLF(r *bufio.Reader) {
	for {
		_, err := r.ReadSlice('\n')
		if err == bufio.ErrBufferFull {
			continue
		}
		return
	}
}
