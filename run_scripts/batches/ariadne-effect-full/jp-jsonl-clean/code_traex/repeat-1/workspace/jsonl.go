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
	defaultMaxRecordBytes = 10485776
	maxRecordBytesLimit   = 67108864
)

// runJSONLines executes the streaming JSON Lines mode. The expression is read
// and compiled exactly once; each non-blank line is decoded as a single JSON
// value and evaluated against the compiled expression, with results written
// one compact JSON value per line as soon as each record is processed.
func runJSONLines(c *cli.Context) int {
	onError := c.String("on-error")
	maxBytes := c.Int("max-record-bytes")

	var expression string
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return errMsg(os.Stderr, "Error opening expression file: %s", err)
		}
		expression = string(byteExpr)
	} else {
		if len(c.Args()) == 0 {
			return errMsg(os.Stderr, "Must provide at least one argument.")
		}
		expression = c.Args()[0]
	}

	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(os.Stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(os.Stderr, "Error compiling JMESPath expression: %s", err)
	}

	var in io.Reader
	var closer io.Closer
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg(os.Stderr, "Error opening input file: %s", err)
		}
		in = f
		closer = f
	} else {
		in = os.Stdin
	}
	if closer != nil {
		defer closer.Close()
	}

	return streamJSONLines(in, os.Stdout, os.Stderr, compiled, onError, maxBytes)
}

// streamJSONLines reads records from in and writes results to out. It returns
// the process exit code: 0 on success (including empty input), 2 when at least
// one bad record was seen, and 3 on stream read, serialization or write
// failures.
func streamJSONLines(in io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, onError string, maxBytes int) int {
	br := bufio.NewReaderSize(in, 64*1024)
	w := bufio.NewWriterSize(out, 64*1024)

	flush := func() int {
		if err := w.Flush(); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
		return 0
	}

	lineNo := 0
	hadBad := false

	for {
		lineNo++
		record, status, err := readRecord(br, maxBytes, onError == "skip")
		switch status {
		case recordEOF:
			if rc := flush(); rc != 0 {
				return rc
			}
			if hadBad {
				return 2
			}
			return 0
		case recordReadError:
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			_ = flush()
			return 3
		case recordTooLong:
			hadBad = true
			fmt.Fprintf(errOut, "jsonl: line %d: record too long (exceeds %d bytes)\n", lineNo, maxBytes)
			if onError == "stop" {
				if rc := flush(); rc != 0 {
					return rc
				}
				return 2
			}
			continue
		}

		// Length was already validated before the blank-line check.
		if isBlank(record) {
			continue
		}

		var value interface{}
		if err := decodeSingleJSON(record, &value); err != nil {
			hadBad = true
			fmt.Fprintf(errOut, "jsonl: line %d: invalid JSON: %s\n", lineNo, err)
			if onError == "stop" {
				if rc := flush(); rc != 0 {
					return rc
				}
				return 2
			}
			continue
		}

		result, err := compiled.Search(value)
		if err != nil {
			hadBad = true
			fmt.Fprintf(errOut, "jsonl: line %d: evaluation error: %s\n", lineNo, err)
			if onError == "stop" {
				if rc := flush(); rc != 0 {
					return rc
				}
				return 2
			}
			continue
		}

		encoded, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			_ = flush()
			return 3
		}
		if _, err := w.Write(encoded); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
		if err := w.WriteByte('\n'); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
		if rc := flush(); rc != 0 {
			return rc
		}
	}
}

type recordStatus int

const (
	recordOK recordStatus = iota
	recordTooLong
	recordEOF
	recordReadError
)

// readRecord reads one line from br and returns its content without the LF or
// CRLF terminator. Memory is bounded: at most maxBytes+1 bytes of content are
// retained. When the line exceeds maxBytes and discard is true, the remainder
// of the line is consumed with bounded memory so the next call resumes at the
// next line. Length is checked before the caller decides whether the line is
// blank.
func readRecord(br *bufio.Reader, maxBytes int, discard bool) ([]byte, recordStatus, error) {
	var content []byte
	terminatedByNewline := false

	for {
		frag, err := br.ReadSlice('\n')
		if err == nil {
			// frag includes the trailing '\n'.
			frag = frag[:len(frag)-1]
			terminatedByNewline = true
			var overflow bool
			content, overflow = appendUpTo(content, frag, maxBytes+1)
			if overflow {
				// The delimiter has already been consumed and the line is
				// definitely overlong even after CR stripping.
				return nil, recordTooLong, nil
			}
			break
		}
		if err == bufio.ErrBufferFull {
			var overflow bool
			content, overflow = appendUpTo(content, frag, maxBytes+1)
			if overflow {
				if discard {
					if derr := discardRestOfLine(br); derr != nil {
						return nil, recordReadError, derr
					}
				}
				return nil, recordTooLong, nil
			}
			continue
		}
		if err == io.EOF {
			// frag is the partial remainder of the final line without '\n'.
			if len(frag) == 0 && len(content) == 0 {
				return nil, recordEOF, nil
			}
			var overflow bool
			content, overflow = appendUpTo(content, frag, maxBytes+1)
			if overflow || len(content) > maxBytes {
				return nil, recordTooLong, nil
			}
			break
		}
		return nil, recordReadError, err
	}

	if terminatedByNewline && len(content) > 0 && content[len(content)-1] == '\r' {
		content = content[:len(content)-1]
	}
	if len(content) > maxBytes {
		return nil, recordTooLong, nil
	}
	return content, recordOK, nil
}

// appendUpTo appends src to dst, keeping at most limit total bytes, and
// reports whether any of src was dropped because dst reached the limit.
func appendUpTo(dst, src []byte, limit int) ([]byte, bool) {
	room := limit - len(dst)
	if len(src) <= room {
		return append(dst, src...), false
	}
	return append(dst, src[:room]...), true
}

// discardRestOfLine consumes the rest of the current line from br using the
// reader's bounded buffer, so an overlong record never requires unbounded
// memory.
func discardRestOfLine(br *bufio.Reader) error {
	for {
		_, err := br.ReadSlice('\n')
		if err == nil {
			return nil
		}
		if err == bufio.ErrBufferFull {
			continue
		}
		if err == io.EOF {
			return nil
		}
		return err
	}
}

func isBlank(b []byte) bool {
	return len(bytes.TrimSpace(b)) == 0
}

// decodeSingleJSON decodes exactly one JSON value from record and rejects any
// trailing content, including a second JSON value or trailing garbage.
func decodeSingleJSON(record []byte, value *interface{}) error {
	dec := json.NewDecoder(bytes.NewReader(record))
	if err := dec.Decode(value); err != nil {
		return err
	}
	var extra interface{}
	if err := dec.Decode(&extra); err == io.EOF {
		return nil
	} else if err == nil {
		return fmt.Errorf("multiple JSON values on one line")
	} else {
		return fmt.Errorf("trailing data after JSON value: %v", err)
	}
}
