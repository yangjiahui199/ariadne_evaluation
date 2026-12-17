package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strings"

	"github.com/urfave/cli"
	"github.com/jmespath/go-jmespath"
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
			Name:   "compact, c",
			Usage:  "Produce compact JSON output that omits nonessential whitespace.",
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
			Usage: "Read newline-delimited JSON documents from input and print a compact JSON result for each document.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle per-record errors in --jsonl mode: stop (default) or skip.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsgCode(code int, msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return code
}

func errMsg(msg string, a ...interface{}) int {
	return errMsgCode(1, msg, a...)
}

// getExpression resolves the JMESPath expression from --expr-file or the
// first positional argument.
func getExpression(c *cli.Context) (string, int) {
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return "", errMsg("Error opening expression file: %s", err)
		}
		return string(byteExpr), 0
	}
	if len(c.Args()) == 0 {
		return "", errMsg("Must provide at least one argument.")
	}
	return c.Args()[0], 0
}

// onErrorMode selects how --jsonl mode treats per-record errors.
type onErrorMode int

const (
	onErrorStop onErrorMode = iota
	onErrorSkip
)

// onErrorModeFromString validates the --on-error flag value.
func onErrorModeFromString(value string) (onErrorMode, bool) {
	switch value {
	case "stop":
		return onErrorStop, true
	case "skip":
		return onErrorSkip, true
	}
	return 0, false
}

// recordError marks a per-record (single JSON Lines line) error. It is already
// reported to stderr by evaluateJSONL; callers use it only to pick exit code 2.
type recordError struct {
	msg string
}

func (e *recordError) Error() string { return e.msg }

// streamError marks a stream-level read/write/flush error, which always stops
// processing and exits with code 3 regardless of --on-error.
type streamError struct {
	msg string
}

func (e *streamError) Error() string { return e.msg }

// jsonlExitCode maps a JSONL pipeline error to its process exit code without
// printing anything. runJSONL performs the same mapping while also printing
// non-record errors to stderr.
func jsonlExitCode(err error) int {
	if err == nil {
		return 0
	}
	switch err.(type) {
	case *recordError:
		return 2
	case *streamError:
		return 3
	}
	return 1
}

func runMain(c *cli.Context) int {
	expression, code := getExpression(c)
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

// runJSONL implements --jsonl mode: it validates --on-error, opens stdin or
// --filename and streams JSON Lines through the single-compilation pipeline,
// evaluating the expression against every non-blank line and writing one
// compact JSON result (including null) per line. Exit codes: 1 for usage
// errors, 2 for record-level errors, 3 for stream read/write errors, 0 on
// success.
func runJSONL(c *cli.Context, expression string) int {
	mode, ok := onErrorModeFromString(c.String("on-error"))
	if !ok {
		return errMsg("Error: --on-error must be one of: stop, skip")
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
	out := bufio.NewWriter(os.Stdout)
	err := processJSONL(in, out, os.Stderr, expression, mode)
	if err == nil {
		if flushErr := out.Flush(); flushErr != nil {
			return errMsgCode(3, "Error writing output: %s", flushErr)
		}
		return 0
	}
	// Preserve any output already written before the error was detected.
	out.Flush()
	switch e := err.(type) {
	case *recordError:
		return jsonlExitCode(e)
	case *streamError:
		return errMsgCode(jsonlExitCode(e), "%s", e.msg)
	case jmespath.SyntaxError:
		return errMsg("%s\n%s\n",
			e,
			e.HighlightLocation())
	}
	return errMsg("%s", err)
}

// processJSONL compiles the expression exactly once, then streams JSON Lines
// from in to out. It is separated from runJSONL so the compile-once ordering
// and line streaming can be exercised without a cli.Context.
func processJSONL(in io.Reader, out io.Writer, errOut io.Writer, expression string, mode onErrorMode) error {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		return err
	}
	return evaluateJSONL(in, out, errOut, compiled, mode)
}

// evaluateJSONL reads JSON Lines from in and writes one compact JSON result
// per non-blank line to out, preserving input order. Blank lines are skipped
// but still advance the physical line counter used in error messages. The
// already-compiled expression is reused for every document, and each result is
// flushed immediately so streamed stdin output is not buffered until EOF.
//
// Record-level errors (bad JSON, multiple JSON values on one line, trailing
// garbage, or a per-record evaluation error) are reported to errOut with their
// physical line number; stop mode returns the first such error immediately
// while skip mode continues and returns a sentinel recordError if any occurred.
// Stream-level read/write/flush errors always stop immediately and are returned
// as a streamError.
func evaluateJSONL(in io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, mode onErrorMode) error {
	scanner := bufio.NewScanner(in)
	lineNo := 0
	hadRecordError := false
	for scanner.Scan() {
		lineNo++
		// ScanLines already drops a trailing "\r\n" or "\n"; strip a lone
		// trailing "\r" defensively so CRLF input matches LF input exactly.
		line := strings.TrimSuffix(scanner.Text(), "\r")
		if strings.TrimSpace(line) == "" {
			continue
		}
		doc, recErr := decodeLine(line, lineNo)
		if recErr != nil {
			hadRecordError = true
			if reportRecordError(errOut, mode, recErr) {
				return recErr
			}
			continue
		}
		result, err := compiled.Search(doc)
		if err != nil {
			recErr = &recordError{fmt.Sprintf("Error evaluating JMESPath expression on line %d: %s", lineNo, err)}
			hadRecordError = true
			if reportRecordError(errOut, mode, recErr) {
				return recErr
			}
			continue
		}
		toJSON, err := json.Marshal(result)
		if err != nil {
			recErr = &recordError{fmt.Sprintf("Error marshalling result to JSON on line %d: %s", lineNo, err)}
			hadRecordError = true
			if reportRecordError(errOut, mode, recErr) {
				return recErr
			}
			continue
		}
		if _, err := out.Write(toJSON); err != nil {
			return &streamError{fmt.Sprintf("Error writing output: %s", err)}
		}
		if _, err := out.Write([]byte("\n")); err != nil {
			return &streamError{fmt.Sprintf("Error writing output: %s", err)}
		}
		if flusher, ok := out.(interface{ Flush() error }); ok {
			if err := flusher.Flush(); err != nil {
				return &streamError{fmt.Sprintf("Error writing output: %s", err)}
			}
		}
	}
	if err := scanner.Err(); err != nil {
		return &streamError{fmt.Sprintf("Error reading input: %s", err)}
	}
	if hadRecordError {
		return &recordError{msg: "one or more records had errors"}
	}
	return nil
}

// decodeLine parses a single JSON Lines record, classifying malformed input
// into one of the record-level error categories: bad JSON, multiple JSON
// values on one line, or trailing garbage after a complete value.
func decodeLine(line string, lineNo int) (interface{}, error) {
	dec := json.NewDecoder(strings.NewReader(line))
	var doc interface{}
	if err := dec.Decode(&doc); err != nil {
		return nil, &recordError{fmt.Sprintf("Error parsing input json on line %d: %s", lineNo, err)}
	}
	var extra interface{}
	if err := dec.Decode(&extra); err == nil {
		return nil, &recordError{fmt.Sprintf("Error parsing input json on line %d: multiple JSON values on a single line", lineNo)}
	} else if err != io.EOF {
		return nil, &recordError{fmt.Sprintf("Error parsing input json on line %d: trailing garbage after JSON value: %s", lineNo, err)}
	}
	return doc, nil
}

// reportRecordError writes a record-level error to errOut and reports whether
// processing should stop (stop mode).
func reportRecordError(errOut io.Writer, mode onErrorMode, err error) bool {
	fmt.Fprintln(errOut, err.Error())
	return mode == onErrorStop
}
