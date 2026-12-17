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
	jsonlDefaultMaxRecordBytes = 10485776
	jsonlMaxRecordBytesLimit   = 67108864
	jsonlReadBufferSize        = 64 * 1024
)

// jsonlConfig carries the runtime settings for a --jsonl query.
type jsonlConfig struct {
	expression     string
	onError        string // "stop" or "skip"
	maxRecordBytes int
}

// validateJSONLOptions performs the --jsonl-specific option validation that must
// run before the expression is read. When it returns ok == true, code is the
// process exit code and runMain must return it immediately.
func validateJSONLOptions(c *cli.Context) (code int, ok bool) {
	if !c.Bool("jsonl") {
		if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
			return errMsg("--on-error and --max-record-bytes can only be used with --jsonl."), true
		}
		return 0, false
	}

	if onErr := c.String("on-error"); onErr != "stop" && onErr != "skip" {
		return errMsg("Invalid value for --on-error: %q (must be 'stop' or 'skip').", onErr), true
	}
	if maxBytes := c.Int("max-record-bytes"); maxBytes < 1 || maxBytes > jsonlMaxRecordBytesLimit {
		return errMsg("Invalid value for --max-record-bytes: %d (must be between 1 and %d).", maxBytes, jsonlMaxRecordBytesLimit), true
	}
	if c.Bool("ast") {
		return errMsg("--jsonl cannot be combined with --ast."), true
	}
	if c.Bool("unquoted") {
		return errMsg("--jsonl cannot be combined with --unquoted."), true
	}
	return 0, false
}

// runJSONL opens the configured input (stdin or -f/--filename) and delegates to
// runJSONLStream. It is only reached after validateJSONLOptions has accepted the
// options and the expression has been read.
func runJSONL(c *cli.Context, expression string) int {
	cfg := jsonlConfig{
		expression:     expression,
		onError:        c.String("on-error"),
		maxRecordBytes: c.Int("max-record-bytes"),
	}

	var input io.Reader = os.Stdin
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		input = f
	}

	return runJSONLStream(input, os.Stdout, os.Stderr, cfg)
}

// runJSONLStream evaluates a single compiled JMESPath expression against a
// stream of newline-delimited JSON records. It writes compact JSON results to
// output as soon as each record is processed (before EOF) and reports bad
// records to errOut. The returned int is the process exit code.
func runJSONLStream(input io.Reader, output, errOut io.Writer, cfg jsonlConfig) int {
	compiled, err := jmespath.Compile(cfg.expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			fmt.Fprintf(errOut, "%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
		} else {
			fmt.Fprintf(errOut, "%s\n", err)
		}
		return 1
	}

	reader := bufio.NewReaderSize(input, jsonlReadBufferSize)
	lineNo := 0
	hadBadLine := false

	for {
		lineNo++
		line, tooLong, err := readJSONLRecord(reader, cfg.maxRecordBytes)
		if err == io.EOF {
			break
		}
		if err != nil {
			fmt.Fprintf(errOut, "jsonl: line %d: stream read error: %v\n", lineNo, err)
			return 3
		}
		if tooLong {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: too long: record exceeds %d bytes\n", lineNo, cfg.maxRecordBytes)
			if cfg.onError == "stop" {
				return 2
			}
			continue
		}
		if isJSONLWhitespace(line) {
			continue
		}

		var value interface{}
		if err := json.Unmarshal(line, &value); err != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: invalid JSON: %v\n", lineNo, err)
			if cfg.onError == "stop" {
				return 2
			}
			continue
		}

		result, evalErr := compiled.Search(value)
		if evalErr != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "line %d: evaluation error: %v\n", lineNo, evalErr)
			if cfg.onError == "stop" {
				return 2
			}
			continue
		}

		out, marshalErr := json.Marshal(result)
		if marshalErr != nil {
			fmt.Fprintf(errOut, "jsonl: line %d: serialization error: %v\n", lineNo, marshalErr)
			return 3
		}
		if _, werr := output.Write(out); werr != nil {
			fmt.Fprintf(errOut, "jsonl: output write error: %v\n", werr)
			return 3
		}
		if _, werr := output.Write([]byte("\n")); werr != nil {
			fmt.Fprintf(errOut, "jsonl: output write error: %v\n", werr)
			return 3
		}
	}

	if hadBadLine {
		return 2
	}
	return 0
}

// readJSONLRecord reads a single physical record (line) from r. The returned
// line excludes the LF or CRLF terminator. It enforces maxBytes with bounded
// memory: once a record exceeds maxBytes it is flagged tooLong and the rest of
// the line is discarded without accumulating it. io.EOF is returned only when
// there is no more input and no partial final record.
func readJSONLRecord(r *bufio.Reader, maxBytes int) (line []byte, tooLong bool, err error) {
	var content []byte
	for {
		chunk, err := r.ReadSlice('\n')
		switch {
		case err == nil:
			// chunk ends with '\n', possibly preceded by a '\r'.
			c := chunk[:len(chunk)-1]
			if len(c) > 0 && c[len(c)-1] == '\r' {
				c = c[:len(c)-1]
			}
			if !tooLong {
				content = append(content, c...)
				if len(content) > maxBytes {
					tooLong = true
				}
			}
			return content, tooLong, nil

		case err == bufio.ErrBufferFull:
			if !tooLong {
				if len(content)+len(chunk) > maxBytes {
					tooLong = true
				} else {
					content = append(content, chunk...)
				}
			}
			continue

		case err == io.EOF:
			if !tooLong {
				content = append(content, chunk...)
				if len(content) > maxBytes {
					tooLong = true
				}
			}
			if len(content) == 0 {
				return nil, false, io.EOF
			}
			return content, tooLong, nil

		default:
			return nil, tooLong, err
		}
	}
}

// isJSONLWhitespace reports whether data contains only JSON whitespace
// characters. Empty records are treated as whitespace and skipped.
func isJSONLWhitespace(data []byte) bool {
	for _, b := range data {
		switch b {
		case ' ', '\t', '\r':
			continue
		default:
			return false
		}
	}
	return true
}
