package main

import (
	"bufio"
	"encoding/json"
	"errors"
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

// queryAliases maps the supported --query-alias names to their JMESPath
// expressions, taken verbatim from the old client's query alias table.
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
			Usage: "Read input as newline-delimited JSON documents, evaluating the expression against each line and printing one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "Use a predefined JMESPath expression alias (--jsonl only): alias_k037, alias_k081, alias_k109.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "How to handle per-record errors in --jsonl mode: stop (default) or skip.",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(defaultMaxRecordBytes),
			Usage: "Maximum length in bytes of a single --jsonl record (1..67108864); longer records are treated as record errors.",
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
	// --jsonl rejects these flag combinations and the ambiguous "two expression
	// entries" case as usage errors before any input is read or the expression
	// is compiled. --unquoted=false is not "actually enabled", so it does not
	// trip the guard; the old single-document mode keeps its existing behavior.
	if c.Bool("jsonl") {
		if c.Bool("ast") {
			return errMsg("--ast cannot be used with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted cannot be used with --jsonl")
		}
		if c.String("expr-file") != "" && len(c.Args()) > 0 {
			return errMsg("cannot specify both an expression argument and --expr-file with --jsonl")
		}
	}
	// --query-alias substitutes a predefined JMESPath expression. It is only
	// available in --jsonl mode and is mutually exclusive with both a positional
	// expression and --expr-file; an unsupported name is a usage error.
	alias := c.String("query-alias")
	if c.IsSet("query-alias") {
		if !c.Bool("jsonl") {
			return errMsg("--query-alias can only be used with --jsonl")
		}
		if c.String("expr-file") != "" {
			return errMsg("--query-alias cannot be combined with --expr-file")
		}
		if len(c.Args()) > 0 {
			return errMsg("--query-alias cannot be combined with a positional expression")
		}
	}
	var expression string
	if c.IsSet("query-alias") {
		expr, ok := queryAliases[alias]
		if !ok {
			return errMsg("Unknown --query-alias: %q (supported: alias_k037, alias_k081, alias_k109)", alias)
		}
		expression = expr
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
	if c.Bool("jsonl") {
		onError := c.String("on-error")
		if onError == "" {
			onError = "stop"
		}
		if onError != "stop" && onError != "skip" {
			return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", onError)
		}
		maxRecordBytes, err := parseMaxRecordBytes(c.String("max-record-bytes"))
		if err != nil {
			return errMsg("Invalid value for --max-record-bytes: %s", err)
		}
		var in io.Reader
		if c.String("filename") != "" {
			f, err := os.Open(c.String("filename"))
			if err != nil {
				return errMsg("Error opening input file: %s", err)
			}
			defer f.Close()
			in = f
		} else {
			in = os.Stdin
		}
		return runJSONL(expression, in, os.Stdout, os.Stderr, onError, maxRecordBytes)
	}
	if c.IsSet("on-error") {
		return errMsg("--on-error can only be used with --jsonl")
	}
	if c.IsSet("max-record-bytes") {
		return errMsg("--max-record-bytes can only be used with --jsonl")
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

// runJSONL evaluates expression against each newline-delimited JSON document
// read from in, writing one compact JSON result per input line to out. It
// returns the process exit code.
//
// The expression is compiled exactly once before any input is read. Results are
// written as soon as each line is processed, so output is visible even while in
// (for example stdin) is still open.
//
// onError selects how record errors (bad JSON, multiple JSON values on a line,
// trailing garbage, a JMESPath evaluation error, or a record longer than
// maxRecordBytes) are handled: "stop" halts at the first such error (exit 2)
// while "skip" reports it, drops the record and continues, still exiting 2 at
// the end if any record error occurred. Stream read/write errors always stop
// immediately with exit 3.
func runJSONL(expression string, in io.Reader, out, errOut io.Writer, onError string, maxRecordBytes int) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		return printJMESPathError(errOut, err)
	}
	reader := bufio.NewReader(in)
	lineNo := 0
	hadRecordError := false
	for {
		line, overlong, readErr := readLine(reader, maxRecordBytes)
		if readErr != nil && readErr != io.EOF {
			fmt.Fprintf(errOut, "Error reading input: %s\n", readErr)
			return 3
		}
		if line == "" && !overlong && readErr == io.EOF {
			break
		}
		lineNo++
		if overlong {
			fmt.Fprintf(errOut, "Error: line %d: record exceeds maximum length of %d bytes\n", lineNo, maxRecordBytes)
			if onError == "skip" {
				hadRecordError = true
				continue
			}
			return 2
		}
		if strings.TrimSpace(line) == "" {
			continue
		}
		input, err := decodeJSONLDocument(line)
		if err != nil {
			fmt.Fprintf(errOut, "Error parsing input json on line %d: %s\n", lineNo, err)
			if onError == "skip" {
				hadRecordError = true
				continue
			}
			return 2
		}
		result, err := compiled.Search(input)
		if err != nil {
			fmt.Fprintf(errOut, "Error evaluating JMESPath expression on line %d: %s\n", lineNo, err)
			if onError == "skip" {
				hadRecordError = true
				continue
			}
			return 2
		}
		toJSON, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		if _, err := out.Write(toJSON); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
		if _, err := out.Write([]byte("\n")); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}

// readLine reads a single logical line from r. It returns the record content
// with the trailing LF or CRLF removed, so that LF, CRLF and a final line
// without a newline all produce identical content. The record length is
// measured in raw bytes excluding the line terminator; when it exceeds
// maxBytes, readLine returns overlong=true with an empty line, after draining
// the remainder of the record in bounded chunks so the whole overlong record
// is never accumulated in memory.
//
// err is io.EOF only when end of input is reached without reading any bytes
// for a new line, and nil otherwise; a non-EOF error is a stream read error.
func readLine(r *bufio.Reader, maxBytes int) (line string, overlong bool, err error) {
	var buf []byte
	for {
		chunk, rerr := r.ReadSlice('\n')
		if rerr == bufio.ErrBufferFull {
			// The chunk has no newline, so all of it is record content.
			if len(buf)+len(chunk) > maxBytes {
				return "", true, drainLine(r)
			}
			buf = append(buf, chunk...)
			continue
		}
		if rerr != nil && rerr != io.EOF {
			return "", false, rerr
		}
		// chunk ends with '\n' (rerr == nil) or is the final partial chunk at
		// end of input (rerr == io.EOF).
		content := chunk
		if len(content) > 0 && content[len(content)-1] == '\n' {
			content = content[:len(content)-1]
		}
		if len(content) > 0 && content[len(content)-1] == '\r' {
			content = content[:len(content)-1]
		}
		if len(buf)+len(content) > maxBytes {
			return "", true, nil
		}
		buf = append(buf, content...)
		if rerr == io.EOF && len(buf) == 0 {
			return "", false, io.EOF
		}
		return string(buf), false, nil
	}
}

// drainLine reads and discards the remainder of the current line from r in
// bounded chunks. It returns nil once the line terminator or end of input is
// reached, or a stream read error if one occurs first.
func drainLine(r *bufio.Reader) error {
	for {
		_, err := r.ReadSlice('\n')
		switch err {
		case nil, io.EOF:
			return nil
		case bufio.ErrBufferFull:
			continue
		default:
			return err
		}
	}
}

// parseMaxRecordBytes parses and validates the --max-record-bytes value,
// returning an error for non-integers and values outside 1..67108864.
func parseMaxRecordBytes(s string) (int, error) {
	n, err := strconv.Atoi(s)
	if err != nil {
		return 0, fmt.Errorf("%q is not a valid integer", s)
	}
	if n < minMaxRecordBytes || n > maxMaxRecordBytes {
		return 0, fmt.Errorf("%d is outside the allowed range %d..%d", n, minMaxRecordBytes, maxMaxRecordBytes)
	}
	return n, nil
}

// decodeJSONLDocument decodes line as exactly one complete JSON document. It
// rejects bad JSON, a line holding more than one JSON value, and trailing
// garbage after a valid value, distinguishing the three cases with distinct
// errors so each can be reported against the record's physical line number.
func decodeJSONLDocument(line string) (interface{}, error) {
	dec := json.NewDecoder(strings.NewReader(line))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		return nil, fmt.Errorf("invalid JSON: %s", err)
	}
	var extra interface{}
	if err := dec.Decode(&extra); err == nil {
		return nil, errors.New("multiple JSON values on one line")
	} else if err != io.EOF {
		return nil, fmt.Errorf("trailing data after JSON value: %s", err)
	}
	return value, nil
}

// printJMESPathError reports a JMESPath error to errOut using the same format
// and exit code as the single-document mode.
func printJMESPathError(errOut io.Writer, err error) int {
	if syntaxError, ok := err.(jmespath.SyntaxError); ok {
		fmt.Fprintf(errOut, "%s\n%s\n\n", syntaxError, syntaxError.HighlightLocation())
		return 1
	}
	fmt.Fprintf(errOut, "Error evaluating JMESPath expression: %s\n", err)
	return 1
}
