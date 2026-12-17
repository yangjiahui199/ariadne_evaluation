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
	var expression string
	if c.String("expr-file") != "" {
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

// runJSONL implements the --jsonl mode: it reads newline-delimited JSON and
// evaluates the given expression against each record. The expression is
// compiled exactly once and reused for every record.
func runJSONL(c *cli.Context, expression string) int {
	skipErrors, err := onErrorSkipMode(c.String("on-error"))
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
	return runJSONLStream(compiled, input, os.Stdout, os.Stderr, skipErrors)
}

// runJSONLStream reads newline-delimited JSON from r, applies the compiled
// expression to each non-blank line, and writes each result as compact JSON
// followed by a newline to w. Blank lines are skipped from output but still
// count toward the physical line number. Each record is written as soon as it
// is complete, so output is streamed while the input remains open.
//
// Record-level errors are reported to errW. In stop mode the first record
// error stops processing; in skip mode processing continues with the next
// record. Stream errors always stop processing. The returned value is the
// process exit code: 0 for no errors, 2 if any record error occurred, and 3
// for a stream error.
func runJSONLStream(compiled *jmespath.JMESPath, r io.Reader, w io.Writer, errW io.Writer, skipErrors bool) int {
	reader := bufio.NewReader(r)
	lineNum := 0
	hadRecordError := false
	for {
		line, readErr := reader.ReadString('\n')
		if readErr != nil && readErr != io.EOF {
			fmt.Fprintf(errW, "Error reading input: %s\n", readErr)
			return 3
		}
		if len(line) > 0 {
			line = strings.TrimSuffix(line, "\n")
			line = strings.TrimSuffix(line, "\r")
			lineNum++
			if strings.TrimSpace(line) != "" {
				err := processJSONLRecord(compiled, line, lineNum, w)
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
