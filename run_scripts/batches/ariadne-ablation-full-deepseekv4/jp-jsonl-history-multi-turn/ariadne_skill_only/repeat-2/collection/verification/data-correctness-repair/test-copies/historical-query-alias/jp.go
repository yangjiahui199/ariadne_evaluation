package main

import (
	"bufio"
	"bytes"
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

// compile is the function used to compile a JMESPath expression into a
// reusable query object.  It is a package-level variable so tests can observe
// that the expression is compiled exactly once for the whole run.
var compile = jmespath.Compile

// Bounds for the --max-record-bytes option.  Record length is measured in raw
// bytes and excludes the LF/CRLF line terminator.
const (
	defaultMaxRecordBytes = 1048576
	minMaxRecordBytes     = 1
	maxMaxRecordBytes     = 67108864
)

// Exit codes used by the JSONL path.  Record-level errors are controlled by
// --on-error; stream read/write errors and invalid option values always stop.
const (
	exitOK     = 0
	exitErr    = 1 // usage error (e.g. invalid --on-error value) or compile failure
	exitRecord = 2 // a per-record error
	exitStream = 3 // a stream read/write error
)

// Values accepted by the --on-error flag.
const (
	onErrorStop = "stop"
	onErrorSkip = "skip"
)

// jsonlLineError classifies a per-record JSONL input failure so the caller can
// report it with a precise message and physical line number.
type jsonlLineError struct {
	kind  string
	cause error
}

func (e *jsonlLineError) Error() string {
	return e.kind
}

// Record-level input failure categories reported for a single JSONL line.
const (
	jsonlBadJSON         = "invalid JSON"
	jsonlMultipleValues  = "multiple JSON values"
	jsonlTrailingGarbage = "trailing garbage"
)

// queryAliases maps the supported --query-alias names to their JMESPath
// expressions.  Only these three aliases are supported; their values come
// character-for-character from the legacy client query alias table.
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
			Usage: "Read input as JSON Lines: one JSON value per line, emitting one compact result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "How to handle per-record errors in JSONL mode: \"stop\" (default) or \"skip\".",
			Value: onErrorStop,
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Usage: "Maximum record size in bytes for JSONL mode (default 1048576, range 1..67108864).",
			Value: defaultMaxRecordBytes,
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "Use a predefined query alias (alias_k037, alias_k081, alias_k109) in JSONL mode instead of a JMESPath expression.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func runMain(c *cli.Context) int {
	return run(c, os.Stdin, os.Stdout, os.Stderr)
}

func printErr(w io.Writer, msg string, a ...interface{}) {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
}

func errMsg(w io.Writer, msg string, a ...interface{}) int {
	printErr(w, msg, a...)
	return 1
}

func run(c *cli.Context, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	isJSONL := c.Bool("jsonl")
	hasQueryAlias := c.IsSet("query-alias")

	// JSONL mode rejects combinations that conflict with per-line JSON output.
	if isJSONL && c.Bool("ast") {
		return errMsg(stderr, "Error: --ast cannot be combined with --jsonl")
	}
	if isJSONL && c.Bool("unquoted") {
		return errMsg(stderr, "Error: --unquoted cannot be combined with --jsonl")
	}
	// Non-JSONL mode rejects JSONL-only flags when they are explicitly set.
	if !isJSONL && (c.IsSet("on-error") || c.IsSet("max-record-bytes") || hasQueryAlias) {
		return errMsg(stderr, "Error: --on-error, --max-record-bytes and --query-alias are only supported with --jsonl")
	}

	var expression string
	if hasQueryAlias {
		queryAlias := c.String("query-alias")
		if len(c.Args()) > 0 || c.String("expr-file") != "" {
			return errMsg(stderr, "Error: --query-alias cannot be combined with a positional expression or -e/--expr-file")
		}
		var ok bool
		expression, ok = queryAliases[queryAlias]
		if !ok {
			return errMsg(stderr, "Error: unknown query alias %q", queryAlias)
		}
	} else {
		var code int
		expression, code = resolveExpression(c, isJSONL, stderr)
		if code != exitOK {
			return code
		}
	}

	if isJSONL {
		return runJSONL(expression, c.String("filename"), c.String("on-error"), c.Int("max-record-bytes"), stdin, stdout, stderr)
	}
	if c.Bool("ast") {
		return printAST(expression, stdout, stderr)
	}
	return runSingle(c, expression, stdin, stdout, stderr)
}

// resolveExpression returns the JMESPath expression from either the positional
// argument or -e/--expr-file.  In JSONL mode, providing both is a usage error.
func resolveExpression(c *cli.Context, jsonl bool, stderr io.Writer) (string, int) {
	exprFile := c.String("expr-file")
	hasPositional := len(c.Args()) > 0

	if exprFile != "" {
		if jsonl && hasPositional {
			printErr(stderr, "Error: provide either a positional expression or -e/--expr-file, not both")
			return "", exitErr
		}
		data, err := ioutil.ReadFile(exprFile)
		if err != nil {
			printErr(stderr, "Error opening expression file: %s", err)
			return "", exitErr
		}
		return string(data), exitOK
	}

	if !hasPositional {
		printErr(stderr, "Must provide at least one argument.")
		return "", exitErr
	}
	return c.Args()[0], exitOK
}

func printAST(expression string, stdout io.Writer, stderr io.Writer) int {
	parser := jmespath.NewParser()
	parsed, err := parser.Parse(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "%s", err)
	}
	fmt.Fprintln(stdout, "")
	fmt.Fprintf(stdout, "%s\n", parsed)
	return 0
}

func runSingle(c *cli.Context, expression string, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	var input interface{}
	var jsonParser *json.Decoder
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg(stderr, "Error opening input file: %s", err)
		}
		jsonParser = json.NewDecoder(f)

	} else {
		jsonParser = json.NewDecoder(stdin)
	}
	if err := jsonParser.Decode(&input); err != nil {
		errMsg(stderr, "Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, input)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if c.Bool("unquoted") && isString {
		stdout.Write([]byte(converted))
	} else {
		var toJSON []byte
		if c.Bool("compact") {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg(stderr, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		stdout.Write(toJSON)
	}
	stdout.Write([]byte("\n"))
	return 0
}

// runJSONL validates the --on-error and --max-record-bytes values, compiles the
// JMESPath expression once, then streams one result per input line.  Each
// non-blank line is decoded independently, so records are emitted as soon as
// they are read rather than waiting for end of input.
func runJSONL(expression string, filename string, onError string, maxRecordBytes int, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	if onError != onErrorStop && onError != onErrorSkip {
		return errMsg(stderr, "Error: invalid --on-error value %q (must be \"stop\" or \"skip\")", onError)
	}
	if maxRecordBytes < minMaxRecordBytes || maxRecordBytes > maxMaxRecordBytes {
		return errMsg(stderr, "Error: invalid --max-record-bytes value %d (must be between %d and %d)", maxRecordBytes, minMaxRecordBytes, maxMaxRecordBytes)
	}
	compiled, err := compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "Error compiling JMESPath expression: %s", err)
	}

	var in io.Reader
	if filename != "" {
		f, err := os.Open(filename)
		if err != nil {
			return errMsg(stderr, "Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = stdin
	}
	return runJSONLStream(compiled, onError, maxRecordBytes, in, stdout, stderr)
}

func runJSONLStream(compiled *jmespath.JMESPath, onError string, maxRecordBytes int, in io.Reader, stdout io.Writer, stderr io.Writer) int {
	reader := bufio.NewReaderSize(in, 64*1024)

	hadRecordError := false
	lineNo := 0
	for {
		line, tooLong, err := readLine(reader, maxRecordBytes)
		if err != nil {
			if err == io.EOF {
				break
			}
			printErr(stderr, "Error reading input: %s", err)
			return exitStream
		}
		lineNo++
		if tooLong {
			hadRecordError = true
			printErr(stderr, "Error parsing input json (line %d): record exceeds %d bytes", lineNo, maxRecordBytes)
			if onError == onErrorStop {
				return exitRecord
			}
			continue
		}
		if strings.TrimSpace(string(line)) == "" {
			continue
		}
		value, err := decodeJSONLine(line)
		if err != nil {
			hadRecordError = true
			printJSONLInputError(stderr, lineNo, err)
			if onError == onErrorStop {
				return exitRecord
			}
			continue
		}
		result, err := compiled.Search(value)
		if err != nil {
			hadRecordError = true
			printErr(stderr, "Error evaluating JMESPath expression (line %d): %s", lineNo, err)
			if onError == onErrorStop {
				return exitRecord
			}
			continue
		}
		toJSON, err := json.Marshal(result)
		if err != nil {
			printErr(stderr, "Error marshalling result to JSON: %s", err)
			return exitStream
		}
		if err := writeAll(stdout, toJSON); err != nil {
			printErr(stderr, "Error writing output: %s", err)
			return exitStream
		}
		if err := writeAll(stdout, []byte("\n")); err != nil {
			printErr(stderr, "Error writing output: %s", err)
			return exitStream
		}
	}
	if hadRecordError {
		return exitRecord
	}
	return exitOK
}

// readLine reads one record from r without its LF or CRLF line terminator.  It
// never buffers more than maxBytes+1 bytes of a record, so an over-long record
// is detected and discarded in bounded memory rather than accumulated whole.
// tooLong reports whether the record exceeded maxBytes bytes.  io.EOF is
// returned only when no bytes remain for a new record.
func readLine(r *bufio.Reader, maxBytes int) (line []byte, tooLong bool, err error) {
	var buf []byte
	rawLen := 0
	lastWasCR := false
	overflow := false

	for {
		b, rerr := r.ReadByte()
		if rerr != nil {
			if rerr == io.EOF {
				if rawLen == 0 {
					return nil, false, io.EOF
				}
				// Final record without a trailing newline: a pending CR is data.
				return buf, rawLen > maxBytes, nil
			}
			return nil, false, rerr
		}

		if b == '\n' {
			recordLen := rawLen
			if lastWasCR {
				recordLen--
				if len(buf) > 0 {
					buf = buf[:len(buf)-1]
				}
			}
			return buf, recordLen > maxBytes, nil
		}

		rawLen++
		lastWasCR = b == '\r'
		if !overflow {
			buf = append(buf, b)
			if len(buf) > maxBytes {
				overflow = true
			}
		}
	}
}

// decodeJSONLine decodes exactly one JSON value from a single input line.  A
// non-nil error classifies the line as bad JSON, as containing multiple JSON
// values, or as having trailing garbage after a valid value.
func decodeJSONLine(line []byte) (interface{}, error) {
	dec := json.NewDecoder(bytes.NewReader(line))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		return nil, &jsonlLineError{kind: jsonlBadJSON, cause: err}
	}
	var extra interface{}
	err := dec.Decode(&extra)
	if err == nil {
		return nil, &jsonlLineError{kind: jsonlMultipleValues}
	}
	if err == io.EOF {
		return value, nil
	}
	return nil, &jsonlLineError{kind: jsonlTrailingGarbage, cause: err}
}

func printJSONLInputError(w io.Writer, lineNo int, err error) {
	le, ok := err.(*jsonlLineError)
	if !ok {
		le = &jsonlLineError{kind: jsonlBadJSON, cause: err}
	}
	switch le.kind {
	case jsonlMultipleValues:
		printErr(w, "Error parsing input json (line %d): multiple JSON values on one line", lineNo)
	case jsonlTrailingGarbage:
		printErr(w, "Error parsing input json (line %d): trailing garbage after JSON value: %s", lineNo, le.cause)
	default:
		printErr(w, "Error parsing input json (line %d): invalid JSON: %s", lineNo, le.cause)
	}
}

// writeAll writes p to w, retrying until the buffer is drained or an error
// occurs.
func writeAll(w io.Writer, p []byte) error {
	for len(p) > 0 {
		n, err := w.Write(p)
		if err != nil {
			return err
		}
		if n == 0 {
			return io.ErrShortWrite
		}
		p = p[n:]
	}
	return nil
}
