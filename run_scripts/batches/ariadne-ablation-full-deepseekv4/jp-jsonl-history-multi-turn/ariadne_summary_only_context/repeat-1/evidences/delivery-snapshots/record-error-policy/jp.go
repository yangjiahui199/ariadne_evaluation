package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

// Exit codes used by --jsonl mode, per the JSONL error-handling contract.
const (
	exitRecord = 2
	exitIO     = 3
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
			Usage: "Read input as JSON Lines (JSONL): one JSON document per line, evaluate the expression against each line, and print one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "In --jsonl mode, control how per-record errors are handled: \"stop\" (default) or \"skip\".",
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

// runJSONL implements --jsonl mode. It reads input line-by-line from stdin or
// from the -f/--filename file, treating each line as a complete JSON document.
// The JMESPath expression is compiled exactly once and reused for every line.
// The --on-error option (default "stop") is validated before any input is read.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Invalid --on-error value %q: must be \"stop\" or \"skip\"", onError)
	}
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error evaluating JMESPath expression: %s", err)
	}
	var reader *bufio.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		reader = bufio.NewReader(f)
	} else {
		reader = bufio.NewReader(os.Stdin)
	}
	return processJSONL(reader, os.Stdout, os.Stderr, compiled, onError)
}

// processJSONL reads newline-delimited JSON documents from reader, evaluates the
// already-compiled expression against each non-blank line, and writes one compact
// JSON result per line to out, in input order. Blank lines produce no output but
// still advance the physical line number.
//
// Per-record errors (malformed JSON, multiple JSON values on one line, trailing
// garbage, or a failed evaluation) are reported to errOut with the physical line
// number. In "stop" mode the first such error aborts processing; in "skip" mode the
// offending record is skipped and processing continues, but any record error still
// yields a non-zero result. Stream read/write errors always abort processing.
// The returned int is the process exit code: 0 for success, exitRecord for record
// errors, and exitIO for stream read/write errors.
func processJSONL(reader *bufio.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, onError string) int {
	lineNo := 0
	hadRecordError := false
	for {
		line, err := reader.ReadBytes('\n')
		if len(line) > 0 {
			lineNo++
			line = trimLineEnding(line)
			if len(bytes.TrimSpace(line)) > 0 {
				code := processJSONLRecord(line, lineNo, out, errOut, compiled)
				if code == exitIO {
					return exitIO
				}
				if code == exitRecord {
					hadRecordError = true
					if onError == "stop" {
						return exitRecord
					}
				}
			}
		}
		if err != nil {
			if err == io.EOF {
				if hadRecordError {
					return exitRecord
				}
				return 0
			}
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return exitIO
		}
	}
}

// processJSONLRecord parses a single input line, evaluates the compiled expression
// against it, and writes one compact JSON result to out. Record errors are reported
// to errOut with the physical line number and return exitRecord; a failure writing
// to out returns exitIO. A clean record returns 0.
func processJSONLRecord(line []byte, lineNo int, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath) int {
	var doc interface{}
	if err := json.Unmarshal(line, &doc); err != nil {
		fmt.Fprintf(errOut, "Error parsing input json on line %d: %s\n", lineNo, err)
		return exitRecord
	}
	result, err := compiled.Search(doc)
	if err != nil {
		fmt.Fprintf(errOut, "Error evaluating JMESPath expression on line %d: %s\n", lineNo, err)
		return exitRecord
	}
	encoded, err := json.Marshal(result)
	if err != nil {
		fmt.Fprintf(errOut, "Error marshalling result to JSON on line %d: %s\n", lineNo, err)
		return exitRecord
	}
	if _, err := out.Write(encoded); err != nil {
		fmt.Fprintf(errOut, "Error writing output: %s\n", err)
		return exitIO
	}
	if _, err := out.Write([]byte("\n")); err != nil {
		fmt.Fprintf(errOut, "Error writing output: %s\n", err)
		return exitIO
	}
	return 0
}

// trimLineEnding removes a single trailing newline and, for CRLF line endings,
// a single trailing carriage return that precedes it.
func trimLineEnding(line []byte) []byte {
	if n := len(line); n > 0 && line[n-1] == '\n' {
		line = line[:n-1]
	}
	if n := len(line); n > 0 && line[n-1] == '\r' {
		line = line[:n-1]
	}
	return line
}
