package main

import (
	"bufio"
	"encoding/json"
	"errors"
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
			Usage: "Read input as newline-delimited JSON documents, evaluating the expression against each line and printing one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "How to handle per-record errors in --jsonl mode: stop (default) or skip.",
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
		onError := c.String("on-error")
		if onError == "" {
			onError = "stop"
		}
		if onError != "stop" && onError != "skip" {
			return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", onError)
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
		return runJSONL(expression, in, os.Stdout, os.Stderr, onError)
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
// trailing garbage, or a JMESPath evaluation error) are handled: "stop" halts at
// the first such error (exit 2) while "skip" reports it, drops the record and
// continues, still exiting 2 at the end if any record error occurred. Stream
// read/write errors always stop immediately with exit 3.
func runJSONL(expression string, in io.Reader, out, errOut io.Writer, onError string) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		return printJMESPathError(errOut, err)
	}
	reader := bufio.NewReader(in)
	lineNo := 0
	hadRecordError := false
	for {
		line, readErr := reader.ReadString('\n')
		if readErr != nil && readErr != io.EOF {
			fmt.Fprintf(errOut, "Error reading input: %s\n", readErr)
			return 3
		}
		if len(line) == 0 && readErr == io.EOF {
			break
		}
		lineNo++
		// Strip the line terminator so LF, CRLF and a final line without a
		// newline all produce the same document text.
		line = strings.TrimRight(line, "\r\n")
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
		if readErr == io.EOF {
			break
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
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
