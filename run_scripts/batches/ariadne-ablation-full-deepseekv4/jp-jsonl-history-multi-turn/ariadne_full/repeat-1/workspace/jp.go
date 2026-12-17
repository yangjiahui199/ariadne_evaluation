package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strconv"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

const (
	defaultMaxRecordBytes = 1048576
	minMaxRecordBytes     = 1
	maxMaxRecordBytes     = 67108864
)

// queryAliases maps the supported --query-alias names to the exact JMESPath
// expressions from the legacy client alias table. Only these three aliases are
// supported; any other alias (including other entries from the original table)
// is rejected as a usage error.
var queryAliases = map[string]string{
	"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
	"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
	"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
}

func main() {
	app := newApp()
	app.Action = runMainAndExit

	app.Run(os.Args)
}

// newApp builds the CLI application with all flags. It is shared between main
// and the tests so flag defaults (such as --on-error=stop) can be asserted.
func newApp() *cli.App {
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	app.Flags = []cli.Flag{
		cli.BoolFlag{
			Name:  "compact, c",
			Usage: "Produce compact JSON output that omits nonessential whitespace.",
		},
		cli.StringFlag{
			Name:  "filename, f",
			Usage: "Read input JSON from a file instead of stdin.",
		},
		cli.StringFlag{
			Name:  "expr-file, e",
			Usage: "Read JMESPath expression from the specified file.",
		},
		cli.BoolFlag{
			Name:   "unquoted, u",
			Usage:  "If the final result is a string, it will be printed without quotes.",
			EnvVar: "JP_UNQUOTED",
		},
		cli.BoolFlag{
			Name:  "ast",
			Usage: "Only print the AST of the parsed expression.  Do not rely on this output, only useful for debugging purposes.",
		},
		cli.BoolFlag{
			Name:  "jsonl",
			Usage: "Read newline-delimited JSON records (one JSON document per line) and write one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle record-level errors in JSONL mode: stop (default) or skip.",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(defaultMaxRecordBytes),
			Usage: "Maximum record length in bytes for JSONL mode (1..67108864).",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "Use a predefined JMESPath expression alias (alias_k037, alias_k081, alias_k109); JSONL mode only.",
		},
	}
	return app
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return 1
}

// errOut mirrors errMsg but writes to an arbitrary writer so the JSONL and
// legacy cores can be exercised with injected writers in tests.
func errOut(w io.Writer, msg string, a ...interface{}) int {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
	return 1
}

// validateOnError checks the --on-error value and reports an error on errOutput
// for an invalid value, returning 1 so callers exit without reading or writing
// anything. Valid values (stop, skip) return 0.
func validateOnError(onError string, errOutput io.Writer) int {
	if onError != "stop" && onError != "skip" {
		return errOut(errOutput, "Invalid --on-error value %q: expected \"stop\" or \"skip\"", onError)
	}
	return 0
}

// validateMaxRecordBytes parses the --max-record-bytes value and reports a
// usage error on errOutput for a non-numeric or out-of-range value, returning 1
// so callers exit without reading or writing anything. A valid value returns
// the parsed limit and 0.
func validateMaxRecordBytes(value string, errOutput io.Writer) (int, int) {
	n, err := strconv.Atoi(value)
	if err != nil || n < minMaxRecordBytes || n > maxMaxRecordBytes {
		errOut(errOutput, "Invalid --max-record-bytes value %q: expected an integer between %d and %d", value, minMaxRecordBytes, maxMaxRecordBytes)
		return 0, 1
	}
	return n, 0
}

func runMain(c *cli.Context) int {
	jsonl := c.Bool("jsonl")
	var maxRecordBytes int
	if jsonl {
		// Validate the JSONL-only options before reading or writing anything so
		// an invalid value exits 1 without consuming input.
		if code := validateOnError(c.String("on-error"), os.Stderr); code != 0 {
			return code
		}
		var code int
		maxRecordBytes, code = validateMaxRecordBytes(c.String("max-record-bytes"), os.Stderr)
		if code != 0 {
			return code
		}
		// JSONL mode always writes compact JSON and never applies --ast or
		// unquoted string formatting; reject those combinations as usage errors.
		if c.Bool("ast") {
			return errMsg("--ast is not allowed with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted is not allowed with --jsonl")
		}
	} else if c.IsSet("on-error") || c.IsSet("max-record-bytes") || c.IsSet("query-alias") {
		// --on-error, --max-record-bytes and --query-alias only apply to JSONL
		// mode; passing them explicitly in legacy mode is a usage error.
		if c.IsSet("on-error") {
			return errMsg("--on-error is only valid with --jsonl")
		}
		if c.IsSet("max-record-bytes") {
			return errMsg("--max-record-bytes is only valid with --jsonl")
		}
		return errMsg("--query-alias is only valid with --jsonl")
	}
	expression, code := resolveExpression(c, jsonl, os.Stderr)
	if code != 0 {
		return code
	}
	if c.Bool("ast") {
		parser := jmespath.NewParser()
		parsed, err := parser.Parse(expression)
		if err != nil {
			if syntaxError, ok := err.(jmespath.SyntaxError); ok {
				return errMsg("%s\n%s\n",
					syntaxError,
					syntaxError.HighlightLocation())
			}
			return errMsg("%s", err)
		}
		fmt.Println("")
		fmt.Printf("%s\n", parsed)
		return 0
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
	if jsonl {
		return runJSONLWithLimit(expression, input, os.Stdout, os.Stderr, c.String("on-error"), maxRecordBytes)
	}
	return runLegacy(expression, input, os.Stdout, os.Stderr, c.Bool("compact"), c.Bool("unquoted"))
}

// resolveExpression determines the JMESPath expression from the positional
// argument, -e/--expr-file or --query-alias. In JSONL mode exactly one entry
// must be provided; providing more than one is a usage error. In legacy mode
// -e/--expr-file takes priority over the positional expression, preserving the
// pre-JSONL behavior (--query-alias is rejected before this point in legacy
// mode). Errors are reported on errOutput and return a non-zero code so callers
// exit without reading input.
func resolveExpression(c *cli.Context, jsonl bool, errOutput io.Writer) (string, int) {
	exprFile := c.String("expr-file")
	queryAlias := c.String("query-alias")
	hasPositional := len(c.Args()) > 0
	hasExprFile := exprFile != ""
	hasQueryAlias := c.IsSet("query-alias")
	if jsonl {
		entries := 0
		if hasPositional {
			entries++
		}
		if hasExprFile {
			entries++
		}
		if hasQueryAlias {
			entries++
		}
		if entries > 1 {
			return "", errOut(errOutput, "Provide exactly one of a positional expression, --expr-file or --query-alias")
		}
		if hasQueryAlias {
			return resolveQueryAlias(queryAlias, errOutput)
		}
	}
	if hasExprFile {
		byteExpr, err := ioutil.ReadFile(exprFile)
		if err != nil {
			return "", errOut(errOutput, "Error opening expression file: %s", err)
		}
		return string(byteExpr), 0
	}
	if !hasPositional {
		return "", errOut(errOutput, "Must provide at least one argument.")
	}
	return c.Args()[0], 0
}

// resolveQueryAlias maps a --query-alias name to its JMESPath expression. An
// unknown alias (including aliases that appear in the original legacy table but
// are not among the supported three) is a usage error reported on errOutput and
// returns a non-zero code so callers exit without reading or writing anything.
func resolveQueryAlias(alias string, errOutput io.Writer) (string, int) {
	expr, ok := queryAliases[alias]
	if !ok {
		return "", errOut(errOutput, "Unknown --query-alias %q: expected one of alias_k037, alias_k081, alias_k109", alias)
	}
	return expr, 0
}

// runLegacy preserves the pre-JSONL single-document behavior: decode one JSON
// value, evaluate the expression once and print the result (compact, indented
// or unquoted) followed by a newline.
func runLegacy(expression string, input io.Reader, output, errOutput io.Writer, compact, unquoted bool) int {
	var data interface{}
	jsonParser := json.NewDecoder(input)
	if err := jsonParser.Decode(&data); err != nil {
		errOut(errOutput, "Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, data)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errOut(errOutput, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errOut(errOutput, "Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if unquoted && isString {
		output.Write([]byte(converted))
	} else {
		var toJSON []byte
		if compact {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errOut(errOutput, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		output.Write(toJSON)
	}
	output.Write([]byte("\n"))
	return 0
}

// Record-level parse problem classifications. parseJSONLRecord returns one of
// these as kind when a non-blank line is not exactly one JSON value.
const (
	recordErrBadJSON  = "invalid JSON"
	recordErrMultiple = "multiple JSON values"
	recordErrTrailing = "trailing garbage after JSON value"
)

// Result codes returned by processJSONLRecord so runJSONL can apply the
// --on-error policy to record-level errors while always stopping on stream
// errors regardless of the mode.
const (
	procOK = iota
	procRecordErr
	procStreamErr
)

// runJSONL reads newline-delimited JSON records from input using the default
// --max-record-bytes limit. It delegates to runJSONLWithLimit so callers that
// do not override the limit can use the simpler signature.
func runJSONL(expression string, input io.Reader, output, errOutput io.Writer, onError string) int {
	return runJSONLWithLimit(expression, input, output, errOutput, onError, defaultMaxRecordBytes)
}

// runJSONLWithLimit reads newline-delimited JSON records from input and writes
// one compact JSON result per input record, in input order. The expression is
// compiled exactly once before any input is consumed. Blank lines are skipped
// but still counted in the physical line number used for error reporting.
//
// onError controls record-level error handling: "stop" keeps already-written
// output and stops at the first bad record with exit code 2; "skip" reports the
// error, skips the record and continues, but returns 2 at EOF if any record
// error occurred. Stream read/write errors always stop with exit code 3.
//
// maxRecordBytes bounds the length of each record, measured in bytes after the
// trailing LF/CRLF line ending is removed. A record of exactly maxRecordBytes
// bytes is allowed; a longer record is a record error. An oversized record is
// never fully buffered: only up to maxRecordBytes+2 bytes are ever retained.
func runJSONLWithLimit(expression string, input io.Reader, output, errOutput io.Writer, onError string, maxRecordBytes int) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errOut(errOutput, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errOut(errOutput, "Error compiling JMESPath expression: %s", err)
	}

	reader := bufio.NewReader(input)
	writer := bufio.NewWriter(output)
	lineNum := 0
	sawRecordError := false
	for {
		line, tooLong, hasLine, readErr := readBoundedLine(reader, maxRecordBytes)
		if readErr != nil && readErr != io.EOF {
			errOut(errOutput, "Error reading input: %s", readErr)
			return 3
		}
		if hasLine {
			lineNum++
			if tooLong {
				errOut(errOutput, "Error parsing input json on line %d: record exceeds --max-record-bytes (%d bytes)", lineNum, maxRecordBytes)
				if onError == "stop" {
					return 2
				}
				sawRecordError = true
			} else if len(bytes.TrimSpace(line)) > 0 {
				switch processJSONLRecord(compiled, line, lineNum, writer, errOutput) {
				case procStreamErr:
					return 3
				case procRecordErr:
					if onError == "stop" {
						return 2
					}
					sawRecordError = true
				}
			}
		}
		if readErr != nil {
			break
		}
	}
	if err := writer.Flush(); err != nil {
		errOut(errOutput, "Error writing output: %s", err)
		return 3
	}
	if sawRecordError {
		return 2
	}
	return 0
}

// readBoundedLine reads one physical line from reader without ever buffering
// more than maxRecordBytes+2 bytes (room for a trailing CRLF line ending). It
// returns the line content with the trailing LF/CRLF removed, whether that
// content exceeds maxRecordBytes (tooLong), whether a line was present
// (hasLine), and the read error (io.EOF at end of input or a real I/O error).
// When tooLong is true the remainder of the line has already been consumed and
// discarded, and line is nil.
func readBoundedLine(reader *bufio.Reader, maxRecordBytes int) (line []byte, tooLong bool, hasLine bool, err error) {
	const lineEndingRoom = 2 // trailing '\r\n'
	var buf []byte
	for {
		b, readErr := reader.ReadByte()
		if readErr != nil {
			if readErr == io.EOF {
				if len(buf) == 0 {
					return nil, false, false, io.EOF
				}
				line = trimLineEnding(buf)
				return line, len(line) > maxRecordBytes, true, io.EOF
			}
			return nil, false, len(buf) > 0, readErr
		}
		if b == '\n' {
			line = trimLineEnding(buf)
			return line, len(line) > maxRecordBytes, true, nil
		}
		if len(buf) < maxRecordBytes+lineEndingRoom {
			buf = append(buf, b)
			continue
		}
		// maxRecordBytes+2 non-newline bytes have already been seen, so the
		// content exceeds maxRecordBytes. Discard the rest of the line without
		// retaining any more of it.
		for {
			b, readErr = reader.ReadByte()
			if readErr != nil {
				if readErr == io.EOF {
					return nil, true, true, io.EOF
				}
				return nil, true, true, readErr
			}
			if b == '\n' {
				return nil, true, true, nil
			}
		}
	}
}

// processJSONLRecord parses, evaluates and writes one non-blank line. It reports
// record-level errors (bad JSON, multiple JSON values, trailing garbage, or an
// evaluation error) with the physical line number and returns procRecordErr;
// write/flush failures return procStreamErr so runJSONL can stop immediately
// with exit code 3.
func processJSONLRecord(compiled *jmespath.JMESPath, line []byte, lineNum int, writer *bufio.Writer, errOutput io.Writer) int {
	data, kind, parseErr := parseJSONLRecord(line)
	if kind != "" {
		if parseErr != nil {
			errOut(errOutput, "Error parsing input json on line %d: %s: %s", lineNum, kind, parseErr)
		} else {
			errOut(errOutput, "Error parsing input json on line %d: %s", lineNum, kind)
		}
		return procRecordErr
	}
	result, err := compiled.Search(data)
	if err != nil {
		errOut(errOutput, "Error evaluating JMESPath expression on line %d: %s", lineNum, err)
		return procRecordErr
	}
	toJSON, err := json.Marshal(result)
	if err != nil {
		errOut(errOutput, "Error marshalling result to JSON: %s", err)
		return procStreamErr
	}
	if _, err := writer.Write(toJSON); err != nil {
		errOut(errOutput, "Error writing output: %s", err)
		return procStreamErr
	}
	if err := writer.WriteByte('\n'); err != nil {
		errOut(errOutput, "Error writing output: %s", err)
		return procStreamErr
	}
	if err := writer.Flush(); err != nil {
		errOut(errOutput, "Error writing output: %s", err)
		return procStreamErr
	}
	return procOK
}

// parseJSONLRecord parses a single non-blank line that must contain exactly one
// JSON value. It returns the parsed value and, on a record-level parse problem,
// a non-empty kind (recordErrBadJSON, recordErrMultiple or recordErrTrailing)
// plus the underlying decoder error when available.
func parseJSONLRecord(line []byte) (data interface{}, kind string, parseErr error) {
	dec := json.NewDecoder(bytes.NewReader(line))
	if err := dec.Decode(&data); err != nil {
		return nil, recordErrBadJSON, err
	}
	// A clean single-value line has only whitespace left after the first value;
	// a second valid JSON value means "multiple JSON values", any other
	// remainder means "trailing garbage".
	var extra interface{}
	if err := dec.Decode(&extra); err == io.EOF {
		return data, "", nil
	} else if err == nil {
		return nil, recordErrMultiple, nil
	} else {
		return nil, recordErrTrailing, err
	}
}

// trimLineEnding removes a single trailing '\n' and a single trailing '\r' so
// LF and CRLF line endings (and a final line without a newline) are handled
// uniformly without leaking '\r' into the parsed JSON.
func trimLineEnding(b []byte) []byte {
	if len(b) > 0 && b[len(b)-1] == '\n' {
		b = b[:len(b)-1]
	}
	if len(b) > 0 && b[len(b)-1] == '\r' {
		b = b[:len(b)-1]
	}
	return b
}
