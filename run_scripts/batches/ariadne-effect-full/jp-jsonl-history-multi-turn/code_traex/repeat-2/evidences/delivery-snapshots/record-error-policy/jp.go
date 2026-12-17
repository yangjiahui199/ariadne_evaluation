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
		cli.BoolFlag{
			Name:  "jsonl",
			Usage: "Process newline-delimited JSON records, one record per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle a per-record error in --jsonl mode: \"stop\" (default) or \"skip\".",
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
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Error: invalid value %q for --on-error: must be \"stop\" or \"skip\".", onError)
	}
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

// runJSONL handles the --jsonl mode: read newline-delimited JSON records one
// line at a time, apply the compiled expression to each, and write one compact
// JSON line per record in input order. The expression is compiled exactly once
// before any input is read.
func runJSONL(c *cli.Context, expression string) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error compiling JMESPath expression: %s", err)
	}
	var reader io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			errMsg("Error opening input file: %s\n", err)
			return 3
		}
		defer f.Close()
		reader = f
	} else {
		reader = os.Stdin
	}
	return processJSONL(compiled, reader, os.Stdout, os.Stderr, c.String("on-error") == "skip")
}

// processJSONL processes newline-delimited JSON records from in. Each record is
// written as one compact JSON line to out in input order, including null
// results. Blank lines are skipped but still advance the physical line number.
// It supports LF, CRLF and a final line without a trailing newline. Empty input
// produces no output and returns 0.
//
// skipErrors controls how a per-record error is handled: when false ("stop"),
// processing stops at the first bad record and returns 2, keeping whatever has
// already been written; when true ("skip"), the bad record is skipped and the
// remaining records are still processed, but the final status is 2 if any
// record error occurred. Stream read/write errors always stop processing and
// return 3, regardless of skipErrors. A clean run returns 0.
func processJSONL(compiled *jmespath.JMESPath, in io.Reader, out io.Writer, errOut io.Writer, skipErrors bool) int {
	report := func(code int, msg string, a ...interface{}) int {
		fmt.Fprintf(errOut, msg, a...)
		fmt.Fprintln(errOut)
		return code
	}
	reader := bufio.NewReader(in)
	lineNumber := 0
	sawRecordError := false
	for {
		line, readErr := reader.ReadString('\n')
		if len(line) > 0 {
			lineNumber++
			line = strings.TrimSuffix(line, "\n")
			line = strings.TrimSuffix(line, "\r")
			if strings.TrimSpace(line) == "" {
				// Blank line: no output, but still counted above.
			} else {
				var record interface{}
				if err := json.Unmarshal([]byte(line), &record); err != nil {
					sawRecordError = true
					report(2, "Error parsing input json (line %d): %s", lineNumber, err)
				} else {
					result, err := compiled.Search(record)
					if err != nil {
						sawRecordError = true
						report(2, "Error evaluating JMESPath expression (line %d): %s", lineNumber, err)
					} else {
						marshaled, err := json.Marshal(result)
						if err != nil {
							return report(3, "Error marshalling result to JSON (line %d): %s", lineNumber, err)
						}
						if _, err := out.Write(marshaled); err != nil {
							return report(3, "Error writing output: %s", err)
						}
						if _, err := out.Write([]byte("\n")); err != nil {
							return report(3, "Error writing output: %s", err)
						}
					}
				}
				if sawRecordError && !skipErrors {
					return 2
				}
			}
		}
		if readErr != nil {
			if readErr == io.EOF {
				break
			}
			return report(3, "Error reading input: %s", readErr)
		}
	}
	if sawRecordError {
		return 2
	}
	return 0
}
