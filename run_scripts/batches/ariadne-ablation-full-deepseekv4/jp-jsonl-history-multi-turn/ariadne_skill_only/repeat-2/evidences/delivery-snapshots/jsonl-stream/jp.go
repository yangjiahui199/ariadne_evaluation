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

// compile is the function used to compile a JMESPath expression into a
// reusable query object.  It is a package-level variable so tests can observe
// that the expression is compiled exactly once for the whole run.
var compile = jmespath.Compile

// maxJSONLLineSize is the maximum size of a single input line that JSONL mode
// will buffer while scanning input.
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
			Usage: "Read input as JSON Lines: one JSON value per line, emitting one compact result per line.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func runMain(c *cli.Context) int {
	return run(c, os.Stdin, os.Stdout, os.Stderr)
}

func errMsg(w io.Writer, msg string, a ...interface{}) int {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
	return 1
}

func run(c *cli.Context, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	var expression string
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		expression = string(byteExpr)
		if err != nil {
			return errMsg(stderr, "Error opening expression file: %s", err)
		}
	} else {
		if len(c.Args()) == 0 {
			return errMsg(stderr, "Must provide at least one argument.")
		}
		expression = c.Args()[0]
	}
	if c.Bool("ast") {
		return printAST(expression, stdout, stderr)
	}
	if c.Bool("jsonl") {
		return runJSONL(expression, c.String("filename"), stdin, stdout, stderr)
	}
	return runSingle(c, expression, stdin, stdout, stderr)
}

func printAST(expression string, stdout io.Writer, stderr io.Writer) int {
	parser := jmespath.NewParser()
	parsed, err := parser.Parse(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "%s", err)
	}
	fmt.Fprintln(stdout, "")
	fmt.Fprintf(stdout, "%s\n", parsed)
	return 0
}

func runSingle(c *cli.Context, expression string, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	var input interface{}
	var jsonParser *json.Decoder
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg(stderr, "Error opening input file: %s", err)
		}
		jsonParser = json.NewDecoder(f)

	} else {
		jsonParser = json.NewDecoder(stdin)
	}
	if err := jsonParser.Decode(&input); err != nil {
		errMsg(stderr, "Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, input)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if c.Bool("unquoted") && isString {
		stdout.Write([]byte(converted))
	} else {
		var toJSON []byte
		if c.Bool("compact") {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg(stderr, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		stdout.Write(toJSON)
	}
	stdout.Write([]byte("\n"))
	return 0
}

// runJSONL evaluates the JMESPath expression once, then streams one result per
// input line.  Each non-blank line is decoded independently, so records are
// emitted as soon as they are read rather than waiting for end of input.
func runJSONL(expression string, filename string, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	compiled, err := compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "Error compiling JMESPath expression: %s", err)
	}

	var in io.Reader
	if filename != "" {
		f, err := os.Open(filename)
		if err != nil {
			return errMsg(stderr, "Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = stdin
	}
	return runJSONLStream(compiled, in, stdout, stderr)
}

func runJSONLStream(compiled *jmespath.JMESPath, in io.Reader, stdout io.Writer, stderr io.Writer) int {
	scanner := bufio.NewScanner(in)
	scanner.Buffer(make([]byte, 0, 64*1024), maxJSONLLineSize)

	lineNo := 0
	for scanner.Scan() {
		lineNo++
		line := scanner.Text()
		if strings.TrimSpace(line) == "" {
			continue
		}
		var input interface{}
		if err := json.Unmarshal([]byte(line), &input); err != nil {
			errMsg(stderr, "Error parsing input json (line %d): %s", lineNo, err)
			return 2
		}
		result, err := compiled.Search(input)
		if err != nil {
			return errMsg(stderr, "Error evaluating JMESPath expression: %s", err)
		}
		toJSON, err := json.Marshal(result)
		if err != nil {
			return errMsg(stderr, "Error marshalling result to JSON: %s", err)
		}
		stdout.Write(toJSON)
		stdout.Write([]byte("\n"))
	}
	if err := scanner.Err(); err != nil {
		return errMsg(stderr, "Error reading input: %s", err)
	}
	return 0
}
