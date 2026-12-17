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
	"strconv"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const (
	// defaultMaxRecordBytes is the default --max-record-bytes value. It is the
	// exact value from the user requirement and must not be normalized.
	defaultMaxRecordBytes = 10485776
	minMaxRecordBytes     = 1
	maxMaxRecordBytes     = 67108864
)

// jsonlOptions holds the validated --jsonl specific options.
type jsonlOptions struct {
	onError  string
	maxBytes int
}

// jsonlErrorCategory is the fixed category string used in per-record
// diagnostics written to stderr.
type jsonlErrorCategory string

const (
	jsonlCategoryParse    jsonlErrorCategory = "parse error"
	jsonlCategoryTooLong  jsonlErrorCategory = "record too long"
	jsonlCategoryEval     jsonlErrorCategory = "evaluation error"
)

// validateJSONLMode validates the --jsonl specific options and returns them in
// normalized form. Any conflict or invalid value produces an error, which the
// caller reports with exit code 1.
func validateJSONLMode(ast, unquoted bool, onError, maxRecordBytes string) (jsonlOptions, error) {
	if ast {
		return jsonlOptions{}, errors.New("--ast cannot be used with --jsonl")
	}
	if unquoted {
		return jsonlOptions{}, errors.New("--unquoted cannot be used with --jsonl")
	}
	if onError != "stop" && onError != "skip" {
		return jsonlOptions{}, fmt.Errorf("invalid --on-error value %q: must be \"stop\" or \"skip\"", onError)
	}
	maxBytes, err := strconv.Atoi(maxRecordBytes)
	if err != nil || maxBytes < minMaxRecordBytes || maxBytes > maxMaxRecordBytes {
		return jsonlOptions{}, fmt.Errorf("invalid --max-record-bytes value %q: must be an integer between %d and %d", maxRecordBytes, minMaxRecordBytes, maxMaxRecordBytes)
	}
	return jsonlOptions{onError: onError, maxBytes: maxBytes}, nil
}

// readJSONLExpression returns the JMESPath expression for --jsonl mode, reading
// it from --expr-file when set and otherwise from the first positional argument.
func readJSONLExpression(c *cli.Context) (string, error) {
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return "", fmt.Errorf("Error opening expression file: %s", err)
		}
		return string(byteExpr), nil
	}
	if len(c.Args()) == 0 {
		return "", errors.New("Must provide at least one argument.")
	}
	return c.Args()[0], nil
}

// runJSONL is the --jsonl mode entry point dispatched from runMain.
func runJSONL(c *cli.Context) int {
	opts, err := validateJSONLMode(c.Bool("ast"), c.Bool("unquoted"), c.String("on-error"), c.String("max-record-bytes"))
	if err != nil {
		return errMsg("%s", err)
	}

	expression, err := readJSONLExpression(c)
	if err != nil {
		return errMsg("%s", err)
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

	var in io.Reader = os.Stdin
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	}

	return streamJSONL(in, os.Stdout, os.Stderr, compiled, opts.onError, opts.maxBytes)
}

// streamJSONL processes a JSON Lines input stream. It reads one physical line
// at a time (never buffering the whole input), evaluates the already-compiled
// expression, and writes one compact JSON result per successful record.
//
// Exit codes: 0 no errors (including empty input), 2 at least one bad record,
// 3 a stream read, serialization, or output write failure.
func streamJSONL(in io.Reader, out io.Writer, errW io.Writer, compiled *jmespath.JMESPath, onError string, maxBytes int) int {
	r := bufio.NewReader(in)
	hadBadRecord := false

	for lineNo := 1; ; lineNo++ {
		line, tooLong, err := readJSONLLine(r, maxBytes)
		if err == io.EOF {
			break
		}
		if err != nil {
			fmt.Fprintf(errW, "jsonl: error reading input: %s\n", err)
			return 3
		}

		if tooLong {
			// Length is checked before blank-line detection: an over-long line
			// is a bad record even if it consists only of whitespace.
			writeJSONLDiagnostic(errW, lineNo, jsonlCategoryTooLong, fmt.Sprintf("record exceeds %d bytes", maxBytes))
			hadBadRecord = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		// A blank line within the length limit is skipped without output.
		if len(bytes.TrimSpace(line)) == 0 {
			continue
		}

		input, err := parseJSONLLine(line)
		if err != nil {
			writeJSONLDiagnostic(errW, lineNo, jsonlCategoryParse, err.Error())
			hadBadRecord = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		result, err := compiled.Search(input)
		if err != nil {
			writeJSONLDiagnostic(errW, lineNo, jsonlCategoryEval, err.Error())
			hadBadRecord = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		data, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errW, "jsonl: error marshalling result: %s\n", err)
			return 3
		}
		if _, err := out.Write(append(data, '\n')); err != nil {
			fmt.Fprintf(errW, "jsonl: error writing output: %s\n", err)
			return 3
		}
	}

	if hadBadRecord {
		return 2
	}
	return 0
}

// writeJSONLDiagnostic writes a per-record diagnostic to stderr, including the
// physical line number (1-based) and an error category.
func writeJSONLDiagnostic(errW io.Writer, lineNo int, category jsonlErrorCategory, detail string) {
	fmt.Fprintf(errW, "jsonl: line %d: %s: %s\n", lineNo, category, detail)
}

// readJSONLLine reads a single physical line from r. The returned line has its
// terminator removed: an LF terminator is dropped, and a CRLF terminator has
// both '\r' and '\n' dropped. A final line without any newline is returned
// as-is. tooLong reports a line whose content (excluding the LF or CRLF
// terminator) exceeds maxBytes; the rest of such a line is consumed with
// bounded memory. A clean end of input returns io.EOF.
func readJSONLLine(r *bufio.Reader, maxBytes int) (line []byte, tooLong bool, err error) {
	var buf []byte
	for {
		chunk, rerr := r.ReadSlice('\n')
		switch rerr {
		case nil:
			// Found the LF terminator.
			buf = append(buf, chunk[:len(chunk)-1]...)
			if n := len(buf); n > 0 && buf[n-1] == '\r' {
				buf = buf[:n-1]
			}
			if len(buf) > maxBytes {
				return nil, true, nil
			}
			return buf, false, nil
		case bufio.ErrBufferFull:
			if len(buf)+len(chunk) <= maxBytes+1 {
				buf = append(buf, chunk...)
				continue
			}
			// We have maxBytes+1 bytes without seeing a newline. The final byte
			// may be a CRLF '\r', so one more byte decides whether the record is
			// exactly maxBytes (valid) or over the limit.
			buf = append(buf, chunk[:maxBytes+1-len(buf)]...)
			b, berr := r.ReadByte()
			if buf[maxBytes] == '\r' && berr == nil && b == '\n' {
				return buf[:maxBytes], false, nil
			}
			if berr == io.EOF {
				return nil, true, nil
			}
			if berr != nil {
				return nil, false, berr
			}
			if b == '\n' {
				return nil, true, nil
			}
			if err := discardJSONLLine(r); err != nil {
				return nil, false, err
			}
			return nil, true, nil
		case io.EOF:
			if len(chunk) == 0 {
				return nil, false, io.EOF
			}
			// Final line without a newline: no CRLF terminator to strip.
			buf = append(buf, chunk...)
			if len(buf) > maxBytes {
				return nil, true, nil
			}
			return buf, false, nil
		default:
			return nil, false, rerr
		}
	}
}

// discardJSONLLine consumes the remainder of the current line through the next
// LF (or EOF) using bounded memory, returning any non-EOF read error.
func discardJSONLLine(r *bufio.Reader) error {
	for {
		_, err := r.ReadSlice('\n')
		if err == bufio.ErrBufferFull {
			continue
		}
		if err == io.EOF {
			return nil
		}
		return err
	}
}

// parseJSONLLine parses exactly one JSON value from line. It returns an error
// if the line is not valid JSON or if there is trailing content after the first
// value (a second value or garbage).
func parseJSONLLine(line []byte) (interface{}, error) {
	dec := json.NewDecoder(bytes.NewReader(line))
	var v interface{}
	if err := dec.Decode(&v); err != nil {
		return nil, err
	}
	var extra interface{}
	if err := dec.Decode(&extra); err != io.EOF {
		if err == nil {
			return nil, errors.New("multiple JSON values on one line")
		}
		return nil, err
	}
	return v, nil
}
