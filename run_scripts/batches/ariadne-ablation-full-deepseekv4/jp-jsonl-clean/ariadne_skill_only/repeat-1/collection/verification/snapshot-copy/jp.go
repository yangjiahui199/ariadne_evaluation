package main

import (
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
	app := newApp()
	if err := app.Run(os.Args); err != nil {
		os.Exit(1)
	}
}

func newApp() *cli.App {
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
			Usage: "Read newline-delimited JSON records and print one result per record.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle a bad JSON Lines record: stop or skip (default stop).",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: defaultMaxRecordBytes,
			Usage: "Maximum byte length of a single JSON Lines record (excluding the line terminator).",
		},
	}
	app.Action = runMainAndExit

	return app
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return 1
}

// readExpression returns the JMESPath expression from -e/--expr-file or from
// the first positional argument. On failure it prints a diagnostic and returns
// a non-zero exit code.
func readExpression(c *cli.Context) (string, int) {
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

// validateJSONLOptions resolves the JSON Lines options and enforces the flag
// combination rules. It returns the resolved max record size and on-error
// policy, or a non-zero exit code when the options are invalid or are used
// outside --jsonl mode.
func validateJSONLOptions(c *cli.Context) (int, string, int) {
	if !c.Bool("jsonl") {
		if c.IsSet("on-error") {
			return 0, "", errMsg("--on-error requires --jsonl.")
		}
		if c.IsSet("max-record-bytes") {
			return 0, "", errMsg("--max-record-bytes requires --jsonl.")
		}
		return 0, "", 0
	}
	if c.Bool("ast") {
		return 0, "", errMsg("--jsonl cannot be combined with --ast.")
	}
	if c.Bool("unquoted") {
		return 0, "", errMsg("--jsonl cannot be combined with -u/--unquoted.")
	}
	maxBytes := c.Int("max-record-bytes")
	if maxBytes < 1 || maxBytes > maxAllowedRecordBytes {
		return 0, "", errMsg("--max-record-bytes must be between 1 and %d.", maxAllowedRecordBytes)
	}
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return 0, "", errMsg("--on-error must be either \"stop\" or \"skip\".")
	}
	return maxBytes, onError, 0
}

func runMain(c *cli.Context) int {
	maxBytes, onError, code := validateJSONLOptions(c)
	if code != 0 {
		return code
	}
	expression, code := readExpression(c)
	if code != 0 {
		return code
	}
	if c.Bool("ast") {
		return runAST(expression)
	}
	if c.Bool("jsonl") {
		return runJSONL(c, expression, maxBytes, onError)
	}
	return runLegacy(c, expression)
}

func runAST(expression string) int {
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

func runLegacy(c *cli.Context, expression string) int {
	var in io.Reader
	var f *os.File
	if filename := c.String("filename"); filename != "" {
		var err error
		f, err = os.Open(filename)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}
	return searchSingle(expression, in, os.Stdout, c.Bool("compact"), c.Bool("unquoted"))
}

// searchSingle evaluates expression against a single JSON value read from in
// and writes the result to out. It preserves the original non-JSON Lines CLI
// behavior, including exit codes.
func searchSingle(expression string, in io.Reader, out io.Writer, compact, unquoted bool) int {
	var input interface{}
	jsonParser := json.NewDecoder(in)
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
	if unquoted && isString {
		io.WriteString(out, converted)
	} else {
		var toJSON []byte
		if compact {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg("Error marshalling result to JSON: %s\n", err)
			return 3
		}
		out.Write(toJSON)
	}
	io.WriteString(out, "\n")
	return 0
}
