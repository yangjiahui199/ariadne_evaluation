package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strings"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

const (
	defaultMaxRecordBytes = 1048576
	maxRecordBytesLimit   = 67108864
)

// queryAliases maps the supported --query-alias names to their JMESPath
// expressions, taken verbatim from the legacy client query alias table.
var queryAliases = map[string]string{
	"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
	"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
	"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
}

func main() {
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
		cli.BoolFlag{
			Name:  "jsonl",
			Usage: "Read newline-delimited JSON (one JSON value per line) and print one compact JSON result per input line, in input order.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "How to handle a record error in --jsonl mode: \"stop\" (default) stops at the first error, \"skip\" skips it and continues.",
			Value: "stop",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Usage: "Maximum size in bytes of a single JSON record in --jsonl mode (1..67108864, default 1048576).",
			Value: defaultMaxRecordBytes,
		},
		cli.StringFlag{
			Name:  "filename, f",
			Usage: "Read input JSON from a file instead of stdin.",
		},
		cli.StringFlag{
			Name:  "expr-file, e",
			Usage: "Read JMESPath expression from the specified file.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "Use a predefined query alias in --jsonl mode. Supported: alias_k037, alias_k081, alias_k109.",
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
	}
	app.Action = runMainAndExit

	if err := app.Run(os.Args); err != nil {
		os.Exit(1)
	}
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return 1
}

func runMain(c *cli.Context) int {
	aliasProvided := c.IsSet("query-alias")
	aliasName := c.String("query-alias")

	if !c.Bool("jsonl") && aliasProvided {
		return errMsg("--query-alias can only be used with --jsonl")
	}

	if c.Bool("jsonl") {
		// In --jsonl mode the expression comes from exactly one of
		// --query-alias, --expr-file, or a positional argument.
		sources := 0
		if aliasProvided {
			sources++
		}
		if c.String("expr-file") != "" {
			sources++
		}
		if len(c.Args()) > 0 {
			sources++
		}
		if sources == 0 {
			return errMsg("Must provide a --query-alias, --expr-file, or a positional expression.")
		}
		if sources > 1 {
			return errMsg("--query-alias, --expr-file, and a positional expression are mutually exclusive.")
		}
	}

	var expression string
	if aliasProvided {
		var ok bool
		expression, ok = queryAliases[aliasName]
		if !ok {
			return errMsg("Unknown --query-alias: %q", aliasName)
		}
	} else if c.String("expr-file") != "" {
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
	if !c.Bool("jsonl") {
		if c.IsSet("on-error") {
			return errMsg("--on-error can only be used with --jsonl")
		}
		if c.IsSet("max-record-bytes") {
			return errMsg("--max-record-bytes can only be used with --jsonl")
		}
	}
	if c.Bool("jsonl") {
		if c.Bool("ast") {
			return errMsg("--ast cannot be used with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted cannot be used with --jsonl")
		}
		return runJSONL(c, expression)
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
	var input interface{}
	var jsonParser *json.Decoder
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		jsonParser = json.NewDecoder(f)

	} else {
		jsonParser = json.NewDecoder(os.Stdin)
	}
	if err := jsonParser.Decode(&input); err != nil {
		errMsg("Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, input)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if c.Bool("unquoted") && isString {
		os.Stdout.WriteString(converted)
	} else {
		var toJSON []byte
		if c.Bool("compact") {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg("Error marshalling result to JSON: %s\n", err)
			return 3
		}
		os.Stdout.Write(toJSON)
	}
	os.Stdout.WriteString("\n")
	return 0
}

// runJSONL implements the --jsonl mode: it compiles the JMESPath expression
// once and applies it to each line of newline-delimited JSON input, printing
// one compact JSON result per input line in input order.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if !validOnError(onError) {
		return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", onError)
	}

	maxRecordBytes := c.Int("max-record-bytes")
	if !validMaxRecordBytes(maxRecordBytes) {
		return errMsg("Invalid value for --max-record-bytes: %d (must be between 1 and %d)", maxRecordBytes, maxRecordBytesLimit)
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

	return processJSONL(input, os.Stdout, os.Stderr, compiled, onError, maxRecordBytes)
}

// validOnError reports whether value is a legal --on-error mode.
func validOnError(value string) bool {
	return value == "stop" || value == "skip"
}

// validMaxRecordBytes reports whether n is within the allowed range for
// --max-record-bytes.
func validMaxRecordBytes(n int) bool {
	return n >= 1 && n <= maxRecordBytesLimit
}

// processJSONL reads newline-delimited JSON from r and writes the compact JSON
// result of evaluating the compiled JMESPath expression against each input
// record to w, preserving input order.  Blank lines are skipped but still
// count toward the physical line number reported on errors.  Both LF and CRLF
// line endings are supported, as is a final line without a trailing newline.
// Empty input produces no output.  Each record is written as soon as it is
// parsed so that callers can stream output while input is still open.
//
// maxBytes limits the size of a single record's content (the raw bytes
// excluding the LF or CRLF terminator).  Record errors (invalid JSON, multiple
// JSON values or trailing garbage on a line, a record exceeding maxBytes, or
// an expression evaluation error) are reported on errW with their physical
// line number.  With onError == "stop" the first record error stops
// processing; with "skip" the record is skipped and processing continues.
// Stream read/write errors always stop processing.
//
// The returned value is the process exit code: 0 on success, 2 when a record
// error occurred, and 3 on a stream read/write error.
func processJSONL(r io.Reader, w io.Writer, errW io.Writer, compiled *jmespath.JMESPath, onError string, maxBytes int) int {
	reader := bufio.NewReader(r)
	lineNum := 0
	hadRecordError := false

	// reportRecordError writes a record error to errW and reports whether
	// processing should stop.
	reportRecordError := func(format string, a ...interface{}) bool {
		fmt.Fprintf(errW, format, a...)
		fmt.Fprintln(errW)
		if onError == "stop" {
			return true
		}
		hadRecordError = true
		return false
	}

	for {
		line, tooLong, readErr := readLineLimited(reader, maxBytes)
		if readErr != nil && readErr != io.EOF {
			fmt.Fprintf(errW, "Error reading input: %s\n", readErr)
			return 3
		}
		if readErr == io.EOF && line == "" && !tooLong {
			break
		}
		lineNum++
		if tooLong {
			if reportRecordError("Error parsing input json on line %d: record exceeds max record bytes (%d)", lineNum, maxBytes) {
				return 2
			}
			if readErr == io.EOF {
				break
			}
			continue
		}
		if strings.TrimSpace(line) == "" {
			if readErr == io.EOF {
				break
			}
			continue
		}

		input, err := parseJSONLine(line)
		if err != nil {
			if reportRecordError("Error parsing input json on line %d: %s", lineNum, err) {
				return 2
			}
			continue
		}

		result, err := compiled.Search(input)
		if err != nil {
			if reportRecordError("Error evaluating JMESPath expression on line %d: %s", lineNum, err) {
				return 2
			}
			continue
		}

		toJSON, err := json.Marshal(result)
		if err != nil {
			if reportRecordError("Error marshalling result to JSON on line %d: %s", lineNum, err) {
				return 2
			}
			continue
		}

		if _, err := w.Write(toJSON); err != nil {
			fmt.Fprintf(errW, "Error writing output: %s\n", err)
			return 3
		}
		if _, err := w.Write([]byte("\n")); err != nil {
			fmt.Fprintf(errW, "Error writing output: %s\n", err)
			return 3
		}

		if readErr == io.EOF {
			break
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}

// parseJSONLine decodes a single JSON value from line, rejecting lines that
// contain more than one JSON value or trailing data after the value.
func parseJSONLine(line string) (interface{}, error) {
	dec := json.NewDecoder(strings.NewReader(line))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		return nil, err
	}
	var extra interface{}
	if err := dec.Decode(&extra); err == nil {
		return nil, fmt.Errorf("multiple JSON values on one line")
	} else if err != io.EOF {
		return nil, fmt.Errorf("trailing data after JSON value: %s", err)
	}
	return value, nil
}

// readLineLimited reads a single line from r, enforcing maxBytes on the line
// content (the raw bytes excluding the LF or CRLF terminator).  A line whose
// content is exactly maxBytes is allowed; maxBytes+1 is reported as too long.
//
// When the line fits, it is returned with the terminator stripped and tooLong
// is false.  When the line is too long, the remainder of the line is discarded
// without being accumulated and tooLong is true, so at most maxBytes+1 bytes
// are ever held in memory.  The returned err is io.EOF when the input ends, or
// another error for a stream read failure.
func readLineLimited(r *bufio.Reader, maxBytes int) (line string, tooLong bool, err error) {
	content := make([]byte, 0, 4096)
	discarding := false

	for {
		chunk, readErr := r.ReadSlice('\n')

		if discarding {
			switch readErr {
			case nil, io.EOF:
				return "", true, readErr
			case bufio.ErrBufferFull:
				continue
			default:
				return "", true, readErr
			}
		}

		// Count the content bytes in this chunk, excluding a trailing '\n'.
		n := len(chunk)
		if readErr == nil {
			n--
		}

		if len(content)+n > maxBytes+1 {
			// The record is too long. Discard the remainder of the line without
			// buffering it.
			switch readErr {
			case nil, io.EOF:
				return "", true, readErr
			case bufio.ErrBufferFull:
				discarding = true
				continue
			default:
				return "", true, readErr
			}
		}

		content = append(content, chunk[:n]...)

		switch readErr {
		case nil:
			// Strip a trailing '\r' for CRLF input.
			if len(content) > 0 && content[len(content)-1] == '\r' {
				content = content[:len(content)-1]
			}
			if len(content) > maxBytes {
				return "", true, nil
			}
			return string(content), false, nil
		case io.EOF:
			// Final line without a newline; normalize a bare trailing '\r'.
			if len(content) > 0 && content[len(content)-1] == '\r' {
				content = content[:len(content)-1]
			}
			if len(content) > maxBytes {
				return "", true, io.EOF
			}
			return string(content), false, io.EOF
		case bufio.ErrBufferFull:
			continue
		default:
			return string(content), false, readErr
		}
	}
}
