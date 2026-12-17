package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strconv"
	"strings"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

const (
	defaultMaxRecordBytes = 1048576
	minMaxRecordBytes     = 1
	maxMaxRecordBytes     = 67108864
)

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
			Usage: "Read newline-delimited JSON and evaluate the expression against each record, emitting each result as compact JSON.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "How to handle record-level errors in --jsonl mode: \"stop\" (default) or \"skip\".",
			Value: "stop",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Usage: "Maximum record size in bytes for --jsonl mode (default 1048576, 1..67108864).",
			Value: "1048576",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "Use a named pre-defined JMESPath expression in --jsonl mode (alias_k037, alias_k081, alias_k109).",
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

func runMain(c *cli.Context) int {
	isJSONL := c.Bool("jsonl")
	queryAlias := c.String("query-alias")
	queryAliasSet := c.IsSet("query-alias")

	if isJSONL {
		if c.Bool("ast") {
			return errMsg("--ast cannot be used with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted cannot be used with --jsonl")
		}
		if queryAliasSet {
			if _, ok := queryAliasExpression(queryAlias); !ok {
				return errMsg("Unknown --query-alias: %q (supported: alias_k037, alias_k081, alias_k109)", queryAlias)
			}
			if c.String("expr-file") != "" || len(c.Args()) > 0 {
				return errMsg("--query-alias cannot be combined with an expression argument or --expr-file")
			}
		} else if c.String("expr-file") != "" && len(c.Args()) > 0 {
			return errMsg("Cannot provide both an expression argument and --expr-file")
		}
	} else {
		if c.IsSet("on-error") {
			return errMsg("--on-error can only be used with --jsonl")
		}
		if c.IsSet("max-record-bytes") {
			return errMsg("--max-record-bytes can only be used with --jsonl")
		}
		if queryAliasSet {
			return errMsg("--query-alias can only be used with --jsonl")
		}
	}
	var expression string
	if isJSONL && queryAliasSet {
		expression, _ = queryAliasExpression(queryAlias)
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
	if isJSONL {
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

// recordError is a record-level error encountered while processing a single
// JSONL record. Its message always includes the physical line number.
type recordError struct {
	msg string
}

func (e *recordError) Error() string {
	return e.msg
}

// streamError is an error reading input or writing output. Stream errors are
// always fatal regardless of the --on-error mode.
type streamError struct {
	msg string
}

func (e *streamError) Error() string {
	return e.msg
}

// onErrorSkipMode resolves the --on-error flag value. It reports whether record
// errors should be skipped and processing continue, or returns an error for an
// invalid value. An empty value resolves to the default "stop" mode.
func onErrorSkipMode(value string) (bool, error) {
	if value == "" {
		value = "stop"
	}
	switch value {
	case "stop":
		return false, nil
	case "skip":
		return true, nil
	default:
		return false, fmt.Errorf("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", value)
	}
}

// parseMaxRecordBytes resolves the --max-record-bytes flag value into a byte
// limit. It returns an error for a non-integer or out-of-range value. An empty
// value resolves to the default.
func parseMaxRecordBytes(value string) (int, error) {
	if value == "" {
		value = "1048576"
	}
	n, err := strconv.Atoi(value)
	if err != nil {
		return 0, fmt.Errorf("Invalid value for --max-record-bytes: %q (must be an integer between %d and %d)", value, minMaxRecordBytes, maxMaxRecordBytes)
	}
	if n < minMaxRecordBytes || n > maxMaxRecordBytes {
		return 0, fmt.Errorf("Invalid value for --max-record-bytes: %d (must be between %d and %d)", n, minMaxRecordBytes, maxMaxRecordBytes)
	}
	return n, nil
}

// queryAliasExpression returns the JMESPath expression for a supported
// --query-alias name, or false if the alias is not supported.
func queryAliasExpression(name string) (string, bool) {
	switch name {
	case "alias_k037":
		return "record.payload.f_7c63307562bc291e9770d2643d3e8dbc", true
	case "alias_k081":
		return "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0", true
	case "alias_k109":
		return "record.payload.f_969998fa68ffb5e4c030958b7bf68743", true
	default:
		return "", false
	}
}

// runJSONL implements the --jsonl mode: it reads newline-delimited JSON and
// evaluates the given expression against each record. The expression is
// compiled exactly once and reused for every record.
func runJSONL(c *cli.Context, expression string) int {
	skipErrors, err := onErrorSkipMode(c.String("on-error"))
	if err != nil {
		return errMsg("%s", err)
	}
	maxRecordBytes, err := parseMaxRecordBytes(c.String("max-record-bytes"))
	if err != nil {
		return errMsg("%s", err)
	}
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
	return runJSONLStream(compiled, input, os.Stdout, os.Stderr, skipErrors, maxRecordBytes)
}

// runJSONLStream reads newline-delimited JSON from r, applies the compiled
// expression to each non-blank line, and writes each result as compact JSON
// followed by a newline to w. Blank lines are skipped from output but still
// count toward the physical line number. Each record is written as soon as it
// is complete, so output is streamed while the input remains open.
//
// Each record's content length is checked against maxBytes before parsing; a
// record whose content exceeds maxBytes is a record-level error. Record-level
// errors are reported to errW. In stop mode the first record error stops
// processing; in skip mode processing continues with the next record. Stream
// errors always stop processing. The returned value is the process exit code:
// 0 for no errors, 2 if any record error occurred, and 3 for a stream error.
func runJSONLStream(compiled *jmespath.JMESPath, r io.Reader, w io.Writer, errW io.Writer, skipErrors bool, maxBytes int) int {
	reader := bufio.NewReader(r)
	lineNum := 0
	hadRecordError := false
	for {
		content, tooLong, done, err := readJSONLLine(reader, maxBytes)
		if err != nil {
			fmt.Fprintf(errW, "Error reading input: %s\n", err)
			return 3
		}
		if done && len(content) == 0 && !tooLong {
			break
		}
		lineNum++
		if tooLong {
			fmt.Fprintf(errW, "Error parsing input json on line %d: record exceeds %d bytes\n", lineNum, maxBytes)
			hadRecordError = true
			if !skipErrors {
				return 2
			}
		} else if strings.TrimSpace(string(content)) == "" {
			// Blank line: skipped from output, but counted in lineNum above.
		} else {
			err := processJSONLRecord(compiled, string(content), lineNum, w)
			if err != nil {
				if _, ok := err.(*streamError); ok {
					fmt.Fprintln(errW, err)
					return 3
				}
				fmt.Fprintln(errW, err)
				hadRecordError = true
				if !skipErrors {
					return 2
				}
			}
		}
		if done {
			break
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}

// readJSONLLine reads one physical line from reader and returns its content
// with the trailing newline and an optional preceding '\r' removed. Memory use
// is bounded: at most maxBytes+2 raw bytes are retained. If the line is longer,
// the remainder is discarded in bounded chunks and tooLong is reported without
// ever holding the whole line in memory. done is true when the underlying input
// reached EOF on this read. A non-nil error other than io.EOF indicates a
// stream read failure.
func readJSONLLine(reader *bufio.Reader, maxBytes int) (content []byte, tooLong bool, done bool, err error) {
	capBytes := maxBytes + 2
	var raw []byte
	for {
		frag, readErr := reader.ReadSlice('\n')
		if readErr == bufio.ErrBufferFull {
			if !tooLong {
				if len(raw)+len(frag) > capBytes {
					tooLong = true
					raw = nil
				} else {
					raw = append(raw, frag...)
				}
			}
			continue
		}
		if readErr != nil && readErr != io.EOF {
			return nil, tooLong, false, readErr
		}
		// Final fragment: it ends with '\n' when readErr is nil, or is the tail
		// of the input when readErr is io.EOF.
		if !tooLong {
			if len(raw)+len(frag) > capBytes {
				tooLong = true
				raw = nil
			} else {
				raw = append(raw, frag...)
			}
		}
		content = stripLineEnding(raw)
		if len(content) > maxBytes {
			tooLong = true
		}
		return content, tooLong, readErr == io.EOF, nil
	}
}

// stripLineEnding removes a single trailing newline and, before it, a single
// trailing carriage return from raw.
func stripLineEnding(raw []byte) []byte {
	if len(raw) > 0 && raw[len(raw)-1] == '\n' {
		raw = raw[:len(raw)-1]
	}
	if len(raw) > 0 && raw[len(raw)-1] == '\r' {
		raw = raw[:len(raw)-1]
	}
	return raw
}

// processJSONLRecord parses a single JSON value, evaluates the compiled
// expression against it, and writes the compact JSON result to w. It returns a
// *recordError for any record-level failure (bad JSON, multiple JSON values on
// one line, trailing garbage, or an evaluation error) and a *streamError for a
// write failure.
func processJSONLRecord(compiled *jmespath.JMESPath, line string, lineNum int, w io.Writer) error {
	dec := json.NewDecoder(strings.NewReader(line))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		return &recordError{msg: fmt.Sprintf("Error parsing input json on line %d: %s", lineNum, err)}
	}
	var extra interface{}
	if err := dec.Decode(&extra); err != io.EOF {
		if err == nil {
			return &recordError{msg: fmt.Sprintf("Error parsing input json on line %d: multiple JSON values", lineNum)}
		}
		return &recordError{msg: fmt.Sprintf("Error parsing input json on line %d: trailing characters after JSON value", lineNum)}
	}
	result, err := compiled.Search(value)
	if err != nil {
		return &recordError{msg: fmt.Sprintf("Error evaluating JMESPath expression on line %d: %s", lineNum, err)}
	}
	toJSON, err := json.Marshal(result)
	if err != nil {
		return &recordError{msg: fmt.Sprintf("Error marshalling result to JSON on line %d: %s", lineNum, err)}
	}
	if _, err := w.Write(toJSON); err != nil {
		return &streamError{msg: fmt.Sprintf("Error writing output: %s", err)}
	}
	if _, err := w.Write([]byte("\n")); err != nil {
		return &streamError{msg: fmt.Sprintf("Error writing output: %s", err)}
	}
	return nil
}
