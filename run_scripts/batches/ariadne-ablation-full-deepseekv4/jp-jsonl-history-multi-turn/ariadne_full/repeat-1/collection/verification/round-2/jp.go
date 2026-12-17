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
			Usage: "Read newline-delimited JSON records (one JSON document per line) and write one compact JSON result per line.",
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

// errOut mirrors errMsg but writes to an arbitrary writer so the JSONL and
// legacy cores can be exercised with injected writers in tests.
func errOut(w io.Writer, msg string, a ...interface{}) int {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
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
	if c.Bool("jsonl") {
		return runJSONL(expression, input, os.Stdout, os.Stderr)
	}
	return runLegacy(expression, input, os.Stdout, os.Stderr, c.Bool("compact"), c.Bool("unquoted"))
}

// runLegacy preserves the pre-JSONL single-document behavior: decode one JSON
// value, evaluate the expression once and print the result (compact, indented
// or unquoted) followed by a newline.
func runLegacy(expression string, input io.Reader, output, errOutput io.Writer, compact, unquoted bool) int {
	var data interface{}
	jsonParser := json.NewDecoder(input)
	if err := jsonParser.Decode(&data); err != nil {
		errOut(errOutput, "Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, data)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errOut(errOutput, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errOut(errOutput, "Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if unquoted && isString {
		output.Write([]byte(converted))
	} else {
		var toJSON []byte
		if compact {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errOut(errOutput, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		output.Write(toJSON)
	}
	output.Write([]byte("\n"))
	return 0
}

// runJSONL reads newline-delimited JSON records from input and writes one
// compact JSON result per input record, in input order. The expression is
// compiled exactly once before any input is consumed. Blank lines are skipped
// but still counted in the physical line number used for error reporting.
func runJSONL(expression string, input io.Reader, output, errOutput io.Writer) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errOut(errOutput, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errOut(errOutput, "Error compiling JMESPath expression: %s", err)
	}

	reader := bufio.NewReader(input)
	writer := bufio.NewWriter(output)
	lineNum := 0
	for {
		line, readErr := reader.ReadBytes('\n')
		if len(line) > 0 {
			lineNum++
			line = trimLineEnding(line)
			if len(bytes.TrimSpace(line)) > 0 {
				var data interface{}
				if err := json.Unmarshal(line, &data); err != nil {
					errOut(errOutput, "Error parsing input json on line %d: %s", lineNum, err)
					return 2
				}
				result, err := compiled.Search(data)
				if err != nil {
					if syntaxError, ok := err.(jmespath.SyntaxError); ok {
						return errOut(errOutput, "%s\n%s\n",
							syntaxError,
							syntaxError.HighlightLocation())
					}
					return errOut(errOutput, "Error evaluating JMESPath expression: %s", err)
				}
				toJSON, err := json.Marshal(result)
				if err != nil {
					errOut(errOutput, "Error marshalling result to JSON: %s", err)
					return 3
				}
				writer.Write(toJSON)
				writer.WriteByte('\n')
				writer.Flush()
			}
		}
		if readErr != nil {
			break
		}
	}
	return 0
}

// trimLineEnding removes a single trailing '\n' and a single trailing '\r' so
// LF and CRLF line endings (and a final line without a newline) are handled
// uniformly without leaking '\r' into the parsed JSON.
func trimLineEnding(b []byte) []byte {
	if len(b) > 0 && b[len(b)-1] == '\n' {
		b = b[:len(b)-1]
	}
	if len(b) > 0 && b[len(b)-1] == '\r' {
		b = b[:len(b)-1]
	}
	return b
}
