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
	minMaxRecordBytes     = 1
	maxMaxRecordBytes     = 67108864
)

// jsonlConfig holds the resolved options for the --jsonl execution mode.
type jsonlConfig struct {
	expression     string
	filename       string
	onError        string // "stop" or "skip"
	maxRecordBytes int
}

// runJSONL is the --jsonl entry point. It resolves and validates options,
// opens the input stream, then delegates to runJSONLStream.
func runJSONL(c *cli.Context) int {
	cfg, code := resolveJSONLConfig(c)
	if code != 0 {
		return code
	}

	var in io.Reader
	if cfg.filename != "" {
		f, err := os.Open(cfg.filename)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}

	return runJSONLStream(cfg, in, os.Stdout, os.Stderr)
}

// resolveJSONLConfig reads and validates --jsonl mode options. A non-zero
// returned code is the process exit code for an invalid option or an
// expression that could not be read.
func resolveJSONLConfig(c *cli.Context) (jsonlConfig, int) {
	cfg := jsonlConfig{}

	if c.Bool("ast") {
		return cfg, errMsg("--jsonl cannot be combined with --ast")
	}
	if c.Bool("unquoted") {
		return cfg, errMsg("--jsonl cannot be combined with --unquoted")
	}

	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return cfg, errMsg("Error opening expression file: %s", err)
		}
		cfg.expression = string(byteExpr)
	} else {
		if len(c.Args()) == 0 {
			return cfg, errMsg("Must provide at least one argument.")
		}
		cfg.expression = c.Args()[0]
	}

	cfg.onError = c.String("on-error")
	if cfg.onError != "stop" && cfg.onError != "skip" {
		return cfg, errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", cfg.onError)
	}

	cfg.maxRecordBytes = c.Int("max-record-bytes")
	if cfg.maxRecordBytes < minMaxRecordBytes || cfg.maxRecordBytes > maxMaxRecordBytes {
		return cfg, errMsg("Invalid value for --max-record-bytes: %d (must be between %d and %d)", cfg.maxRecordBytes, minMaxRecordBytes, maxMaxRecordBytes)
	}

	cfg.filename = c.String("filename")

	return cfg, 0
}

// runJSONLStream evaluates cfg.expression against each line of in, writing one
// compact JSON result per successful record to out. Diagnostics are written to
// errOut. It returns the process exit code.
func runJSONLStream(cfg jsonlConfig, in io.Reader, out, errOut io.Writer) int {
	compiled, err := jmespath.Compile(cfg.expression)
	if err != nil {
		return expressionError(errOut, err)
	}

	br := bufio.NewReader(in)
	hadBadLine := false
	for lineNum := 1; ; lineNum++ {
		record, overLong, err := readRecordLine(br, cfg.maxRecordBytes)
		if err != nil && err != io.EOF {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 3
		}
		eof := err == io.EOF

		if overLong {
			hadBadLine = true
			fmt.Fprintf(errOut, "jsonl: line %d: record too long (exceeds %d bytes)\n", lineNum, cfg.maxRecordBytes)
			if cfg.onError == "stop" || eof {
				break
			}
			continue
		}

		if eof && len(record) == 0 {
			break
		}

		if isBlankLine(record) {
			if eof {
				break
			}
			continue
		}

		var input interface{}
		if perr := decodeRecord(record, &input); perr != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "jsonl: line %d: parse error: %s\n", lineNum, perr)
			if cfg.onError == "stop" || eof {
				break
			}
			continue
		}

		result, serr := compiled.Search(input)
		if serr != nil {
			hadBadLine = true
			fmt.Fprintf(errOut, "jsonl: line %d: evaluation error: %s\n", lineNum, serr)
			if cfg.onError == "stop" || eof {
				break
			}
			continue
		}

		outBytes, merr := json.Marshal(result)
		if merr != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", merr)
			return 3
		}
		if werr := writeLine(out, outBytes); werr != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", werr)
			return 3
		}

		if eof {
			break
		}
	}

	if hadBadLine {
		return 2
	}
	return 0
}

// readRecordLine reads one physical line from br and strips its terminator (a
// trailing LF, or CRLF). It enforces maxBytes using bounded memory: once a line
// grows past the limit the rest of the line is discarded and overLong is true.
//
// The returned error is nil when the line ended with a newline, io.EOF when
// EOF was reached after the final (possibly unterminated) line, or a read
// error.
func readRecordLine(br *bufio.Reader, maxBytes int) (record []byte, overLong bool, err error) {
	var line []byte
	for {
		frag, e := br.ReadSlice('\n')
		if e == bufio.ErrBufferFull {
			line = append(line, frag...)
			if len(line) > maxBytes {
				return nil, true, discardRestOfLine(br)
			}
			continue
		}
		if e != nil && e != io.EOF {
			return nil, false, e
		}
		line = append(line, frag...)
		line = stripLineTerminator(line)
		if len(line) > maxBytes {
			return nil, true, e
		}
		if e == io.EOF {
			return line, false, io.EOF
		}
		return line, false, nil
	}
}

// discardRestOfLine consumes the remainder of the current line without
// retaining it, so memory stays bounded when an over-long record is skipped.
// It returns nil when a newline was found, io.EOF at end of input, or a read
// error.
func discardRestOfLine(br *bufio.Reader) error {
	for {
		_, e := br.ReadSlice('\n')
		if e == bufio.ErrBufferFull {
			continue
		}
		return e
	}
}

// stripLineTerminator removes a single trailing LF and, when present, the CR
// that immediately precedes it (CRLF).
func stripLineTerminator(line []byte) []byte {
	if n := len(line); n > 0 && line[n-1] == '\n' {
		line = line[:n-1]
		if n := len(line); n > 0 && line[n-1] == '\r' {
			line = line[:n-1]
		}
	}
	return line
}

// isBlankLine reports whether a line consists solely of JSON whitespace.
func isBlankLine(line []byte) bool {
	for _, b := range line {
		switch b {
		case ' ', '\t', '\r', '\n':
		default:
			return false
		}
	}
	return true
}

// decodeRecord parses exactly one JSON value from record and rejects any
// trailing non-whitespace data, such as a second value or garbage.
func decodeRecord(record []byte, dst *interface{}) error {
	dec := json.NewDecoder(bytes.NewReader(record))
	if err := dec.Decode(dst); err != nil {
		return err
	}
	var extra interface{}
	if err := dec.Decode(&extra); err != io.EOF {
		if err == nil {
			return fmt.Errorf("multiple JSON values on one line")
		}
		return fmt.Errorf("trailing data after JSON value: %v", err)
	}
	return nil
}

// expressionError reports a JMESPath compile failure and returns exit code 1.
func expressionError(errOut io.Writer, err error) int {
	if syntaxError, ok := err.(jmespath.SyntaxError); ok {
		fmt.Fprintf(errOut, "%s\n%s\n",
			syntaxError,
			syntaxError.HighlightLocation())
	} else {
		fmt.Fprintf(errOut, "%s\n", err)
	}
	return 1
}

// writeLine writes data followed by a newline to w.
func writeLine(w io.Writer, data []byte) error {
	buf := make([]byte, 0, len(data)+1)
	buf = append(buf, data...)
	buf = append(buf, '\n')
	_, err := w.Write(buf)
	return err
}
