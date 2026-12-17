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
			Name:  "jsonl",
			Usage: "Process input as JSON Lines: read one JSON document per line and emit one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "In JSON Lines mode, what to do when a record fails: \"stop\" (default) or \"skip\".",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(defaultMaxRecordBytes),
			Usage: "In JSON Lines mode, the maximum record length in bytes (1..67108864).",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "In JSON Lines mode, use a predefined query alias (alias_k037, alias_k081, alias_k109) instead of an expression.",
		},
		cli.BoolFlag{
			Name:  "ast",
			Usage: "Only print the AST of the parsed expression.  Do not rely on this output, only useful for debugging purposes.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return 1
}

// queryAliases maps each supported --query-alias name to its JMESPath
// expression. These values come from the reference table given in this
// session's first message and must remain byte-for-byte identical to it.
var queryAliases = map[string]string{
	"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
	"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
	"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
}

func runMain(c *cli.Context) int {
	hasExprFile := c.String("expr-file") != ""
	hasPositional := len(c.Args()) > 0
	hasQueryAlias := c.String("query-alias") != ""

	// Exactly one expression entry point is allowed.
	entryPoints := 0
	if hasExprFile {
		entryPoints++
	}
	if hasPositional {
		entryPoints++
	}
	if hasQueryAlias {
		entryPoints++
	}
	if entryPoints > 1 {
		return errMsg("Provide only one of: a positional expression, -e/--expr-file, or --query-alias.")
	}

	var expression string
	switch {
	case hasQueryAlias:
		name := c.String("query-alias")
		expr, ok := queryAliases[name]
		if !ok {
			return errMsg("unknown --query-alias %q (supported: alias_k037, alias_k081, alias_k109)", name)
		}
		expression = expr
	case hasExprFile:
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return errMsg("Error opening expression file: %s", err)
		}
		expression = string(byteExpr)
	case hasPositional:
		expression = c.Args()[0]
	default:
		return errMsg("Must provide at least one argument.")
	}

	if c.Bool("jsonl") {
		if c.Bool("ast") {
			return errMsg("--ast cannot be used with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted cannot be used with --jsonl")
		}
	} else {
		if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
			return errMsg("--on-error and --max-record-bytes can only be used with --jsonl")
		}
		if hasQueryAlias {
			return errMsg("--query-alias can only be used with --jsonl")
		}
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
	if c.Bool("jsonl") {
		return runJSONL(c, expression)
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

const (
	// defaultMaxRecordBytes is the default --max-record-bytes value (1 MiB).
	defaultMaxRecordBytes = 1 << 20
	// maxRecordBytesLimit is the largest allowed --max-record-bytes value (64 MiB).
	maxRecordBytesLimit = 1 << 26
)

// onErrorMode controls how JSONL record-level errors are handled.
type onErrorMode int

const (
	onErrorStop onErrorMode = iota
	onErrorSkip
)

// parseOnError converts the --on-error flag value into an onErrorMode. The
// empty string is treated as "stop" (the flag's default).
func parseOnError(value string) (onErrorMode, error) {
	switch value {
	case "", "stop":
		return onErrorStop, nil
	case "skip":
		return onErrorSkip, nil
	default:
		return onErrorStop, fmt.Errorf("invalid --on-error value %q: must be \"stop\" or \"skip\"", value)
	}
}

// parseMaxRecordBytes converts the --max-record-bytes flag value into a byte
// limit, validating the allowed range of 1..maxRecordBytesLimit.
func parseMaxRecordBytes(value string) (int, error) {
	n, err := strconv.Atoi(value)
	if err != nil || n < 1 || n > maxRecordBytesLimit {
		return 0, fmt.Errorf("invalid --max-record-bytes value %q: must be an integer between 1 and %d", value, maxRecordBytesLimit)
	}
	return n, nil
}

// jsonlResult summarizes a JSONL processing run.
type jsonlResult struct {
	// recordErrors is the number of record-level failures (bad JSON, multiple
	// JSON values, trailing garbage, or evaluation errors) that were reported.
	recordErrors int
	// streamErr is the first stream read/write error that stopped processing,
	// or nil if processing completed.
	streamErr error
}

// jsonlExitCode maps a JSONL processing result to an exit code: 3 for stream
// read/write errors, 2 if any record failed, and 0 otherwise.
func jsonlExitCode(result jsonlResult) int {
	if result.streamErr != nil {
		return 3
	}
	if result.recordErrors > 0 {
		return 2
	}
	return 0
}

func runJSONL(c *cli.Context, expression string) int {
	// Compile the expression exactly once up front so that each input line is
	// only evaluated, never re-parsed.
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error compiling JMESPath expression: %s", err)
	}
	onError, err := parseOnError(c.String("on-error"))
	if err != nil {
		return errMsg("%s", err)
	}
	maxRecordBytes, err := parseMaxRecordBytes(c.String("max-record-bytes"))
	if err != nil {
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
	result := processJSONL(compiled, input, os.Stdout, os.Stderr, onError, maxRecordBytes)
	if result.streamErr != nil {
		errMsg("%s", result.streamErr)
	}
	return jsonlExitCode(result)
}

// processJSONL reads JSON Lines from input, evaluates compiled against each
// line, and writes one compact JSON result (including null) per line to output
// in input order. Blank lines are skipped but still counted toward the
// physical line number reported in errors. LF and CRLF line endings are
// supported, as is a final line without a trailing newline. Results are
// written as soon as each line is available, so streaming input is emitted
// before stdin closes.
//
// Each record's raw byte length (excluding its LF or CRLF terminator) is
// checked against maxRecordBytes before anything else, including blank lines.
// Record-level failures (oversized, bad JSON, multiple JSON values, trailing
// garbage, and evaluation errors) are reported to errOutput with their
// physical line number. With onErrorStop the first record error stops
// processing immediately; with onErrorSkip the record is discarded and
// processing continues. Stream read or write errors always stop processing
// and are returned in the result.
func processJSONL(compiled *jmespath.JMESPath, input io.Reader, output, errOutput io.Writer, onError onErrorMode, maxRecordBytes int) jsonlResult {
	result := jsonlResult{}
	reportRecordError := func(kind string, err error, line int) bool {
		fmt.Fprintf(errOutput, "%s on line %d: %s\n", kind, line, err)
		result.recordErrors++
		return onError == onErrorStop
	}

	reader := bufio.NewReader(input)
	lineNumber := 0
	for {
		content, overlong, err := readLine(reader, maxRecordBytes)
		if err == io.EOF {
			return result
		}
		if err != nil {
			result.streamErr = fmt.Errorf("Error reading input: %v", err)
			return result
		}
		lineNumber++
		if overlong {
			err := fmt.Errorf("record exceeds maximum byte length of %d", maxRecordBytes)
			if reportRecordError("Error parsing input json", err, lineNumber) {
				return result
			}
			continue
		}
		if len(bytes.TrimSpace(content)) == 0 {
			// Blank line: skipped, but still counted in lineNumber.
			continue
		}
		var value interface{}
		if err := json.Unmarshal(content, &value); err != nil {
			if reportRecordError("Error parsing input json", err, lineNumber) {
				return result
			}
			continue
		}
		evaluated, err := compiled.Search(value)
		if err != nil {
			if reportRecordError("Error evaluating JMESPath expression", err, lineNumber) {
				return result
			}
			continue
		}
		toJSON, err := json.Marshal(evaluated)
		if err != nil {
			if reportRecordError("Error marshalling result to JSON", err, lineNumber) {
				return result
			}
			continue
		}
		if _, err := output.Write(toJSON); err != nil {
			result.streamErr = fmt.Errorf("Error writing output: %v", err)
			return result
		}
		if _, err := output.Write([]byte("\n")); err != nil {
			result.streamErr = fmt.Errorf("Error writing output: %v", err)
			return result
		}
	}
}

// readLine reads one line from r. It returns the line content with the
// trailing LF or CRLF removed. Content is accumulated only up to maxBytes+2
// bytes (room for a CRLF terminator); a longer line is reported as overlong and
// its remainder is discarded in bounded chunks instead of being accumulated in
// memory. err is io.EOF (with empty content) only when no line is left.
func readLine(r *bufio.Reader, maxBytes int) (content []byte, overlong bool, err error) {
	capBytes := maxBytes + 2
	var buf []byte
	for {
		chunk, rerr := r.ReadSlice('\n')
		switch rerr {
		case nil:
			content, overlong = finishLine(buf, overlong, capBytes, maxBytes, chunk)
			return content, overlong, nil
		case bufio.ErrBufferFull:
			buf, overlong = appendRawLine(buf, overlong, capBytes, chunk)
		default:
			if rerr != io.EOF {
				return nil, overlong, rerr
			}
			if len(chunk) == 0 && len(buf) == 0 {
				return nil, false, io.EOF
			}
			content, overlong = finishLine(buf, overlong, capBytes, maxBytes, chunk)
			return content, overlong, nil
		}
	}
}

// appendRawLine appends chunk to buf unless the line is already overlong or
// would exceed capBytes, in which case chunk is discarded. This bounds memory
// to capBytes rather than the full (possibly huge) record.
func appendRawLine(buf []byte, overlong bool, capBytes int, chunk []byte) ([]byte, bool) {
	if overlong {
		return buf, true
	}
	if len(buf)+len(chunk) > capBytes {
		return nil, true
	}
	return append(buf, chunk...), false
}

// finishLine appends the final chunk of a line, strips the terminator, and
// classifies the record as overlong if its content exceeds maxBytes.
func finishLine(buf []byte, overlong bool, capBytes, maxBytes int, chunk []byte) ([]byte, bool) {
	if overlong {
		return nil, true
	}
	buf, overlong = appendRawLine(buf, false, capBytes, chunk)
	if overlong {
		return nil, true
	}
	line := stripLineTerminator(buf)
	if len(line) > maxBytes {
		return nil, true
	}
	return line, false
}

// stripLineTerminator removes a trailing LF and, if present, the CR that
// precedes it (CRLF). It also strips a bare trailing CR at EOF, matching the
// previous line-termination behavior.
func stripLineTerminator(b []byte) []byte {
	if n := len(b); n > 0 && b[n-1] == '\n' {
		b = b[:n-1]
	}
	if n := len(b); n > 0 && b[n-1] == '\r' {
		b = b[:n-1]
	}
	return b
}
