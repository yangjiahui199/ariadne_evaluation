package main

import (
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/urfave/cli"
	"github.com/jmespath/go-jmespath"
)

const version = "0.2.1"

// The process streams are indirected so unit tests can capture output or
// inject read/write failures without touching the real process streams.
var (
	stdinStream  io.Reader = os.Stdin
	stdoutStream io.Writer = os.Stdout
	stderrStream io.Writer = os.Stderr
)

func main() {
	newApp().Run(os.Args)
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
			Usage: "Read input as JSON Lines and apply the expression to each record, emitting one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "In --jsonl mode, how to handle a bad record: 'stop' (default) or 'skip'.",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: "10485776",
			Usage: "In --jsonl mode, the maximum raw bytes in a single record (1..67108864).",
		},
	}
	app.Action = runMainAndExit
	return app
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(stderrStream, msg, a...)
	fmt.Fprintln(stderrStream)
	return 1
}

// readExpression returns the JMESPath expression from --expr-file or the
// first positional argument. A non-zero return value is an exit code; the
// diagnostic has already been written to stderr.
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

func runMain(c *cli.Context) int {
	jsonl := c.Bool("jsonl")

	if jsonl {
		if c.Bool("ast") {
			return errMsg("The --jsonl option cannot be combined with --ast.")
		}
		if c.Bool("unquoted") {
			return errMsg("The --jsonl option cannot be combined with --unquoted.")
		}
	} else if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
		return errMsg("The --on-error and --max-record-bytes options require --jsonl.")
	}

	expression, code := readExpression(c)
	if code != 0 {
		return code
	}

	if jsonl {
		opts, code := parseJSONLOptions(c)
		if code != 0 {
			return code
		}
		return runJSONL(c, expression, opts)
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
		fmt.Fprintln(stdoutStream)
		fmt.Fprintf(stdoutStream, "%s\n", parsed)
		return 0
	}

	var input interface{}
	var jsonParser *json.Decoder
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		jsonParser = json.NewDecoder(f)

	} else {
		jsonParser = json.NewDecoder(stdinStream)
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
		stdoutStream.Write([]byte(converted))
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
		stdoutStream.Write(toJSON)
	}
	fmt.Fprintln(stdoutStream)
	return 0
}
