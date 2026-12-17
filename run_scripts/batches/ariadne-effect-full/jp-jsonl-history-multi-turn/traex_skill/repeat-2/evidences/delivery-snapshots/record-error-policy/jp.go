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
			Usage: "Read input as newline-delimited JSON (JSONL), evaluate the expression against each line, and print one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "In JSONL mode, how to handle a record-level error (bad JSON, multiple JSON values, trailing garbage, or an expression evaluation error): \"stop\" (default) stops at the first error, \"skip\" skips the offending record and continues.",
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

// runJSONL evaluates a single compiled JMESPath expression against every line
// of newline-delimited JSON (JSONL) input.  The expression is compiled exactly
// once and reused for each record.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", onError)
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

	var reader io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		reader = f
	} else {
		reader = os.Stdin
	}
	return processJSONL(reader, os.Stdout, os.Stderr, compiled, onError)
}

// processJSONL reads records line by line from r, evaluates compiled against
// each non-blank line, and writes one compact JSON result per line to out.
// Blank lines are skipped but still advance the physical line counter used in
// error messages.  LF, CRLF, and a final line without a trailing newline are
// all supported.  An empty input produces no output and returns 0.
//
// onError controls how record-level errors are handled: "stop" aborts at the
// first record error, "skip" logs it and continues.  In either case a record
// error yields exit code 2.  Stream read/write errors always abort with exit
// code 3.
func processJSONL(r io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, onError string) int {
	reader := bufio.NewReader(r)
	lineNum := 0
	hadRecordError := false
	for {
		line, err := reader.ReadBytes('\n')
		if len(line) > 0 {
			lineNum++
			record := strings.TrimSuffix(string(line), "\n")
			record = strings.TrimSuffix(record, "\r")
			if strings.TrimSpace(record) == "" {
				continue
			}

			var input interface{}
			if jsonErr := json.Unmarshal([]byte(record), &input); jsonErr != nil {
				fmt.Fprintf(errOut, "Error parsing input json on line %d: %s\n", lineNum, jsonErr)
				hadRecordError = true
				if onError == "stop" {
					return 2
				}
				continue
			}

			result, searchErr := compiled.Search(input)
			if searchErr != nil {
				fmt.Fprintf(errOut, "Error evaluating JMESPath expression on line %d: %s\n", lineNum, searchErr)
				hadRecordError = true
				if onError == "stop" {
					return 2
				}
				continue
			}

			toJSON, marshalErr := json.Marshal(result)
			if marshalErr != nil {
				fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", marshalErr)
				return 3
			}
			if _, writeErr := out.Write(toJSON); writeErr != nil {
				fmt.Fprintf(errOut, "Error writing output: %s\n", writeErr)
				return 3
			}
			if _, writeErr := out.Write([]byte("\n")); writeErr != nil {
				fmt.Fprintf(errOut, "Error writing output: %s\n", writeErr)
				return 3
			}
		}
		if err == io.EOF {
			break
		}
		if err != nil {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 3
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}
