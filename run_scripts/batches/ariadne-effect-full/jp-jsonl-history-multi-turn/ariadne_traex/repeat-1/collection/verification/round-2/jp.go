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

// maxJSONLLineSize is the maximum size of a single JSONL input line. It is
// much larger than the default bufio.Scanner limit so that large single-line
// JSON documents can still be processed.
const maxJSONLLineSize = 16 * 1024 * 1024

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
			Usage: "Read input as newline-delimited JSON and print one compact JSON result per non-empty input line.",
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

// runJSONL implements --jsonl mode. It reads input from -f/--filename or stdin
// and writes one compact JSON result per non-empty input line. The expression
// is compiled exactly once before any input is read.
func runJSONL(c *cli.Context, expression string) int {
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
	code, err := evaluateJSONL(expression, input, os.Stdout)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		fmt.Fprintln(os.Stderr, err)
	}
	return code
}

// evaluateJSONL compiles the JMESPath expression once and then evaluates it
// against every non-empty line of input, writing compact JSON results to
// output in input order.
func evaluateJSONL(expression string, input io.Reader, output io.Writer) (int, error) {
	return evaluateJSONLWithCompiler(expression, input, output, jmespath.Compile)
}

// evaluateJSONLWithCompiler is the testable core of evaluateJSONL. compile is
// invoked exactly once, before any input line is read, and the resulting
// compiled expression is reused for every line.
func evaluateJSONLWithCompiler(expression string, input io.Reader, output io.Writer, compile func(string) (*jmespath.JMESPath, error)) (int, error) {
	compiled, err := compile(expression)
	if err != nil {
		return 1, err
	}
	return processJSONL(compiled, input, output)
}

// processJSONL evaluates the already-compiled expression against each non-empty
// line of input and writes the compact JSON result (json.Marshal) followed by a
// newline to output. Blank lines are skipped but still advance the physical
// line counter used in error messages. Each complete result is written
// immediately after its input line is processed, before input EOF. It returns
// a non-zero exit code and an error describing the failure on the first bad
// JSON line, evaluation error, marshal error, or write error.
func processJSONL(compiled *jmespath.JMESPath, input io.Reader, output io.Writer) (int, error) {
	scanner := bufio.NewScanner(input)
	scanner.Buffer(make([]byte, 0, 64*1024), maxJSONLLineSize)

	lineNum := 0
	for scanner.Scan() {
		lineNum++
		line := scanner.Text()
		if strings.TrimSpace(line) == "" {
			continue
		}

		var data interface{}
		if err := json.Unmarshal([]byte(line), &data); err != nil {
			return 2, fmt.Errorf("Error parsing input json on line %d: %s", lineNum, err)
		}

		result, err := compiled.Search(data)
		if err != nil {
			return 1, fmt.Errorf("Error evaluating JMESPath expression on line %d: %s", lineNum, err)
		}

		toJSON, err := json.Marshal(result)
		if err != nil {
			return 3, fmt.Errorf("Error marshalling result to JSON on line %d: %s", lineNum, err)
		}
		toJSON = append(toJSON, '\n')
		if _, err := output.Write(toJSON); err != nil {
			return 1, fmt.Errorf("Error writing output: %s", err)
		}
	}
	if err := scanner.Err(); err != nil {
		return 1, fmt.Errorf("Error reading input: %s", err)
	}
	return 0, nil
}
